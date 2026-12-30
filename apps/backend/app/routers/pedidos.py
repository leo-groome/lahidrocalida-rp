import asyncio
import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import List, Optional

import requests
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import Integer as SAInteger
from sqlalchemy import cast, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.analytics_access import verificar_acceso
from app.auth import (
    KdsAuthContext,
    get_current_active_user,
    get_kds_auth_context,
    security,
    security_optional,
    verificar_pin_admin,
)
from app.db.session import get_db
from app.deps import accesos_efectivos, require_roles
from app.domain.estados import TIPO_ORDEN_UBER, EstadoPedido, transicion_permitida
from app.events import WsEvent, enqueue_event
from app.models import ArticuloPedido, AutorizacionPin, Pedido, Platillo, Turno, Usuario
from app.schemas import (
    ActualizarArticulosPedidoRequest,
    AgregarArticulosRequest,
    ArticuloPedidoUpdate,
    DividirCuentaRequest,
    DividirCuentaResponse,
    DividirPorMontoRequest,
    PedidoCreate,
    PedidoKds,
    PedidoResponse,
    PedidoUpdate,
)
from app.utils.timezone import MEXICO_TZ, get_mexico_now


def _query_pedidos_eager(db: Session):
    """Query base de pedidos con eager loading: evita el N+1 de artículos,
    platillos y usuario (usuario_nombre) al serializar PedidoResponse."""
    return db.query(Pedido).options(
        selectinload(Pedido.articulos_pedido).selectinload(ArticuloPedido.platillo),
        joinedload(Pedido.usuario),
    )


def _pedido_kds(pedido: Pedido) -> dict:
    """Proyección de cocina; no serializar pedidos completos para dispositivos."""
    return {
        "id": pedido.id,
        "numero_display": pedido.numero_display,
        "mesa": pedido.mesa,
        # Nombre del cliente: necesario en cocina para anunciar pedidos para
        # llevar sin mesa asignada (VAL-298). No es dato financiero.
        "nombre_cliente": pedido.nombre_cliente,
        # Mesero que tomó el pedido: cocina lo usa para resolver dudas sobre
        # la comanda (VAL-298). Tampoco es dato financiero.
        "usuario_nombre": pedido.usuario_nombre,
        "estado": pedido.estado,
        "tipo_orden": pedido.tipo_orden,
        "sucursal_id": pedido.sucursal_id,
        "fecha_creacion": pedido.fecha_creacion,
        "articulos_pedido": [
            {
                "id": a.id,
                "platillo_id": a.platillo_id,
                "cantidad": a.cantidad,
                "modificaciones": a.modificaciones,
                "estado_item": a.estado_item,
                "platillo": {
                    "id": a.platillo.id,
                    "nombre": a.platillo.nombre,
                    "categoria": a.platillo.categoria,
                    "kds_name": a.platillo.kds_name,
                },
            }
            for a in pedido.articulos_pedido
        ],
    }


def _get_turno_activo(db: Session, sucursal_id: int) -> Optional[Turno]:
    """Obtener el turno activo de una sucursal."""
    return (
        db.query(Turno).filter(Turno.sucursal_id == sucursal_id, Turno.estado == "abierto").first()
    )


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/pedidos", tags=["pedidos"])


def _autorizar_replay_creacion(pedido: Pedido, usuario: Usuario) -> None:
    """Un identificador de reintento no concede acceso a pedidos ajenos o finales."""
    if pedido.sucursal_id != usuario.sucursal_id or pedido.usuario_id != usuario.id:
        raise HTTPException(status_code=403, detail="No tienes acceso a este reintento")
    if pedido.estado in EstadoPedido.terminales():
        raise HTTPException(status_code=403, detail="Autorización de analíticas requerida")


async def print_ticket_automatic(pedido_data):
    """
    Envía ticket al servicio de impresión automática (vía WebSocket para remoto y HTTP para local)
    """
    try:
        # Preparar datos del ticket para impresión
        ticket_data = {
            "sucursal_id": pedido_data.get("sucursal_id"),
            "numero_display": pedido_data.get("numero_display", "N/A"),
            "mesa": pedido_data.get("mesa"),
            "nombre_cliente": pedido_data.get("nombre_cliente"),
            "mesero_nombre": pedido_data.get("usuario_nombre"),
            "fecha_llegada": pedido_data.get("fecha_creacion"),
            "fecha_salida": pedido_data.get("fecha_salida"),
            "articulos": [
                {
                    "cantidad": articulo.get("cantidad", 1),
                    "nombre": articulo.get("platillo", {}).get("nombre", "Producto"),
                    "precio": articulo.get("precio_cobrado", 0),
                    "modificaciones": articulo.get("modificaciones"),
                }
                for articulo in pedido_data.get("articulos_pedido", [])
            ],
            "total": pedido_data.get("total", 0),
        }

        # 1. Enviar vía WebSocket (Recomendado para servidores en la nube como Railway)
        try:
            # El canal de Caja no tiene autorización individual de analíticas.
            # No difundir tickets finales a todas las sesiones de la sucursal.
            if pedido_data.get("estado") not in EstadoPedido.terminales():
                enqueue_event(WsEvent(type="print_ticket", payload={"pedido_data": ticket_data}))
            logger.info(
                "Ticket #%s notificado vía WebSocket para impresión remota",
                ticket_data.get("numero_display", "N/A"),
            )
        except Exception as e:
            logger.warning(
                "Error al transmitir ticket #%s por WebSocket: %s",
                ticket_data.get("numero_display", "N/A"),
                e,
            )

        # 2. Enviar vía HTTP POST local (Fallback o desarrollo local)
        try:
            print_service_url = "http://localhost:3001/print"
            # requests es síncrono: en executor para no congelar el event loop
            # (hasta 5s bloqueando WebSockets y requests si el print_service está caído)
            response = await asyncio.get_running_loop().run_in_executor(
                None, lambda: requests.post(print_service_url, json=ticket_data, timeout=5)
            )
            if response.status_code == 200:
                result = response.json()
                logger.info(
                    "Ticket #%s enviado a impresión automática local: %s",
                    ticket_data.get("numero_display", "N/A"),
                    result,
                )
            else:
                logger.warning(
                    "Error en impresión automática local del ticket #%s: %s - %s",
                    ticket_data.get("numero_display", "N/A"),
                    response.status_code,
                    response.text,
                )
        except requests.exceptions.RequestException as e:
            # El ticket no se imprime; queda el endpoint de reimpresión manual como recuperación
            logger.warning(
                "Impresión local no disponible para ticket #%s: %s",
                ticket_data.get("numero_display", "N/A"),
                e,
            )

    except Exception as e:
        logger.error("Error general en impresión de ticket: %s", e)
        # No fallar la transacción principal por error de impresión


def generate_numero_display(db: Session, sucursal_id: int) -> str:
    """
    Genera el número de display secuencial por día y sucursal.
    Formato: 001, 002, 003, etc.
    Se reinicia automáticamente cada día en zona horaria local.
    """
    now_local = get_mexico_now()
    today_local = now_local.date()

    # Rango del día actual en zona horaria de México
    start_dt = datetime.combine(today_local, datetime.min.time(), tzinfo=MEXICO_TZ)
    end_dt = datetime.combine(
        today_local + timedelta(days=1), datetime.min.time(), tzinfo=MEXICO_TZ
    )

    # Obtener el máximo numero_display como entero para la sucursal y día actuales
    max_number = (
        db.query(func.max(cast(Pedido.numero_display, SAInteger)))
        .filter(
            Pedido.sucursal_id == sucursal_id,
            Pedido.fecha_creacion >= start_dt,
            Pedido.fecha_creacion < end_dt,
        )
        .scalar()
    )

    next_number = (max_number or 0) + 1
    return f"{next_number:03d}"


@router.post("/", response_model=PedidoResponse, status_code=status.HTTP_201_CREATED)
async def create_pedido(
    data: PedidoCreate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("cajero", "administrador", "mesero")),
):
    """
    Crear un nuevo pedido.
    Solo cajeros y administradores pueden crear pedidos.
    """

    # Idempotencia: si este client_request_id ya creó un pedido, devolverlo
    # tal cual (el cliente está reintentando un POST que sí llegó)
    if data.client_request_id:
        pedido_existente = (
            db.query(Pedido).filter(Pedido.client_request_id == data.client_request_id).first()
        )
        if pedido_existente:
            _autorizar_replay_creacion(pedido_existente, current_user)
            logger.info(
                "Replay idempotente: client_request_id %s ya creó el pedido %s (#%s)",
                data.client_request_id,
                pedido_existente.id,
                pedido_existente.numero_display,
            )
            return pedido_existente

    # Verificar que hay turno activo — sin turno no se acepta ningún pedido
    turno_activo = _get_turno_activo(db, current_user.sucursal_id)
    if not turno_activo:
        raise HTTPException(
            status_code=400,
            detail="No hay turno activo en esta sucursal. El cajero debe abrir turno antes de tomar pedidos.",
        )

    # Validar tipo_orden
    if data.tipo_orden not in ["aqui", "llevar", "uber_eats"]:
        raise HTTPException(
            status_code=400,
            detail="tipo_orden inválido. Valores permitidos: aqui, llevar, uber_eats",
        )

    # Validar que hay artículos en el pedido
    if not data.articulos or len(data.articulos) == 0:
        raise HTTPException(status_code=400, detail="El pedido debe tener al menos un artículo")

    # Validar y calcular artículos
    total_calculado = 0
    articulos_calculados = []

    for articulo in data.articulos:
        # Validar que el platillo existe
        platillo = db.query(Platillo).filter(Platillo.id == articulo.platillo_id).first()
        if not platillo:
            raise HTTPException(
                status_code=400, detail=f"Platillo con ID {articulo.platillo_id} no encontrado"
            )

        # Validar que el platillo esté disponible
        if platillo.estado != "disponible":
            raise HTTPException(
                status_code=400, detail=f"El platillo '{platillo.nombre}' no está disponible"
            )

        # Validar cantidad
        if articulo.cantidad <= 0:
            raise HTTPException(status_code=400, detail="La cantidad debe ser mayor a 0")

        # Calcular precio_cobrado automáticamente
        precio_cobrado = float(platillo.precio) * articulo.cantidad
        total_calculado += precio_cobrado

        # Guardar artículo con precio calculado
        articulos_calculados.append(
            {
                "platillo_id": articulo.platillo_id,
                "cantidad": articulo.cantidad,
                "precio_cobrado": precio_cobrado,
                "modificaciones": articulo.modificaciones,
            }
        )

    # Crear pedido con reintentos ante colisión de numero_display por concurrencia
    attempts = 0
    while attempts < 5:
        try:
            # Generar número de display basado en ventana del día
            numero_display = generate_numero_display(db, current_user.sucursal_id)

            # Crear el pedido
            pedido = Pedido(
                numero_display=numero_display,
                nombre_cliente=data.nombre_cliente.strip() if data.nombre_cliente else None,
                mesa=data.mesa,
                total=total_calculado,
                estado="pendiente",
                metodo_pago=data.metodo_pago,
                tipo_orden=data.tipo_orden,
                sucursal_id=current_user.sucursal_id,
                usuario_id=current_user.id,
                turno_id=turno_activo.id,
                client_request_id=data.client_request_id,
            )

            db.add(pedido)
            db.flush()  # Para obtener el ID del pedido

            # Crear los artículos del pedido
            for articulo_data in articulos_calculados:
                # Obtener el platillo para verificar si es bebida
                platillo = (
                    db.query(Platillo).filter(Platillo.id == articulo_data["platillo_id"]).first()
                )

                # Todos los items inician en pendiente; bebidas se marcan manualmente por mesero si aplica
                estado_inicial = "pendiente"

                articulo = ArticuloPedido(
                    pedido_id=pedido.id,
                    platillo_id=articulo_data["platillo_id"],
                    cantidad=articulo_data["cantidad"],
                    precio_cobrado=articulo_data["precio_cobrado"],
                    modificaciones=articulo_data["modificaciones"],
                    estado_item=estado_inicial,
                )
                db.add(articulo)

            db.commit()
            db.refresh(pedido)

            # Notificar creación del pedido via WebSocket
            try:
                pedido_data = {
                    "id": pedido.id,
                    "numero_display": pedido.numero_display,
                    "nombre_cliente": pedido.nombre_cliente,
                    "usuario_nombre": pedido.usuario_nombre,
                    "mesa": pedido.mesa,
                    "total": float(pedido.total),
                    "estado": pedido.estado,
                    "tipo_orden": pedido.tipo_orden,
                    "sucursal_id": pedido.sucursal_id,
                    "fecha_creacion": pedido.fecha_creacion.isoformat(),
                    "metodo_pago": pedido.metodo_pago,
                    "propina_efectivo": float(pedido.propina_efectivo),
                    "propina_tarjeta": float(pedido.propina_tarjeta),
                    "propina_total": float(pedido.propina_efectivo + pedido.propina_tarjeta),
                    "articulos_pedido": [
                        {
                            "id": a.id,
                            "cantidad": a.cantidad,
                            "precio_cobrado": float(a.precio_cobrado),
                            "modificaciones": a.modificaciones,
                            "estado_item": a.estado_item,
                            "platillo": {
                                "nombre": a.platillo.nombre,
                                "kds_name": a.platillo.kds_name,
                                "categoria": a.platillo.categoria,
                            }
                            if a.platillo
                            else None,
                        }
                        for a in pedido.articulos_pedido
                    ],
                }
                enqueue_event(WsEvent(type="pedido_created", payload={"pedido_data": pedido_data}))
            except Exception as e:
                # Log del error pero no fallar la creación del pedido.
                # El KDS lo recuperará vía polling/resync (la DB es la fuente de verdad).
                logger.warning(
                    "Notificación WebSocket fallida al crear pedido %s (#%s): %s",
                    pedido.id,
                    pedido.numero_display,
                    e,
                )

            return pedido
        except IntegrityError:
            db.rollback()
            # Distinguir la causa: si otro request concurrente con el mismo
            # client_request_id ya creó el pedido, devolver ese (no reintentar,
            # el retry-loop crearía justo el duplicado que queremos evitar)
            if data.client_request_id:
                pedido_existente = (
                    db.query(Pedido)
                    .filter(Pedido.client_request_id == data.client_request_id)
                    .first()
                )
                if pedido_existente:
                    _autorizar_replay_creacion(pedido_existente, current_user)
                    logger.info(
                        "Carrera idempotente: client_request_id %s ya creó el pedido %s",
                        data.client_request_id,
                        pedido_existente.id,
                    )
                    return pedido_existente
            # Colisión de unique de numero_display (otra transacción tomó el número). Reintentar.
            attempts += 1
    # Si no se pudo después de varios intentos, reportar error
    raise HTTPException(
        status_code=500, detail="No fue posible generar un numero_display único. Intenta de nuevo."
    )


@router.get("", response_model=List[PedidoResponse] | List[PedidoKds])
def list_pedidos(
    estado: Optional[str] = None,
    turno_id: Optional[int] = None,
    db: Session = Depends(get_db),
    kds_ctx: KdsAuthContext = Depends(get_kds_auth_context),
):
    """
    Listar pedidos.
    - Token de dispositivo KDS: pedidos activos de su sucursal, sin filtro de fecha.
    - Sin credenciales: 401; cada pantalla requiere una identidad KDS.
    - Con auth de usuario: filtra por turno activo o turno_id explícito.
    - Credenciales presentes pero inválidas/revocadas: 401. Nunca degradar al
      modo legado — eso le daría a un token muerto MÁS acceso (todas las
      sucursales) que a uno vigente (una sola).
    """
    if kds_ctx.credenciales_invalidas or (not kds_ctx.usuario and not kds_ctx.device):
        raise HTTPException(status_code=401, detail="Credenciales inválidas o revocadas")

    current_user = kds_ctx.usuario
    ESTADOS_VALIDOS = [
        "pendiente",
        "preparando",
        "listo",
        "entregado",
        "cuenta_solicitada",
        "pagado",
        "cancelado",
        "dividido",
        "entregado_repartidor",
    ]

    if estado and estado not in ESTADOS_VALIDOS:
        raise HTTPException(
            status_code=400,
            detail=f"Estado inválido. Valores permitidos: {', '.join(ESTADOS_VALIDOS)}",
        )

    if current_user is None:
        # Dispositivo KDS: pedidos activos de su sucursal sin filtro de fecha.
        estados_kds = ["pendiente", "preparando", "listo", "entregado", "cuenta_solicitada"]
        query = _query_pedidos_eager(db)
        if kds_ctx.device is not None:
            query = query.filter(Pedido.sucursal_id == kds_ctx.device.sucursal_id)
        if estado and estado not in estados_kds:
            raise HTTPException(
                status_code=403, detail="Dispositivo KDS solo puede consultar pedidos activos"
            )
        if estado:
            query = query.filter(Pedido.estado == estado)
        else:
            query = query.filter(Pedido.estado.in_(estados_kds))
        pedidos = query.order_by(Pedido.fecha_creacion.asc()).limit(200).all()
        return JSONResponse(content=jsonable_encoder([_pedido_kds(p) for p in pedidos]))

    # El listado operativo no expone el historial financiero. Los tickets
    # finales se consultan únicamente mediante el reporte autorizado con PIN.
    if not accesos_efectivos(current_user).intersection(
        {"mesero", "cocina", "cajero", "administrador"}
    ):
        raise HTTPException(status_code=403, detail="No tienes acceso a pedidos")
    if estado and estado not in EstadoPedido.activos():
        raise HTTPException(status_code=403, detail="Usa el reporte de tickets autorizado")

    # Con autenticación — filtro por turno
    if turno_id:
        query = _query_pedidos_eager(db).filter(Pedido.turno_id == turno_id)
    else:
        turno_activo = _get_turno_activo(db, current_user.sucursal_id)
        if turno_activo:
            query = _query_pedidos_eager(db).filter(Pedido.turno_id == turno_activo.id)
        else:
            # Sin turno activo: fallback a pedidos del día actual
            now_local = get_mexico_now()
            today_local = now_local.date()
            start_dt = datetime.combine(today_local, datetime.min.time(), tzinfo=MEXICO_TZ)
            end_dt = datetime.combine(
                today_local + timedelta(days=1), datetime.min.time(), tzinfo=MEXICO_TZ
            )
            query = _query_pedidos_eager(db).filter(
                Pedido.fecha_creacion >= start_dt, Pedido.fecha_creacion < end_dt
            )

    query = query.filter(Pedido.estado.in_(EstadoPedido.activos()))

    # Filtro por sucursal según rol
    if current_user.rol != "administrador":
        query = query.filter(Pedido.sucursal_id == current_user.sucursal_id)

    if estado:
        query = query.filter(Pedido.estado == estado)

    pedidos = query.order_by(Pedido.fecha_creacion.desc()).limit(500).all()
    if not accesos_efectivos(current_user).intersection({"mesero", "cajero", "administrador"}):
        return JSONResponse(content=jsonable_encoder([_pedido_kds(p) for p in pedidos]))
    return pedidos


@router.get("/pendientes-pago/lista", response_model=List[PedidoResponse])
def get_pedidos_pendientes_pago(
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("cajero", "administrador")),
):
    """
    Obtener pedidos que están esperando pago (estado: cuenta_solicitada).
    Para cajeros: solo pedidos de su sucursal.
    Para administradores: todos los pedidos.
    """

    query = _query_pedidos_eager(db).filter(Pedido.estado == "cuenta_solicitada")

    # Filtro por sucursal para cajeros
    if current_user.rol != "administrador":
        query = query.filter(Pedido.sucursal_id == current_user.sucursal_id)

    # Ordenar por fecha de creación
    return query.order_by(Pedido.fecha_creacion.asc()).limit(200).all()


@router.get("/{pedido_id}", response_model=PedidoResponse | PedidoKds)
def get_pedido(
    pedido_id: int,
    db: Session = Depends(get_db),
    kds_ctx: KdsAuthContext = Depends(get_kds_auth_context),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_optional),
    x_analytics_token: Optional[str] = Header(default=None),
):
    """
    Obtener un pedido específico por ID.
    Exige usuario autorizado o dispositivo KDS vigente en la misma sucursal.
    """
    if kds_ctx.credenciales_invalidas or (not kds_ctx.usuario and not kds_ctx.device):
        raise HTTPException(status_code=401, detail="Credenciales inválidas o revocadas")
    current_user = kds_ctx.usuario
    pedido = _query_pedidos_eager(db).filter(Pedido.id == pedido_id).first()

    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    if kds_ctx.device and pedido.sucursal_id != kds_ctx.device.sucursal_id:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    if current_user and not accesos_efectivos(current_user).intersection(
        {"mesero", "cocina", "cajero", "administrador"}
    ):
        raise HTTPException(status_code=403, detail="No tienes acceso a pedidos")

    # Con auth: no-administradores solo ven su sucursal (antes del chequeo
    # terminal para no filtrar si un pedido de otra sucursal ya fue pagado).
    if (
        current_user
        and current_user.rol != "administrador"
        and pedido.sucursal_id != current_user.sucursal_id
    ):
        raise HTTPException(status_code=403, detail="No tienes permisos para ver este pedido")

    # El historial pagado/final exige la misma autorización que el reporte de tickets.
    if pedido.estado in EstadoPedido.terminales():
        if current_user is None or credentials is None:
            raise HTTPException(status_code=403, detail="Autorización de analíticas requerida")
        verificar_acceso(x_analytics_token, credentials, current_user, db)

    if kds_ctx.device or (
        current_user
        and not accesos_efectivos(current_user).intersection({"mesero", "cajero", "administrador"})
    ):
        return JSONResponse(content=jsonable_encoder(_pedido_kds(pedido)))
    return pedido


@router.post("/{pedido_id}/dividir", response_model=DividirCuentaResponse)
async def dividir_cuenta(
    pedido_id: int,
    data: DividirCuentaRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "cajero")),
):
    """Dividir una cuenta por articulos (administrador o cajero con PIN de administrador)."""

    # with_for_update(): serializa contra otra división concurrente del MISMO
    # pedido (doble tap, dos cajeros). Sin el lock, dos requests podían pasar
    # ambos el chequeo "no está dividido todavía" antes de que cualquiera
    # commiteara, y ambos crear cuentas hijas duplicadas.
    pedido = db.query(Pedido).filter(Pedido.id == pedido_id).with_for_update().first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    # Aislamiento por sucursal: un cajero solo divide pedidos de la suya (también
    # antes del replay idempotente, que devuelve las cuentas hijas).
    if current_user.rol != "administrador" and pedido.sucursal_id != current_user.sucursal_id:
        raise HTTPException(status_code=403, detail="No tienes permisos para modificar este pedido")

    if pedido.estado == "dividido":
        # Idempotencia: si ya está dividido, buscar las cuentas hijas y retornarlas
        cuentas_hijas = db.query(Pedido).filter(Pedido.parent_pedido_id == pedido.id).all()
        if cuentas_hijas:
            if any(cuenta.estado in EstadoPedido.terminales() for cuenta in cuentas_hijas):
                raise HTTPException(status_code=403, detail="Autorización de analíticas requerida")
            logger.info(
                "Replay idempotente: pedido %s ya dividido (client_request_id=%s), "
                "retornando cuentas hijas",
                pedido_id,
                data.client_request_id,
            )
            return {
                "pedido_original_id": pedido.id,
                "cuentas": cuentas_hijas,
            }
        raise HTTPException(
            status_code=400,
            detail="El pedido ya está marcado como dividido pero no se encontraron sub-cuentas vinculadas.",
        )

    if pedido.tipo_orden == TIPO_ORDEN_UBER:
        raise HTTPException(status_code=400, detail="Un pedido Uber Eats no se puede dividir")

    if pedido.estado not in ["entregado", "cuenta_solicitada"]:
        raise HTTPException(
            status_code=400,
            detail="Solo se puede dividir un pedido en estado 'entregado' o 'cuenta_solicitada'",
        )

    # Dividir exige PIN de un administrador activo, sin importar el rol de la
    # sesión (el replay idempotente de arriba no lo necesita: no muta nada).
    admin_autorizador = await verificar_pin_admin(db, data.pin_autorizacion, request, current_user)
    db.add(
        AutorizacionPin(
            accion="dividir_cuenta",
            ejecutado_por_id=current_user.id,
            autorizado_por_id=admin_autorizador.id,
            pedido_id=pedido.id,
        )
    )

    if not data.cuentas or len(data.cuentas) < 2:
        raise HTTPException(status_code=400, detail="Debe especificar al menos 2 cuentas")

    if len(data.cuentas) > 5:
        raise HTTPException(status_code=400, detail="Maximo 5 cuentas")

    articulos_originales = (
        db.query(ArticuloPedido).filter(ArticuloPedido.pedido_id == pedido.id).all()
    )
    if not articulos_originales:
        raise HTTPException(status_code=400, detail="El pedido no tiene articulos")

    articulos_por_id = {a.id: a for a in articulos_originales}

    # Validar reparto exacto por articulo
    asignado_por_articulo: dict[int, int] = {a.id: 0 for a in articulos_originales}

    for cuenta in data.cuentas:
        if not cuenta.items:
            raise HTTPException(status_code=400, detail="Cada cuenta debe tener items")
        for item in cuenta.items:
            if item.articulo_id not in articulos_por_id:
                raise HTTPException(
                    status_code=400,
                    detail=f"Articulo {item.articulo_id} no pertenece a este pedido",
                )
            if item.cantidad <= 0:
                raise HTTPException(status_code=400, detail="La cantidad debe ser mayor a 0")
            asignado_por_articulo[item.articulo_id] += item.cantidad

    for articulo_id, articulo in articulos_por_id.items():
        if asignado_por_articulo.get(articulo_id, 0) != int(articulo.cantidad):
            raise HTTPException(
                status_code=400,
                detail=f"El articulo {articulo_id} no fue repartido correctamente",
            )

    # Marcar pedido original como dividido. Sin commit todavía: todo-o-nada
    # con la creación de las cuentas hijas de abajo (antes: un commit aquí y
    # uno más por cada cuenta hija dentro del loop — si el proceso fallaba a
    # medio loop, el pedido original quedaba "dividido" con menos cuentas
    # hijas de las que debía tener, un estado inconsistente sin recuperación).
    old_estado = pedido.estado
    pedido.estado = "dividido"

    cuentas_creadas: List[Pedido] = []

    # Helper para construir nombre_cliente con Cuenta i/n
    def build_nombre_cliente(nombre_base: Optional[str], i: int, total: int) -> str:
        base = (nombre_base or "").strip()
        label = f"Cuenta {i}/{total}"
        if base:
            return f"{base} {label}"
        return label

    total_cuentas = len(data.cuentas)

    for i, cuenta in enumerate(data.cuentas, start=1):
        numero_display = generate_numero_display(db, pedido.sucursal_id)

        nombre_cliente_nuevo = build_nombre_cliente(pedido.nombre_cliente, i, total_cuentas)

        nuevo_pedido = Pedido(
            numero_display=numero_display,
            nombre_cliente=nombre_cliente_nuevo,
            mesa=pedido.mesa,
            total=Decimal("0"),
            estado="cuenta_solicitada",
            metodo_pago=None,
            tipo_orden=pedido.tipo_orden,
            sucursal_id=pedido.sucursal_id,
            usuario_id=pedido.usuario_id,
            turno_id=pedido.turno_id,
            parent_pedido_id=pedido.id,
        )

        db.add(nuevo_pedido)
        db.flush()

        total_cuenta = Decimal("0")

        for item in cuenta.items:
            articulo_original = articulos_por_id[item.articulo_id]

            precio_unitario = Decimal(str(articulo_original.precio_cobrado)) / Decimal(
                str(articulo_original.cantidad)
            )
            precio_cobrado = precio_unitario * Decimal(str(item.cantidad))
            total_cuenta += precio_cobrado

            estado_item = articulo_original.estado_item

            articulo_nuevo = ArticuloPedido(
                pedido_id=nuevo_pedido.id,
                platillo_id=articulo_original.platillo_id,
                cantidad=item.cantidad,
                precio_cobrado=float(precio_cobrado),
                modificaciones=articulo_original.modificaciones,
                estado_item=estado_item,
            )
            db.add(articulo_nuevo)

        nuevo_pedido.total = total_cuenta
        cuentas_creadas.append(nuevo_pedido)

    db.commit()
    db.refresh(pedido)
    for cuenta_pedido in cuentas_creadas:
        db.refresh(cuenta_pedido)

    # Notificar por WebSocket
    try:
        pedido_original_data = {
            "id": pedido.id,
            "numero_display": pedido.numero_display,
            "nombre_cliente": pedido.nombre_cliente,
            "mesa": pedido.mesa,
            "total": float(pedido.total),
            "estado": pedido.estado,
            "tipo_orden": pedido.tipo_orden,
            "sucursal_id": pedido.sucursal_id,
            "fecha_creacion": pedido.fecha_creacion.isoformat(),
            "fecha_pago": pedido.fecha_pago.isoformat() if pedido.fecha_pago else None,
            "usuario_nombre": pedido.usuario.nombre if pedido.usuario else None,
            "metodo_pago": pedido.metodo_pago,
            "propina_efectivo": float(pedido.propina_efectivo),
            "propina_tarjeta": float(pedido.propina_tarjeta),
            "propina_total": float(pedido.propina_efectivo + pedido.propina_tarjeta),
            "articulos_pedido": [
                {
                    "id": a.id,
                    "cantidad": a.cantidad,
                    "precio_cobrado": float(a.precio_cobrado),
                    "modificaciones": a.modificaciones,
                    "estado_item": a.estado_item,
                    "platillo": {
                        "nombre": a.platillo.nombre,
                        "kds_name": a.platillo.kds_name,
                        "categoria": a.platillo.categoria,
                    }
                    if a.platillo
                    else None,
                }
                for a in pedido.articulos_pedido
            ],
        }

        if old_estado != pedido.estado:
            enqueue_event(
                WsEvent(
                    type="pedido_estado_changed",
                    payload={
                        "pedido_id": pedido.id,
                        "nuevo_estado": pedido.estado,
                        "pedido_data": pedido_original_data,
                    },
                )
            )

        for cuenta_pedido in cuentas_creadas:
            cuenta_data = {
                "id": cuenta_pedido.id,
                "numero_display": cuenta_pedido.numero_display,
                "nombre_cliente": cuenta_pedido.nombre_cliente,
                "mesa": cuenta_pedido.mesa,
                "total": float(cuenta_pedido.total),
                "estado": cuenta_pedido.estado,
                "tipo_orden": cuenta_pedido.tipo_orden,
                "sucursal_id": cuenta_pedido.sucursal_id,
                "fecha_creacion": cuenta_pedido.fecha_creacion.isoformat(),
                "metodo_pago": cuenta_pedido.metodo_pago,
                "propina_efectivo": float(cuenta_pedido.propina_efectivo),
                "propina_tarjeta": float(cuenta_pedido.propina_tarjeta),
                "propina_total": float(
                    cuenta_pedido.propina_efectivo + cuenta_pedido.propina_tarjeta
                ),
                "articulos_pedido": [
                    {
                        "id": a.id,
                        "cantidad": a.cantidad,
                        "precio_cobrado": float(a.precio_cobrado),
                        "modificaciones": a.modificaciones,
                        "estado_item": a.estado_item,
                        "platillo": {
                            "nombre": a.platillo.nombre,
                            "kds_name": a.platillo.kds_name,
                            "categoria": a.platillo.categoria,
                        }
                        if a.platillo
                        else None,
                    }
                    for a in cuenta_pedido.articulos_pedido
                ],
            }
            enqueue_event(WsEvent(type="pedido_created", payload={"pedido_data": cuenta_data}))

    except Exception as e:
        logger.warning(
            "Notificación WebSocket fallida en dividir cuenta del pedido %s: %s", pedido_id, e
        )

    return {
        "pedido_original_id": pedido.id,
        "cuentas": cuentas_creadas,
    }


@router.post("/{pedido_id}/dividir_por_montos", response_model=DividirCuentaResponse)
async def dividir_por_montos(
    pedido_id: int,
    data: DividirPorMontoRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "cajero")),
):
    """Dividir una cuenta por montos arbitrarios (administrador o cajero con PIN de administrador)."""

    # with_for_update(): serializa contra otra división concurrente del mismo
    # pedido, igual que en /dividir.
    pedido = db.query(Pedido).filter(Pedido.id == pedido_id).with_for_update().first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    # Aislamiento por sucursal: un cajero solo divide pedidos de la suya (también
    # antes del replay idempotente, que devuelve las cuentas hijas).
    if current_user.rol != "administrador" and pedido.sucursal_id != current_user.sucursal_id:
        raise HTTPException(status_code=403, detail="No tienes permisos para modificar este pedido")

    if pedido.estado == "dividido":
        # Idempotencia: si ya está dividido, buscar las cuentas hijas y retornarlas
        cuentas_hijas = db.query(Pedido).filter(Pedido.parent_pedido_id == pedido.id).all()
        if cuentas_hijas:
            if any(cuenta.estado in EstadoPedido.terminales() for cuenta in cuentas_hijas):
                raise HTTPException(status_code=403, detail="Autorización de analíticas requerida")
            logger.info(
                "Replay idempotente: pedido %s ya dividido por montos (client_request_id=%s), "
                "retornando cuentas hijas",
                pedido_id,
                data.client_request_id,
            )
            return {
                "pedido_original_id": pedido.id,
                "cuentas": cuentas_hijas,
            }
        raise HTTPException(
            status_code=400,
            detail="El pedido ya está marcado como dividido pero no se encontraron sub-cuentas vinculadas.",
        )

    if pedido.tipo_orden == TIPO_ORDEN_UBER:
        raise HTTPException(status_code=400, detail="Un pedido Uber Eats no se puede dividir")

    if pedido.estado not in ["entregado", "cuenta_solicitada"]:
        raise HTTPException(
            status_code=400,
            detail="Solo se puede dividir un pedido en estado 'entregado' o 'cuenta_solicitada'",
        )

    # Dividir exige PIN de un administrador activo, sin importar el rol de la
    # sesión (el replay idempotente de arriba no lo necesita: no muta nada).
    admin_autorizador = await verificar_pin_admin(db, data.pin_autorizacion, request, current_user)
    db.add(
        AutorizacionPin(
            accion="dividir_cuenta",
            ejecutado_por_id=current_user.id,
            autorizado_por_id=admin_autorizador.id,
            pedido_id=pedido.id,
        )
    )

    if not data.cuentas or len(data.cuentas) < 2:
        raise HTTPException(status_code=400, detail="Debe especificar al menos 2 cuentas")

    for cuenta in data.cuentas:
        if cuenta.monto <= 0:
            raise HTTPException(status_code=400, detail="Cada monto debe ser mayor a 0")

    suma_montos = sum(c.monto for c in data.cuentas)
    if abs(suma_montos - pedido.total) > Decimal("0.05"):
        raise HTTPException(
            status_code=400,
            detail=f"La suma de los montos ({suma_montos}) no coincide con el total del pedido ({pedido.total})",
        )

    def build_nombre_cliente(nombre_base, i, total):
        base = (nombre_base or "").strip()
        label = f"Cuenta {i}/{total}"
        return f"{base} {label}" if base else label

    # Sin commit todavía: todo-o-nada con las cuentas hijas (ver nota en
    # /dividir de más arriba — mismo bug de atomicidad, mismo fix).
    old_estado = pedido.estado
    pedido.estado = "dividido"

    cuentas_creadas: List[Pedido] = []
    total_cuentas = len(data.cuentas)

    for i, cuenta in enumerate(data.cuentas, start=1):
        numero_display = generate_numero_display(db, pedido.sucursal_id)
        nombre_cliente_nuevo = build_nombre_cliente(pedido.nombre_cliente, i, total_cuentas)

        nuevo_pedido = Pedido(
            numero_display=numero_display,
            nombre_cliente=nombre_cliente_nuevo,
            mesa=pedido.mesa,
            total=cuenta.monto,
            estado="cuenta_solicitada",
            metodo_pago=None,
            tipo_orden=pedido.tipo_orden,
            sucursal_id=pedido.sucursal_id,
            usuario_id=pedido.usuario_id,
            turno_id=pedido.turno_id,
            parent_pedido_id=pedido.id,
        )

        db.add(nuevo_pedido)
        db.flush()
        cuentas_creadas.append(nuevo_pedido)

    db.commit()
    db.refresh(pedido)
    for cuenta_pedido in cuentas_creadas:
        db.refresh(cuenta_pedido)

    # Notificar por WebSocket
    try:
        pedido_original_data = {
            "id": pedido.id,
            "numero_display": pedido.numero_display,
            "nombre_cliente": pedido.nombre_cliente,
            "mesa": pedido.mesa,
            "total": float(pedido.total),
            "estado": pedido.estado,
            "tipo_orden": pedido.tipo_orden,
            "sucursal_id": pedido.sucursal_id,
            "fecha_creacion": pedido.fecha_creacion.isoformat(),
            "fecha_pago": pedido.fecha_pago.isoformat() if pedido.fecha_pago else None,
            "usuario_nombre": pedido.usuario.nombre if pedido.usuario else None,
            "metodo_pago": pedido.metodo_pago,
            "propina_efectivo": float(pedido.propina_efectivo),
            "propina_tarjeta": float(pedido.propina_tarjeta),
            "propina_total": float(pedido.propina_efectivo + pedido.propina_tarjeta),
            "articulos_pedido": [],
        }

        if old_estado != pedido.estado:
            enqueue_event(
                WsEvent(
                    type="pedido_estado_changed",
                    payload={
                        "pedido_id": pedido.id,
                        "nuevo_estado": pedido.estado,
                        "pedido_data": pedido_original_data,
                    },
                )
            )

        for cuenta_pedido in cuentas_creadas:
            cuenta_data = {
                "id": cuenta_pedido.id,
                "numero_display": cuenta_pedido.numero_display,
                "nombre_cliente": cuenta_pedido.nombre_cliente,
                "mesa": cuenta_pedido.mesa,
                "total": float(cuenta_pedido.total),
                "estado": cuenta_pedido.estado,
                "tipo_orden": cuenta_pedido.tipo_orden,
                "sucursal_id": cuenta_pedido.sucursal_id,
                "fecha_creacion": cuenta_pedido.fecha_creacion.isoformat(),
                "metodo_pago": cuenta_pedido.metodo_pago,
                "propina_efectivo": float(cuenta_pedido.propina_efectivo),
                "propina_tarjeta": float(cuenta_pedido.propina_tarjeta),
                "propina_total": float(
                    cuenta_pedido.propina_efectivo + cuenta_pedido.propina_tarjeta
                ),
                "articulos_pedido": [],
            }
            enqueue_event(WsEvent(type="pedido_created", payload={"pedido_data": cuenta_data}))

    except Exception as e:
        logger.warning(
            "Notificación WebSocket fallida en dividir_por_montos del pedido %s: %s", pedido_id, e
        )

    return {
        "pedido_original_id": pedido.id,
        "cuentas": cuentas_creadas,
    }


@router.put("/{pedido_id}", response_model=PedidoResponse | PedidoKds)
# Nota: la impresión automática puede activarse bajo condiciones, pero por ahora la impresión se invoca desde el frontend antes del cambio de estado.
async def update_pedido(
    pedido_id: int,
    data: PedidoUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(get_current_active_user),
):
    """
    Actualizar el estado de un pedido.
    Solo cocina y administradores pueden cambiar estados.
    """
    pedido = (
        db.query(Pedido)
        .filter(Pedido.id == pedido_id)
        .with_for_update()
        .populate_existing()
        .first()
    )

    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    # Validar permisos de acceso
    if current_user.rol != "administrador" and pedido.sucursal_id != current_user.sucursal_id:
        raise HTTPException(status_code=403, detail="No tienes permisos para modificar este pedido")

    accesos = accesos_efectivos(current_user)
    # El PIN no sustituye el permiso operativo para acciones financieras.
    cambia_pago = any(
        value is not None
        for value in (data.metodo_pago, data.propina_efectivo, data.propina_tarjeta)
    )
    if (cambia_pago or data.cambio_manual) and not accesos.intersection(
        {"cajero", "administrador"}
    ):
        raise HTTPException(status_code=403, detail="Se requiere acceso a Caja")
    if not accesos.intersection({"mesero", "cocina", "cajero", "administrador"}):
        raise HTTPException(status_code=403, detail="No tienes acceso para modificar pedidos")

    # Estado inválido (fuera del vocabulario) antes de evaluar la transición.
    if data.estado not in set(EstadoPedido):
        raise HTTPException(
            status_code=400,
            detail=f"Estado inválido. Valores permitidos: {', '.join(EstadoPedido)}",
        )

    # Validar permisos para cambiar estado o editar pedido en mismo estado
    old_estado = pedido.estado
    old_propina_efectivo = pedido.propina_efectivo
    old_propina_tarjeta = pedido.propina_tarjeta
    old_metodo_pago = pedido.metodo_pago

    # Sin cajero fijo, la sesión de caja la usa cualquier mesero de confianza:
    # cancelar una cuenta o editar la propina de un ticket ya pagado exige PIN
    # de un administrador activo, sin importar el rol de la sesión (incluido
    # el propio administrador, que también debe reconfirmar).
    admin_autorizador: Optional[Usuario] = None
    accion_autorizada: Optional[str] = None

    if pedido.estado != data.estado:
        # Máquina de estados real: valida origen (pedido.estado) y destino
        # (data.estado) según el rol, no solo el destino como antes de S2. Un
        # pedido en estado terminal (pagado/cancelado/dividido) no admite
        # ninguna transición, sin importar el rol.
        # Override manual (menú de estatus de Caja): cualquier rol puede pedirlo
        # pero solo procede con PIN de admin; entonces la transición se evalúa
        # como administrador (terminales y reglas Uber se siguen respetando).
        if data.cambio_manual:
            admin_autorizador = await verificar_pin_admin(
                db, data.pin_autorizacion, request, current_user
            )
            accion_autorizada = (
                "cancelar_cuenta"
                if data.estado == EstadoPedido.CANCELADO
                else "cambio_estatus_manual"
            )
        # Accesos adicionales por módulo (VAL-289): un usuario con, por
        # ejemplo, puede_caja=True pasa esta transición igual que un cajero,
        # sin que su `rol` base cambie. Se prueba cada acceso efectivo, no
        # solo el rol crudo.
        roles_transicion = {"administrador"} if data.cambio_manual else accesos
        if not any(
            transicion_permitida(pedido.estado, data.estado, rol, tipo_orden=pedido.tipo_orden)
            for rol in roles_transicion
        ):
            raise HTTPException(
                status_code=403,
                detail=(
                    f"Tu rol ({current_user.rol}) no puede cambiar el pedido de "
                    f"'{pedido.estado}' a '{data.estado}'"
                ),
            )
        if data.estado == EstadoPedido.CANCELADO and admin_autorizador is None:
            admin_autorizador = await verificar_pin_admin(
                db, data.pin_autorizacion, request, current_user
            )
            accion_autorizada = "cancelar_cuenta"
    else:
        # Mismo estado: actualización de metadatos/propinas.
        # Si el pedido es terminal (pagado), requiere PIN de administrador —
        # EXCEPTO registrar una propina donde no había ninguna (VAL-303):
        # Caja debe poder capturar la propina que llega después del cobro sin
        # interrumpir con un PIN. La excepción se acota al único caso legítimo
        # (no alcanza con que propina_registrada_en sea None): la request no
        # toca metodo_pago, no había monto previo de propina, y el resultado
        # es una propina positiva. Cualquier otro cambio sobre un pedido
        # pagado — incluido tocar metodo_pago aprovechando que aún no hay
        # propina registrada — sigue exigiendo PIN como antes.
        if pedido.estado == EstadoPedido.PAGADO:
            propina_previa = Decimal(pedido.propina_efectivo or 0) + Decimal(
                pedido.propina_tarjeta or 0
            )
            propina_nueva = Decimal(str(data.propina_efectivo or 0)) + Decimal(
                str(data.propina_tarjeta or 0)
            )
            # Acotado también al turno ABIERTO de la sucursal (hallazgo de
            # auditoría): sin esto, la excepción sin PIN aplicaba a cualquier
            # pedido pagado sin propina sin importar qué tan viejo fuera su
            # turno — permitiendo inyectar una propina en un turno ya cerrado
            # (días o semanas atrás) sin autorización, corrompiendo un
            # registro financiero que se consideraba cerrado.
            #
            # Lectura SIN lock primero: decide el caso común (¿hace falta PIN
            # de entrada, sin tocar Turno en absoluto?) sin sostener ninguna
            # fila bloqueada mientras luego se hace `await verificar_pin_admin`
            # — sostener un lock a través de un await (I/O de rate-limit)
            # expone a un deadlock/DoS del event loop si ese I/O se demora
            # (hallazgo de auditoría). Solo cuando esta lectura sugiere que
            # NO hace falta PIN se toma el lock, de forma breve y sin ningún
            # await mientras se sostiene, para confirmar atómicamente contra
            # un cierre de turno concurrente (TOCTOU, ver commit anterior).
            # Si esa confirmación revela que el turno se cerró justo ahora
            # (carrera exacta, caso raro), se cae al mismo patrón de lock
            # sostenido durante el PIN que ya existe en el resto de este
            # handler (cancelar/cambio_manual) — deuda preexistente, fuera
            # de alcance de este PR restructurarla por completo.
            turno_activo_sin_lock = _get_turno_activo(db, pedido.sucursal_id)
            candidata_sin_pin = (
                pedido.propina_registrada_en is None
                and propina_previa == 0
                and data.metodo_pago is None
                and propina_nueva > 0
                and turno_activo_sin_lock is not None
                and pedido.turno_id == turno_activo_sin_lock.id
            )
            registra_propina_faltante = False
            if candidata_sin_pin:
                turno_lock = (
                    db.query(Turno)
                    .filter(Turno.id == turno_activo_sin_lock.id)
                    .with_for_update()
                    .populate_existing()
                    .first()
                )
                registra_propina_faltante = (
                    turno_lock is not None
                    and turno_lock.estado == "abierto"
                    and pedido.turno_id == turno_lock.id
                )
            if not registra_propina_faltante:
                admin_autorizador = await verificar_pin_admin(
                    db, data.pin_autorizacion, request, current_user
                )
                accion_autorizada = "editar_propina"
        elif pedido.estado in {
            EstadoPedido.CANCELADO,
            EstadoPedido.DIVIDIDO,
            EstadoPedido.ENTREGADO_REPARTIDOR,
        }:
            raise HTTPException(
                status_code=403,
                detail=f"No se pueden modificar pedidos en estado '{pedido.estado}'",
            )

    # Validar propinas (no negativas, dentro del rango de la columna
    # DECIMAL(8,2): sin este tope, un valor como 99999999999.99 no genera un
    # 400 limpio sino un overflow numérico sin manejar en el commit — en
    # Postgres eso es un 500 feo, no un error de validación).
    LIMITE_PROPINA = Decimal("999999.99")
    if data.propina_efectivo is not None:
        if data.propina_efectivo < 0:
            raise HTTPException(
                status_code=400, detail="La propina en efectivo no puede ser negativa"
            )
        if data.propina_efectivo > LIMITE_PROPINA:
            raise HTTPException(
                status_code=400, detail="La propina en efectivo excede el máximo permitido"
            )
    if data.propina_tarjeta is not None:
        if data.propina_tarjeta < 0:
            raise HTTPException(
                status_code=400, detail="La propina en tarjeta no puede ser negativa"
            )
        if data.propina_tarjeta > LIMITE_PROPINA:
            raise HTTPException(
                status_code=400, detail="La propina en tarjeta excede el máximo permitido"
            )

    # Actualizar estado
    pedido.estado = data.estado

    # Registrar fecha de pago cuando se marca como pagado
    if data.estado == "pagado" and pedido.fecha_pago is None:
        pedido.fecha_pago = get_mexico_now()
    if data.estado == "pagado" and pedido.turno_id is None:
        turno_activo = _get_turno_activo(db, pedido.sucursal_id)
        if turno_activo:
            pedido.turno_id = turno_activo.id

    # Uber Eats entregado al repartidor: no hay cobro en Caja. fecha_pago guarda
    # la hora de entrega y turno_id ubica el pedido en el corte del turno
    # (bloque "Uber Eats" aparte, fuera del efectivo esperado).
    if old_estado != data.estado and data.estado == EstadoPedido.ENTREGADO_REPARTIDOR:
        # Pedido que sale del flujo de cobro: queda rastro de quién lo marcó
        # para poder conciliar contra el depósito de Uber.
        logger.info(
            "Uber Eats entregado_repartidor: pedido=%s total=%s por usuario=%s",
            pedido.id,
            pedido.total,
            current_user.id,
        )
        if pedido.fecha_pago is None:
            pedido.fecha_pago = get_mexico_now()
        turno_activo = (
            db.query(Turno)
            .filter(Turno.sucursal_id == pedido.sucursal_id, Turno.estado == "abierto")
            .with_for_update()
            .populate_existing()
            .first()
        )
        if turno_activo is None:
            raise HTTPException(
                status_code=409, detail="Inicia un turno para entregar el pedido Uber Eats"
            )
        pedido.turno_id = turno_activo.id
        for articulo in pedido.articulos_pedido:
            if articulo.estado_item != "entregado":
                articulo.estado_item = "entregado"

    # Si el pedido se marca como "listo", marcar todos los artículos como "listo"
    # EXCEPTO aquellos que ya están "entregado" (bebidas)
    if old_estado != data.estado and data.estado == "listo":
        for articulo in pedido.articulos_pedido:
            if articulo.estado_item not in ["listo", "entregado"]:
                articulo.estado_item = "listo"

    # Si el pedido se marca como "entregado", marcar todos los artículos como "entregado"
    if old_estado != data.estado and data.estado == "entregado":
        for articulo in pedido.articulos_pedido:
            if articulo.estado_item != "entregado":
                articulo.estado_item = "entregado"

    # Uber Eats no se cobra por Caja: se ignoran método de pago y propinas para
    # que no contaminen los totales de efectivo/tarjeta.
    es_uber = pedido.tipo_orden == TIPO_ORDEN_UBER

    # Actualizar método de pago si se proporciona
    if data.metodo_pago is not None and not es_uber:
        pedido.metodo_pago = data.metodo_pago

    # Actualizar propinas si se proporcionan
    if data.propina_efectivo is not None and not es_uber:
        pedido.propina_efectivo = data.propina_efectivo
    if data.propina_tarjeta is not None and not es_uber:
        pedido.propina_tarjeta = data.propina_tarjeta

    # Mantener propina_registrada_en sincronizado con el valor actual.
    # Se recalcula en cada cambio de propina: si el total sube a > 0, sella
    # timestamp + autor; si baja a 0, borra el sello para que el pedido quede
    # fuera del reparto (equivalente a "sin propina registrada").
    #
    # Nota de seguridad (auditoría VAL-303): borrar el sello aquí siempre
    # exigió PIN para llegar (propina_registrada_en ya tenía valor), así que
    # tras esto el pedido vuelve a calificar para la excepción sin PIN de
    # arriba — lo cual es intencional: un admin que corrige una propina a 0
    # la regresa al estado "pendiente de capturar", el mismo bucket que
    # `mesas_sin_propina`. El riesgo de que otro cajero capture un monto
    # distinto en esa ventana es idéntico al de cualquier primer registro
    # (ya aceptado por diseño) — no es un nuevo bypass, es el mismo caso base.
    # Diferenciar "nunca registrada" de "borrada por un admin" cambiaría la
    # semántica de ese bucket (dejaría de significar "falta capturar") y es
    # una decisión de producto, no un fix de seguridad puntual.
    propina_ef_nueva = pedido.propina_efectivo or 0
    propina_tj_nueva = pedido.propina_tarjeta or 0
    hubo_cambio_propina = (
        (data.propina_efectivo is not None and data.propina_efectivo != old_propina_efectivo)
        or (data.propina_tarjeta is not None and data.propina_tarjeta != old_propina_tarjeta)
    ) and not es_uber
    if hubo_cambio_propina:
        if (propina_ef_nueva + propina_tj_nueva) > 0:
            pedido.propina_registrada_en = get_mexico_now()
            pedido.propina_registrada_por_id = current_user.id
        else:
            pedido.propina_registrada_en = None
            pedido.propina_registrada_por_id = None

    if admin_autorizador is not None:
        db.add(
            AutorizacionPin(
                accion=accion_autorizada,
                ejecutado_por_id=current_user.id,
                autorizado_por_id=admin_autorizador.id,
                pedido_id=pedido.id,
            )
        )

    db.commit()
    db.refresh(pedido)

    # Notificar cambio de estado o actualización de propinas/pago via WebSocket
    hubo_cambio_propina_o_pago = (
        (data.propina_efectivo is not None and data.propina_efectivo != old_propina_efectivo)
        or (data.propina_tarjeta is not None and data.propina_tarjeta != old_propina_tarjeta)
        or (data.metodo_pago is not None and data.metodo_pago != old_metodo_pago)
    ) and not es_uber
    if old_estado != data.estado or hubo_cambio_propina_o_pago:
        try:
            pedido_data = {
                "id": pedido.id,
                "numero_display": pedido.numero_display,
                "nombre_cliente": pedido.nombre_cliente,
                "usuario_nombre": pedido.usuario_nombre,
                "mesa": pedido.mesa,
                "total": float(pedido.total),
                "estado": pedido.estado,
                "tipo_orden": pedido.tipo_orden,
                "sucursal_id": pedido.sucursal_id,
                "fecha_creacion": pedido.fecha_creacion.isoformat(),
                "metodo_pago": pedido.metodo_pago,
                "propina_efectivo": float(pedido.propina_efectivo),
                "propina_tarjeta": float(pedido.propina_tarjeta),
                "propina_total": float(pedido.propina_efectivo + pedido.propina_tarjeta),
                "articulos_pedido": [
                    {
                        "id": a.id,
                        "cantidad": a.cantidad,
                        "precio_cobrado": float(a.precio_cobrado),
                        "modificaciones": a.modificaciones,
                        "estado_item": a.estado_item,
                        "platillo": {
                            "nombre": a.platillo.nombre,
                            "kds_name": a.platillo.kds_name,
                            "categoria": a.platillo.categoria,
                        }
                        if a.platillo
                        else None,
                    }
                    for a in pedido.articulos_pedido
                ],
            }
            enqueue_event(
                WsEvent(
                    type="pedido_estado_changed",
                    payload={
                        "pedido_id": pedido.id,
                        "nuevo_estado": data.estado,
                        "pedido_data": pedido_data,
                    },
                )
            )

            # Integración automática con servicio de impresión
            if data.estado == "cuenta_solicitada":
                try:
                    await print_ticket_automatic(pedido_data)
                except Exception as e:
                    logger.warning("Error en impresión automática del pedido %s: %s", pedido.id, e)
                    # No fallar la actualización del pedido por error de impresión

        except Exception as e:
            # Log del error pero no fallar la actualización del pedido
            logger.warning(
                "Notificación WebSocket fallida en cambio de estado del pedido %s: %s", pedido.id, e
            )

    if not accesos_efectivos(current_user).intersection({"mesero", "cajero", "administrador"}):
        return JSONResponse(content=jsonable_encoder(_pedido_kds(pedido)))
    return pedido


@router.put("/articulos/{articulo_id}", response_model=dict)
async def update_articulo_estado(
    articulo_id: int,
    data: ArticuloPedidoUpdate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("mesero", "cocina", "administrador")),
):
    """
    Actualizar el estado de un artículo del pedido.
    Solo cocina y administradores pueden actualizar.
    Si todos los artículos están listos, el pedido pasa a 'listo'.
    """

    # Bloquear primero el pedido: todas las ediciones de sus artículos se
    # serializan con la entrega terminal, sin invertir el orden de locks.
    pedido_id = db.query(ArticuloPedido.pedido_id).filter(ArticuloPedido.id == articulo_id).scalar()
    if pedido_id is None:
        raise HTTPException(status_code=404, detail="Artículo no encontrado")
    pedido = (
        db.query(Pedido)
        .filter(Pedido.id == pedido_id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if pedido is None or pedido.sucursal_id != current_user.sucursal_id:
        raise HTTPException(status_code=404, detail="Artículo no encontrado")
    if pedido.estado in EstadoPedido.terminales():
        raise HTTPException(
            status_code=400, detail="No se pueden modificar artículos de un pedido terminal"
        )
    articulo = (
        db.query(ArticuloPedido)
        .filter(ArticuloPedido.id == articulo_id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if articulo is None:
        raise HTTPException(status_code=404, detail="Artículo no encontrado")
    if data.estado_item not in ["pendiente", "preparando", "listo", "entregado"]:
        raise HTTPException(status_code=400, detail="Estado de artículo inválido")
    old_estado = articulo.estado_item
    articulo.estado_item = data.estado_item

    # Verificar si todos los artículos están completados (listo o entregado).
    # articulo ya está mutado en la identity map de esta sesión, así que esta
    # lectura de pedido.articulos_pedido ya lo ve reflejado.
    todos_completados = all(
        a.estado_item in ["listo", "entregado"] for a in pedido.articulos_pedido
    )

    # Si todos están completados y el pedido está en 'preparando', cambiar a
    # 'listo'. Un solo commit para todo: antes eran 2 commits separados (uno
    # para el artículo, otro para el pedido), con una ventana donde un
    # crash entre ambos dejaba el artículo "listo" pero el pedido atascado
    # en "preparando".
    pedido_estado_changed = False
    if todos_completados and pedido.estado == "preparando":
        pedido.estado = "listo"
        pedido_estado_changed = True

    db.commit()
    db.refresh(articulo)
    db.refresh(pedido)

    # Notificar cambio de artículo via WebSocket (solo si cambió)
    if old_estado != data.estado_item:
        try:
            pedido_data = {
                "id": pedido.id,
                "numero_display": pedido.numero_display,
                "nombre_cliente": pedido.nombre_cliente,
                "usuario_nombre": pedido.usuario_nombre,
                "mesa": pedido.mesa,
                "total": float(pedido.total),
                "estado": pedido.estado,
                "tipo_orden": pedido.tipo_orden,
                "sucursal_id": pedido.sucursal_id,
                "fecha_creacion": pedido.fecha_creacion.isoformat(),
                "metodo_pago": pedido.metodo_pago,
                "propina_efectivo": float(pedido.propina_efectivo),
                "propina_tarjeta": float(pedido.propina_tarjeta),
                "propina_total": float(pedido.propina_efectivo + pedido.propina_tarjeta),
                "articulos_pedido": [
                    {
                        "id": a.id,
                        "cantidad": a.cantidad,
                        "precio_cobrado": float(a.precio_cobrado),
                        "modificaciones": a.modificaciones,
                        "estado_item": a.estado_item,
                        "platillo": {
                            "nombre": a.platillo.nombre,
                            "kds_name": a.platillo.kds_name,
                            "categoria": a.platillo.categoria,
                        }
                        if a.platillo
                        else None,
                    }
                    for a in pedido.articulos_pedido
                ],
            }

            # Notificar cambio de artículo
            enqueue_event(
                WsEvent(
                    type="articulo_estado_changed",
                    payload={
                        "pedido_id": pedido.id,
                        "articulo_id": articulo.id,
                        "nuevo_estado": data.estado_item,
                        "pedido_data": pedido_data,
                    },
                )
            )

            # Si el pedido también cambió de estado, notificar eso también
            if pedido_estado_changed:
                enqueue_event(
                    WsEvent(
                        type="pedido_estado_changed",
                        payload={
                            "pedido_id": pedido.id,
                            "nuevo_estado": "listo",
                            "pedido_data": pedido_data,
                        },
                    )
                )

        except Exception as e:
            # Log del error pero no fallar la actualización del artículo
            logger.warning(
                "Notificación WebSocket fallida en cambio de estado de artículo %s: %s",
                articulo_id,
                e,
            )

    return {
        "articulo_id": articulo.id,
        "estado_item": articulo.estado_item,
        "pedido_id": pedido.id,
        "pedido_estado": pedido.estado,
    }


@router.put("/{pedido_id}/agregar-articulos", response_model=PedidoResponse)
async def agregar_articulos_pedido(
    pedido_id: int,
    data: AgregarArticulosRequest,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("mesero", "administrador")),
):
    """
    Agregar artículos a un pedido existente.
    Comportamiento diferente según el estado del pedido:
    - pendiente: Agregar al pedido actual, re-enviar completo a KDS
    - preparando/listo/entregado: Agregar al pedido, enviar SOLO artículos nuevos a KDS
    """

    # Validar que hay artículos
    if len(data.articulos) == 0:
        raise HTTPException(status_code=400, detail="Debe agregar al menos un artículo")

    # Buscar el pedido
    pedido = (
        db.query(Pedido)
        .filter(Pedido.id == pedido_id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    if current_user.rol != "administrador" and pedido.sucursal_id != current_user.sucursal_id:
        raise HTTPException(status_code=403, detail="No tienes permisos para modificar este pedido")
    if pedido.estado in EstadoPedido.terminales():
        raise HTTPException(status_code=403, detail="Autorización de analíticas requerida")

    # Idempotencia: si este client_request_id ya agregó artículos a este pedido, devolverlo.
    # Cada fila guarda "<client_request_id>:<índice>" (ver más abajo, un batch
    # de varios artículos comparte el client_request_id del request), por eso
    # el filtro es un prefijo y no una igualdad exacta.
    if data.client_request_id:
        articulos_existentes = (
            db.query(ArticuloPedido)
            .filter(
                ArticuloPedido.pedido_id == pedido_id,
                ArticuloPedido.client_request_id.startswith(
                    f"{data.client_request_id}:", autoescape=True
                ),
            )
            .all()
        )
        if articulos_existentes:
            logger.info(
                "Replay idempotente: client_request_id %s ya agregó artículos al pedido %s",
                data.client_request_id,
                pedido_id,
            )
            return pedido

    # Validar que el pedido no esté en estados finales
    if pedido.estado in [
        "cuenta_solicitada",
        "pagado",
        "cancelado",
        "dividido",
        EstadoPedido.ENTREGADO_REPARTIDOR,
    ]:
        raise HTTPException(
            status_code=400,
            detail=f"No se pueden agregar artículos a pedidos en estado '{pedido.estado}'",
        )

    # Validar permisos de acceso por sucursal
    if current_user.rol != "administrador" and pedido.sucursal_id != current_user.sucursal_id:
        raise HTTPException(status_code=403, detail="No tienes permisos para modificar este pedido")

    # Validar y procesar artículos
    articulos_calculados = []
    total_agregado = Decimal("0")

    for articulo_data in data.articulos:
        # Validar que el platillo existe
        platillo = db.query(Platillo).filter(Platillo.id == articulo_data.platillo_id).first()
        if not platillo:
            raise HTTPException(
                status_code=400, detail=f"Platillo con ID {articulo_data.platillo_id} no encontrado"
            )

        # Validar que el platillo esté disponible
        if platillo.estado != "disponible":
            raise HTTPException(
                status_code=400, detail=f"El platillo '{platillo.nombre}' no está disponible"
            )

        # Validar cantidad
        if articulo_data.cantidad <= 0:
            raise HTTPException(status_code=400, detail="La cantidad debe ser mayor a 0")

        # Calcular precio
        precio_cobrado = platillo.precio * articulo_data.cantidad
        total_agregado += precio_cobrado

        # Crear artículo calculado
        articulo_calculado = {
            "platillo_id": articulo_data.platillo_id,
            "cantidad": articulo_data.cantidad,
            "precio_cobrado": float(precio_cobrado),  # Convertir a float para JSON
            "modificaciones": articulo_data.modificaciones or "",
        }
        articulos_calculados.append(articulo_calculado)

    # Crear los nuevos artículos. client_request_id lleva el índice dentro del
    # batch ("<client_request_id>:<i>") porque el UniqueConstraint es por
    # (pedido_id, client_request_id): sin el índice, un batch de 2+ artículos
    # con el mismo client_request_id de request violaría la unicidad consigo
    # mismo en el mismo insert.
    nuevos_articulos = []
    for i, articulo_data in enumerate(articulos_calculados):
        # Obtener el platillo para verificar si es bebida
        platillo = db.query(Platillo).filter(Platillo.id == articulo_data["platillo_id"]).first()

        # Todos los items inician en pendiente; bebidas se marcan manualmente por mesero si aplica
        estado_inicial = "pendiente"

        articulo = ArticuloPedido(
            pedido_id=pedido.id,
            platillo_id=articulo_data["platillo_id"],
            cantidad=articulo_data["cantidad"],
            precio_cobrado=articulo_data["precio_cobrado"],
            modificaciones=articulo_data["modificaciones"],
            estado_item=estado_inicial,
            client_request_id=f"{data.client_request_id}:{i}" if data.client_request_id else None,
        )
        db.add(articulo)
        nuevos_articulos.append(articulo)

    # Actualizar total del pedido
    pedido.total += total_agregado

    # Reactivar pedidos listos o entregados sin alterar artículos anteriores.
    estado_original = pedido.estado
    if pedido.estado in ("listo", "entregado"):
        pedido.estado = "pendiente"
        if estado_original == "entregado":
            # Conservar el comportamiento previo para pedidos ya entregados.
            pedido.fecha_creacion = get_mexico_now()

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # Carrera: otro request concurrente con el mismo client_request_id ya
        # insertó este batch (ambos pasaron el chequeo de arriba antes de que
        # cualquiera commiteara). Mismo patrón que create_pedido: no
        # reintentar, devolver el pedido tal como quedó por el ganador.
        if data.client_request_id:
            articulos_existentes = (
                db.query(ArticuloPedido)
                .filter(
                    ArticuloPedido.pedido_id == pedido_id,
                    ArticuloPedido.client_request_id.startswith(
                        f"{data.client_request_id}:", autoescape=True
                    ),
                )
                .all()
            )
            if articulos_existentes:
                logger.info(
                    "Carrera idempotente: client_request_id %s ya agregó artículos al pedido %s",
                    data.client_request_id,
                    pedido_id,
                )
                db.refresh(pedido)
                if (
                    current_user.rol != "administrador"
                    and pedido.sucursal_id != current_user.sucursal_id
                ):
                    raise HTTPException(status_code=403, detail="No tienes acceso a este reintento")
                if pedido.estado in EstadoPedido.terminales():
                    raise HTTPException(
                        status_code=403, detail="Autorización de analíticas requerida"
                    )
                return pedido
        raise
    db.refresh(pedido)

    # Notificaciones WebSocket según el estado
    try:
        pedido_data = {
            "id": pedido.id,
            "numero_display": pedido.numero_display,
            "nombre_cliente": pedido.nombre_cliente,
            "usuario_nombre": pedido.usuario_nombre,
            "mesa": pedido.mesa,
            "total": float(pedido.total),
            "estado": pedido.estado,
            "tipo_orden": pedido.tipo_orden,
            "sucursal_id": pedido.sucursal_id,
            "fecha_creacion": pedido.fecha_creacion.isoformat(),
            "articulos_pedido": [
                {
                    "id": a.id,
                    "cantidad": a.cantidad,
                    "precio_cobrado": float(a.precio_cobrado),
                    "modificaciones": a.modificaciones,
                    "estado_item": a.estado_item,
                    "platillo": {
                        "nombre": a.platillo.nombre,
                        "kds_name": a.platillo.kds_name,
                        "categoria": a.platillo.categoria,
                    }
                    if a.platillo
                    else None,
                }
                for a in pedido.articulos_pedido
            ],
        }

        # Siempre enviar actualización del pedido completo
        # Esto agrupa los artículos nuevos con los existentes visualmente en lugar de crear un "-A" temporal
        enqueue_event(
            WsEvent(
                type="pedido_estado_changed",
                payload={
                    "pedido_id": pedido.id,
                    "nuevo_estado": pedido.estado,
                    "pedido_data": pedido_data,
                },
            )
        )

    except Exception as e:
        # Log del error pero no fallar la operación
        logger.warning(
            "Notificación WebSocket fallida al agregar artículos al pedido %s: %s", pedido_id, e
        )

    return pedido


@router.put("/{pedido_id}/actualizar-articulos", response_model=PedidoResponse)
async def actualizar_articulos_pedido(
    pedido_id: int,
    data: ActualizarArticulosPedidoRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("mesero", "administrador", "cajero")),
):
    """
    Actualizar artículos de un pedido existente.
    Permitido para pedidos en cualquier estado excepto finales.
    """

    # Buscar el pedido
    pedido = (
        db.query(Pedido)
        .filter(Pedido.id == pedido_id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    # Validar que el pedido no esté en estados finales
    if pedido.estado in ["pagado", "cancelado", "dividido", EstadoPedido.ENTREGADO_REPARTIDOR]:
        raise HTTPException(
            status_code=400, detail=f"No se pueden modificar pedidos en estado '{pedido.estado}'"
        )

    # Validar permisos de acceso por sucursal
    if current_user.rol != "administrador" and pedido.sucursal_id != current_user.sucursal_id:
        raise HTTPException(status_code=403, detail="No tienes permisos para modificar este pedido")

    # Solo el dueño con permiso de Meseros puede borrar sin PIN mientras
    # el pedido está pendiente. La autorización depende de la cuenta y el
    # pedido, nunca de la pantalla declarada por el cliente.
    articulos_actuales = {a.id: a for a in pedido.articulos_pedido}
    hay_eliminaciones = any(
        a.cantidad == 0
        or (a.id in articulos_actuales and a.cantidad < articulos_actuales[a.id].cantidad)
        for a in data.articulos
    )
    admin_autorizador = None
    if hay_eliminaciones:
        accesos = accesos_efectivos(current_user)
        excepcion_mesero = (
            "mesero" in accesos
            and pedido.usuario_id == current_user.id
            and pedido.estado == EstadoPedido.PENDIENTE
        )
        if not excepcion_mesero:
            if not accesos.intersection({"cajero", "administrador"}):
                raise HTTPException(
                    status_code=403, detail="No puedes borrar artículos de este pedido"
                )
            admin_autorizador = await verificar_pin_admin(
                db, data.pin_autorizacion, request, current_user
            )

    # Obtener artículos actuales del pedido
    nuevo_total = sum((a.precio_cobrado for a in articulos_actuales.values()), Decimal("0"))

    # Procesar cada artículo actualizado
    for articulo_data in data.articulos:
        articulo_id = articulo_data.id
        nueva_cantidad = articulo_data.cantidad

        # Validar que el artículo pertenece a este pedido
        if articulo_id not in articulos_actuales:
            if nueva_cantidad == 0:
                # Ya fue eliminado en un intento previo, ignorar de forma idempotente
                continue
            raise HTTPException(
                status_code=400, detail=f"Artículo con ID {articulo_id} no pertenece a este pedido"
            )

        articulo = articulos_actuales[articulo_id]

        precio_anterior = articulo.precio_cobrado
        cantidad_anterior = articulo.cantidad
        nuevo_total -= precio_anterior

        if nueva_cantidad == 0:
            # Eliminar artículo
            db.delete(articulo)
            continue

        # Actualizar artículo
        articulo.cantidad = nueva_cantidad
        if "modificaciones" in articulo_data.model_fields_set:
            articulo.modificaciones = articulo_data.modificaciones

        # Recalcular precio basado en nueva cantidad
        articulo.precio_cobrado = precio_anterior / cantidad_anterior * nueva_cantidad
        nuevo_total += articulo.precio_cobrado

    # Actualizar total del pedido
    pedido.total = nuevo_total

    if admin_autorizador is not None:
        db.add(
            AutorizacionPin(
                accion="borrar_articulo",
                ejecutado_por_id=current_user.id,
                autorizado_por_id=admin_autorizador.id,
                pedido_id=pedido.id,
            )
        )

    # Commit cambios
    db.commit()
    db.refresh(pedido)

    # Notificar via WebSocket que el pedido se actualizó
    try:
        pedido_data = {
            "id": pedido.id,
            "numero_display": pedido.numero_display,
            "nombre_cliente": pedido.nombre_cliente,
            "usuario_nombre": pedido.usuario_nombre,
            "mesa": pedido.mesa,
            "total": float(pedido.total),
            "estado": pedido.estado,
            "tipo_orden": pedido.tipo_orden,
            "sucursal_id": pedido.sucursal_id,
            "fecha_creacion": pedido.fecha_creacion.isoformat(),
            "articulos_pedido": [
                {
                    "id": a.id,
                    "cantidad": a.cantidad,
                    "precio_cobrado": float(a.precio_cobrado),
                    "modificaciones": a.modificaciones,
                    "estado_item": a.estado_item,
                    "platillo": {
                        "nombre": a.platillo.nombre,
                        "kds_name": a.platillo.kds_name,
                        "categoria": a.platillo.categoria,
                    }
                    if a.platillo
                    else None,
                }
                for a in pedido.articulos_pedido
            ],
        }

        enqueue_event(
            WsEvent(
                type="pedido_estado_changed",
                payload={
                    "pedido_id": pedido.id,
                    "nuevo_estado": pedido.estado,
                    "pedido_data": pedido_data,
                },
            )
        )
        logger.info("Evento WS encolado: pedido %s actualizado", pedido.id)

    except Exception as e:
        # Log del error pero no fallar la operación
        logger.warning(
            "Notificación WebSocket fallida al actualizar artículos del pedido %s: %s",
            pedido.id,
            e,
            exc_info=True,
        )

    return pedido


@router.post("/{pedido_id}/imprimir", response_model=dict)
async def imprimir_ticket_pedido(
    pedido_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("mesero", "cajero", "administrador")),
    credentials: HTTPAuthorizationCredentials = Depends(security),
    x_analytics_token: Optional[str] = Header(default=None),
):
    """
    Imprimir el ticket de un pedido manualmente.
    Disponible para meseros, cajeros y administradores.
    """
    pedido = db.query(Pedido).filter(Pedido.id == pedido_id).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")

    # Validar permisos de acceso por sucursal antes de revelar estado o contenido
    if current_user.rol != "administrador" and pedido.sucursal_id != current_user.sucursal_id:
        raise HTTPException(status_code=403, detail="No tienes permisos para imprimir este pedido")

    if pedido.estado in EstadoPedido.terminales():
        verificar_acceso(x_analytics_token, credentials, current_user, db)
        raise HTTPException(
            status_code=409,
            detail="Para reimprimir un pedido final usa el historial autorizado de Caja",
        )

    # Validar que el pedido tiene artículos
    if not pedido.articulos_pedido:
        raise HTTPException(status_code=400, detail="El pedido no tiene artículos para imprimir")

    # Preparar datos para impresión
    pedido_data = {
        "id": pedido.id,
        "numero_display": pedido.numero_display,
        "nombre_cliente": pedido.nombre_cliente,
        "mesa": pedido.mesa,
        "total": float(pedido.total),
        "estado": pedido.estado,
        "tipo_orden": pedido.tipo_orden,
        "sucursal_id": pedido.sucursal_id,
        "fecha_creacion": pedido.fecha_creacion.isoformat(),
        "fecha_salida": pedido.fecha_pago.isoformat() if pedido.fecha_pago else None,
        "articulos_pedido": [
            {
                "cantidad": a.cantidad,
                "precio_cobrado": float(a.precio_cobrado),
                "modificaciones": a.modificaciones,
                "platillo": {"nombre": a.platillo.nombre} if a.platillo else None,
            }
            for a in pedido.articulos_pedido
        ],
    }

    # Programar impresión en segundo plano; no bloquea la respuesta
    try:
        background_tasks.add_task(print_ticket_automatic, pedido_data)
        return {"status": "ok", "message": "Ticket en cola de impresión"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al imprimir: {str(e)}")
