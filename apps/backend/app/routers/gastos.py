import hashlib
import json
import logging
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.cache import catalogos_cache
from app.db.session import get_db
from app.deps import accesos_efectivos, require_roles
from app.models import (
    Articulo,
    CategoriaArticulo,
    ConceptoGasto,
    Gasto,
    GastoDetalle,
    NominaDetalle,
    OperacionGasto,
    Proveedor,
    Turno,
    Usuario,
    get_local_datetime,
)
from app.schemas import (
    ArticuloCreate,
    ArticuloResponse,
    CategoriaArticuloCreate,
    CategoriaArticuloResponse,
    ConceptoGastoCreate,
    ConceptoGastoResponse,
    ConceptoPendiente,
    GastoCreate,
    GastoPorArticulo,
    GastoPorCategoria,
    GastoPorConcepto,
    GastoPorProveedor,
    GastoResponse,
    GastosResumenResponse,
    GastoTimeline,
    GastoTopProveedor,
    HistorialPrecioItem,
    HistorialPreciosResponse,
    PaginatedGastosResponse,
    ProveedorCreate,
    ProveedorResponse,
    UsuarioResponse,
)
from app.services.conceptos_gasto import estado_concepto
from app.services.storage_cleanup import programar_borrado
from app.utils.timezone import get_mexico_now, jornada_de, rango_jornada

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/gastos", tags=["gastos"])

TIPOS_GASTO = {"directo", "indirecto", "nomina"}
METODOS_PAGO = {"efectivo", "tarjeta"}
UNIDADES_PERMITIDAS = {"kg", "g", "lt", "ml", "pza", "caja", "paq"}


def _normalize_decimal(value: Decimal) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _parse_date(value: Optional[str], label: str) -> Optional[date]:
    if value is None or value == "":
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Formato de {label} inválido. Use YYYY-MM-DD")


# Ventana tras el cierre en que un cajero/compras aún puede ligar un gasto al turno.
VENTANA_TURNO_CERRADO = timedelta(hours=24)


def _validate_gasto_inputs(data: GastoCreate) -> None:
    if data.tipo_gasto not in TIPOS_GASTO:
        raise HTTPException(status_code=400, detail="Tipo de gasto inválido")
    if data.metodo_pago not in METODOS_PAGO:
        raise HTTPException(status_code=400, detail="Método de pago inválido")
    if data.tipo_gasto == "nomina":
        if data.concepto_id is not None:
            raise HTTPException(status_code=400, detail="Solo un gasto indirecto lleva concepto")
        if data.detalles:
            raise HTTPException(status_code=400, detail="Nómina no lleva detalles de artículos")
        if not data.nomina_detalles:
            raise HTTPException(
                status_code=400, detail="Se requiere al menos un empleado en la nómina"
            )
    else:
        if data.nomina_detalles:
            raise HTTPException(status_code=400, detail="Solo la nómina lleva empleados")
        if data.concepto_id is not None and data.tipo_gasto != "indirecto":
            raise HTTPException(status_code=400, detail="Solo un gasto indirecto lleva concepto")
        # Registro rápido: el proveedor es opcional (compra suelta) y, si hay un
        # total capturado a mano, tampoco se exigen líneas de artículos.
        if not data.detalles and data.total_manual is None:
            raise HTTPException(status_code=400, detail="Captura un total o al menos un artículo")
        if data.total_manual is not None and data.total_manual <= 0 and not data.detalles:
            raise HTTPException(status_code=400, detail="El total debe ser mayor a 0")


def _resolve_concepto(
    db: Session, data: GastoCreate, sucursal_id: int, actual: Optional[int] = None
) -> Optional[int]:
    """Valida el concepto del gasto. En update, si el cliente no lo manda se conserva `actual`."""
    if "concepto_id" not in data.model_fields_set and actual is not None:
        return actual
    if data.concepto_id is None:
        return None
    concepto = (
        db.query(ConceptoGasto)
        .filter(ConceptoGasto.id == data.concepto_id, ConceptoGasto.sucursal_id == sucursal_id)
        .first()
    )
    if concepto is None:
        raise HTTPException(status_code=404, detail="Concepto no encontrado")
    # Imprevistos (tubería rota, reparaciones): sin descripción no se sabe qué fue.
    if concepto.frecuencia == "eventual" and not (data.descripcion or "").strip():
        raise HTTPException(status_code=400, detail="Describe qué pasó en este gasto")
    return concepto.id


def _build_nomina_detalles(
    detalles_data: List,
    db: Session,
    sucursal_id: int,
) -> tuple[list[NominaDetalle], Decimal]:
    """Valida empleados (misma sucursal, activos) y arma las líneas de nómina."""
    usuario_ids = [d.usuario_id for d in detalles_data]
    if len(usuario_ids) != len(set(usuario_ids)):
        raise HTTPException(status_code=400, detail="Empleado repetido en la nómina")
    usuarios = (
        db.query(Usuario)
        .filter(
            Usuario.id.in_(usuario_ids),
            Usuario.sucursal_id == sucursal_id,
            Usuario.activo == True,  # noqa: E712
        )
        .all()
    )
    if len(usuarios) != len(set(usuario_ids)):
        raise HTTPException(
            status_code=400, detail="Hay empleados inválidos, inactivos o de otra sucursal"
        )
    detalles = []
    total = Decimal("0.00")
    for d in detalles_data:
        monto = _normalize_decimal(d.monto)
        if monto <= 0:
            raise HTTPException(
                status_code=400, detail="El monto de cada empleado debe ser mayor a 0"
            )
        total += monto
        detalles.append(NominaDetalle(usuario_id=d.usuario_id, monto=monto, notas=d.notas))
    total = _normalize_decimal(total)
    if total <= 0:
        raise HTTPException(status_code=400, detail="El total de la nómina debe ser mayor a 0")
    return detalles, total


class ProveedorSugerido(BaseModel):
    id: int
    nombre: str
    articulos: int
    compras: int


@router.get("/proveedores/sugerencias", response_model=List[ProveedorSugerido])
def sugerir_proveedores(
    articulo_id: List[int] = Query(..., min_length=1, max_length=50),
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    """Ordena proveedores por cobertura, frecuencia de compras y recencia."""
    if current_user.sucursal_id is None or any(i <= 0 for i in articulo_id):
        raise HTTPException(status_code=400, detail="Sucursal o artículos inválidos")
    cobertura = func.count(func.distinct(GastoDetalle.articulo_id))
    compras = func.count(func.distinct(Gasto.id))
    ultima_compra = func.max(Gasto.fecha_gasto)
    filas = (
        db.query(Proveedor.id, Proveedor.nombre, cobertura, compras, ultima_compra)
        .join(Gasto, Gasto.proveedor_id == Proveedor.id)
        .join(GastoDetalle, GastoDetalle.gasto_id == Gasto.id)
        .filter(
            Proveedor.sucursal_id == current_user.sucursal_id,
            Gasto.sucursal_id == current_user.sucursal_id,
            GastoDetalle.articulo_id.in_(set(articulo_id)),
        )
        .group_by(Proveedor.id, Proveedor.nombre)
        .order_by(cobertura.desc(), compras.desc(), ultima_compra.desc(), Proveedor.id)
        .all()
    )
    return [
        {"id": row[0], "nombre": row[1], "articulos": row[2], "compras": row[3]} for row in filas
    ]


@router.get("/proveedores", response_model=List[ProveedorResponse])
def list_proveedores(
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    cache_key = f"proveedores:{current_user.sucursal_id}"
    cached = catalogos_cache.get(cache_key)
    if cached is not None:
        return cached
    query = db.query(Proveedor)
    if current_user.sucursal_id is not None:
        query = query.filter(Proveedor.sucursal_id == current_user.sucursal_id)
    result = [
        ProveedorResponse.model_validate(p)
        for p in query.order_by(func.lower(Proveedor.nombre).asc()).all()
    ]
    catalogos_cache.set(cache_key, result)
    return result


@router.post("/proveedores", response_model=ProveedorResponse, status_code=status.HTTP_201_CREATED)
def create_proveedor(
    data: ProveedorCreate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    proveedor = Proveedor(
        nombre=data.nombre,
        telefono=data.telefono,
        direccion=data.direccion,
        notas=data.notas,
        sucursal_id=current_user.sucursal_id,
    )
    db.add(proveedor)
    db.commit()
    db.refresh(proveedor)
    catalogos_cache.invalidate_prefix("proveedores:")
    return proveedor


@router.put("/proveedores/{proveedor_id}", response_model=ProveedorResponse)
def update_proveedor(
    proveedor_id: int,
    data: ProveedorCreate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    proveedor = db.query(Proveedor).filter(Proveedor.id == proveedor_id).first()
    if not proveedor:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado")
    if current_user.sucursal_id is not None and proveedor.sucursal_id != current_user.sucursal_id:
        raise HTTPException(status_code=403, detail="No autorizado para editar este proveedor")
    proveedor.nombre = data.nombre
    proveedor.telefono = data.telefono
    proveedor.direccion = data.direccion
    proveedor.notas = data.notas
    db.commit()
    db.refresh(proveedor)
    catalogos_cache.invalidate_prefix("proveedores:")
    return proveedor


@router.get("/categorias-articulo", response_model=List[CategoriaArticuloResponse])
def list_categorias_articulo(
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    cached = catalogos_cache.get("categorias_articulo")
    if cached is not None:
        return cached
    result = [
        CategoriaArticuloResponse.model_validate(c)
        for c in db.query(CategoriaArticulo)
        .order_by(func.lower(CategoriaArticulo.nombre).asc())
        .all()
    ]
    catalogos_cache.set("categorias_articulo", result)
    return result


@router.post(
    "/categorias-articulo",
    response_model=CategoriaArticuloResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_categoria_articulo(
    data: CategoriaArticuloCreate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    existing = db.query(CategoriaArticulo).filter(CategoriaArticulo.nombre == data.nombre).first()
    if existing:
        raise HTTPException(status_code=400, detail="La categoría ya existe")
    categoria = CategoriaArticulo(nombre=data.nombre)
    db.add(categoria)
    db.commit()
    db.refresh(categoria)
    catalogos_cache.invalidate("categorias_articulo")
    return categoria


@router.put("/categorias-articulo/{categoria_id}", response_model=CategoriaArticuloResponse)
def update_categoria_articulo(
    categoria_id: int,
    data: CategoriaArticuloCreate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    categoria = db.query(CategoriaArticulo).filter(CategoriaArticulo.id == categoria_id).first()
    if not categoria:
        raise HTTPException(status_code=404, detail="Categoría no encontrada")
    categoria.nombre = data.nombre
    db.commit()
    db.refresh(categoria)
    catalogos_cache.invalidate("categorias_articulo")
    return categoria


@router.get("/articulos", response_model=List[ArticuloResponse])
def list_articulos(
    categoria_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    query = db.query(Articulo).options(joinedload(Articulo.categoria))
    if categoria_id is not None:
        query = query.filter(Articulo.categoria_id == categoria_id)
    return query.order_by(func.lower(Articulo.nombre).asc()).all()


@router.post("/articulos", response_model=ArticuloResponse, status_code=status.HTTP_201_CREATED)
def create_articulo(
    data: ArticuloCreate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    if data.unidad not in UNIDADES_PERMITIDAS:
        raise HTTPException(status_code=400, detail="Unidad inválida")
    categoria = (
        db.query(CategoriaArticulo).filter(CategoriaArticulo.id == data.categoria_id).first()
    )
    if not categoria:
        raise HTTPException(status_code=404, detail="Categoría no encontrada")
    articulo = Articulo(
        nombre=data.nombre,
        unidad=data.unidad,
        costo_estandar=_normalize_decimal(data.costo_estandar),
        categoria_id=data.categoria_id,
    )
    db.add(articulo)
    db.commit()
    db.refresh(articulo)
    return articulo


@router.put("/articulos/{articulo_id}", response_model=ArticuloResponse)
def update_articulo(
    articulo_id: int,
    data: ArticuloCreate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    if data.unidad not in UNIDADES_PERMITIDAS:
        raise HTTPException(status_code=400, detail="Unidad inválida")
    articulo = db.query(Articulo).filter(Articulo.id == articulo_id).first()
    if not articulo:
        raise HTTPException(status_code=404, detail="Artículo no encontrado")
    categoria = (
        db.query(CategoriaArticulo).filter(CategoriaArticulo.id == data.categoria_id).first()
    )
    if not categoria:
        raise HTTPException(status_code=404, detail="Categoría no encontrada")
    articulo.nombre = data.nombre
    articulo.unidad = data.unidad
    articulo.costo_estandar = _normalize_decimal(data.costo_estandar)
    articulo.categoria_id = data.categoria_id
    db.commit()
    db.refresh(articulo)
    return articulo


@router.delete("/articulos/{articulo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_articulo(
    articulo_id: int,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    articulo = db.query(Articulo).filter(Articulo.id == articulo_id).first()
    if not articulo:
        raise HTTPException(status_code=404, detail="Artículo no encontrado")
    en_uso = db.query(GastoDetalle.id).filter(GastoDetalle.articulo_id == articulo_id).first()
    if en_uso:
        raise HTTPException(
            status_code=409,
            detail="El artículo tiene compras registradas y no se puede eliminar",
        )
    db.delete(articulo)
    db.commit()


def _build_gasto_detalles(
    detalles_data: List,
    db: Session,
) -> tuple[list[GastoDetalle], Decimal]:
    if not detalles_data:
        return [], Decimal("0.00")
    articulo_ids = [detalle.articulo_id for detalle in detalles_data]
    articulos = db.query(Articulo).filter(Articulo.id.in_(articulo_ids)).all()
    if len(articulos) != len(set(articulo_ids)):
        raise HTTPException(status_code=400, detail="Hay artículos inválidos en el detalle")
    detalles = []
    subtotal = Decimal("0.00")
    for detalle in detalles_data:
        cantidad = _normalize_decimal(detalle.cantidad)
        precio_unitario = _normalize_decimal(detalle.precio_unitario)
        # Respetar el total de línea si el cliente lo envía (permite ajustes
        # manuales "por si hay algún cambio"); si no, calcularlo.
        if getattr(detalle, "subtotal_linea", None) is not None:
            subtotal_linea = _normalize_decimal(detalle.subtotal_linea)
        else:
            subtotal_linea = _normalize_decimal(cantidad * precio_unitario)
        subtotal += subtotal_linea
        detalles.append(
            GastoDetalle(
                articulo_id=detalle.articulo_id,
                cantidad=cantidad,
                precio_unitario=precio_unitario,
                subtotal_linea=subtotal_linea,
            )
        )
    subtotal = _normalize_decimal(subtotal)
    return detalles, subtotal


@router.get("/conceptos", response_model=List[ConceptoGastoResponse])
def list_conceptos(
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    return (
        db.query(ConceptoGasto)
        .filter(ConceptoGasto.sucursal_id == current_user.sucursal_id)
        .order_by(func.lower(ConceptoGasto.nombre).asc())
        .all()
    )


@router.get("/conceptos/pendientes", response_model=List[ConceptoPendiente])
def list_conceptos_pendientes(
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    """Conceptos activos con su estado de pago; pendientes/vencidos primero."""
    conceptos = (
        db.query(ConceptoGasto)
        .filter(
            ConceptoGasto.sucursal_id == current_user.sucursal_id,
            ConceptoGasto.activo == True,  # noqa: E712
        )
        .all()
    )
    ultimos = dict(
        db.query(Gasto.concepto_id, func.max(Gasto.fecha_gasto))
        .filter(
            Gasto.sucursal_id == current_user.sucursal_id,
            Gasto.concepto_id.in_([c.id for c in conceptos]),
        )
        .group_by(Gasto.concepto_id)
        .all()
    )
    hoy = jornada_de(get_mexico_now())
    orden = {"vencido": 0, "pendiente": 1, "al_corriente": 2}
    items = []
    for c in conceptos:
        ultimo = ultimos.get(c.id)
        estado = estado_concepto(
            c.frecuencia, c.dia_vencimiento, ultimo, hoy, jornada_de, c.intervalo_dias
        )
        items.append(ConceptoPendiente(concepto=c, ultimo_gasto=ultimo, estado=estado))
    items.sort(key=lambda i: (orden[i.estado], i.concepto.nombre.lower()))
    return items


@router.post("/conceptos", response_model=ConceptoGastoResponse, status_code=201)
def create_concepto(
    data: ConceptoGastoCreate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    concepto = ConceptoGasto(**data.model_dump(), sucursal_id=current_user.sucursal_id)
    db.add(concepto)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Ya existe un concepto con ese nombre")
    db.refresh(concepto)
    return concepto


@router.put("/conceptos/{concepto_id}", response_model=ConceptoGastoResponse)
def update_concepto(
    concepto_id: int,
    data: ConceptoGastoCreate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    concepto = (
        db.query(ConceptoGasto)
        .filter(
            ConceptoGasto.id == concepto_id,
            ConceptoGasto.sucursal_id == current_user.sucursal_id,
        )
        .first()
    )
    if concepto is None:
        raise HTTPException(status_code=404, detail="Concepto no encontrado")
    for campo, valor in data.model_dump().items():
        setattr(concepto, campo, valor)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Ya existe un concepto con ese nombre")
    db.refresh(concepto)
    return concepto


@router.get("/empleados", response_model=List[UsuarioResponse])
def list_empleados_nomina(
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    """Empleados activos de la sucursal del usuario, para armar la nómina."""
    return (
        db.query(Usuario)
        .filter(
            Usuario.sucursal_id == current_user.sucursal_id,
            Usuario.activo == True,  # noqa: E712
        )
        .order_by(Usuario.nombre)
        .all()
    )


def _replay_gasto(db: Session, operation: OperacionGasto, fingerprint: str, user: Usuario) -> Gasto:
    if operation.usuario_id != user.id:
        raise HTTPException(status_code=403, detail="La operación pertenece a otro usuario")
    if operation.payload_hash != fingerprint:
        raise HTTPException(status_code=409, detail="La clave ya se usó con otro contenido")
    gasto = db.get(Gasto, operation.gasto_id) if operation.gasto_id else None
    if gasto is None:
        raise HTTPException(status_code=410, detail="El gasto de esta operación fue eliminado")
    return gasto


@router.post("/", response_model=GastoResponse, status_code=status.HTTP_201_CREATED)
def create_gasto(
    data: GastoCreate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    if data.tipo_gasto == "nomina" and not (
        accesos_efectivos(current_user) & {"administrador", "compras"}
    ):
        raise HTTPException(status_code=403, detail="No tienes acceso a nómina")
    fingerprint = hashlib.sha256(
        json.dumps(
            data.model_dump(mode="json", exclude={"client_request_id"}),
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    request_id = str(data.client_request_id) if data.client_request_id else None
    operation = None
    if request_id:
        operation = (
            db.query(OperacionGasto)
            .filter_by(sucursal_id=current_user.sucursal_id, client_request_id=request_id)
            .first()
        )
        if operation:
            return _replay_gasto(db, operation, fingerprint, current_user)
        operation = OperacionGasto(
            sucursal_id=current_user.sucursal_id,
            usuario_id=current_user.id,
            client_request_id=request_id,
            payload_hash=fingerprint,
        )
        db.add(operation)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            existing = (
                db.query(OperacionGasto)
                .filter_by(sucursal_id=current_user.sucursal_id, client_request_id=request_id)
                .one()
            )
            return _replay_gasto(db, existing, fingerprint, current_user)
    _validate_gasto_inputs(data)
    # El turno viene del cliente: debe existir y ser de la sucursal del usuario.
    # No se exige que siga abierto: la cola offline puede entregar el gasto
    # después del cierre y el turno_id sigue siendo el correcto.
    if data.turno_id is not None and data.tipo_gasto != "nomina":
        turno = (
            db.query(Turno)
            .filter(Turno.id == data.turno_id, Turno.sucursal_id == current_user.sucursal_id)
            .first()
        )
        if turno is None:
            raise HTTPException(status_code=400, detail="Turno inválido")
        # Turno cerrado: solo entrega tardía de la cola offline (ventana corta);
        # el turno es compartido por la sucursal, no se ata a un cajero.
        if (
            turno.estado != "abierto"
            and current_user.rol != "administrador"
            and (
                turno.fecha_cierre is None
                or get_mexico_now() - turno.fecha_cierre > VENTANA_TURNO_CERRADO
            )
        ):
            raise HTTPException(status_code=400, detail="Turno inválido")

    detalles: list[GastoDetalle] = []
    nomina_detalles: list[NominaDetalle] = []
    proveedor_id = None
    concepto_id = None

    if data.tipo_gasto == "nomina":
        nomina_detalles, subtotal = _build_nomina_detalles(
            data.nomina_detalles, db, current_user.sucursal_id
        )
        total = subtotal
    else:
        if data.proveedor_id is not None:
            proveedor = db.query(Proveedor).filter(Proveedor.id == data.proveedor_id).first()
            if not proveedor:
                raise HTTPException(status_code=404, detail="Proveedor no encontrado")
            if proveedor.sucursal_id != current_user.sucursal_id:
                raise HTTPException(status_code=403, detail="Proveedor no pertenece a tu sucursal")
            proveedor_id = proveedor.id
        concepto_id = _resolve_concepto(db, data, current_user.sucursal_id)
        detalles, subtotal = _build_gasto_detalles(data.detalles, db)
        total = _normalize_decimal(data.total_manual) if data.total_manual is not None else subtotal

    # Determinar fecha de gasto: si viene en el payload usarla, si no usar hora actual
    fecha_gasto = data.fecha_gasto if data.fecha_gasto else get_local_datetime()

    gasto = Gasto(
        proveedor_id=proveedor_id,
        tipo_gasto=data.tipo_gasto,
        metodo_pago=data.metodo_pago,
        descripcion=data.descripcion,
        folio=data.folio,
        subtotal=subtotal,
        total=total,
        total_manual=_normalize_decimal(data.total_manual)
        if data.total_manual is not None
        else None,
        fecha_gasto=fecha_gasto,
        notas=data.notas,
        sucursal_id=current_user.sucursal_id,
        turno_id=data.turno_id if data.tipo_gasto != "nomina" else None,
        concepto_id=concepto_id,
        detalles=detalles,
        nomina_detalles=nomina_detalles,
    )
    db.add(gasto)
    if operation is not None:
        operation.gasto = gasto
    db.commit()
    db.refresh(gasto)
    return gasto


@router.get("/", response_model=PaginatedGastosResponse)
def list_gastos(
    fecha_inicio: Optional[str] = None,
    fecha_fin: Optional[str] = None,
    proveedor_id: Optional[int] = None,
    tipo_gasto: Optional[str] = None,
    metodo_pago: Optional[str] = None,
    categoria_id: Optional[int] = None,
    sucursal_id: Optional[int] = None,
    page: int = 1,
    page_size: int = 50,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    fecha_inicio_date = _parse_date(fecha_inicio, "fecha_inicio")
    fecha_fin_date = _parse_date(fecha_fin, "fecha_fin")

    query = db.query(Gasto)
    if current_user.rol not in ("administrador", "compras"):
        query = query.filter(Gasto.tipo_gasto != "nomina")

    if current_user.rol != "administrador":
        query = query.filter(Gasto.sucursal_id == current_user.sucursal_id)
    elif sucursal_id is not None:
        query = query.filter(Gasto.sucursal_id == sucursal_id)

    if proveedor_id is not None:
        query = query.filter(Gasto.proveedor_id == proveedor_id)
    if tipo_gasto is not None:
        query = query.filter(Gasto.tipo_gasto == tipo_gasto)
    if metodo_pago is not None:
        query = query.filter(Gasto.metodo_pago == metodo_pago)
    if fecha_inicio_date is not None:
        start_dt = rango_jornada(fecha_inicio_date)[0]
        query = query.filter(Gasto.fecha_gasto >= start_dt)
    if fecha_fin_date is not None:
        end_dt = rango_jornada(fecha_fin_date)[1]
        query = query.filter(Gasto.fecha_gasto < end_dt)

    # Filtro complejo por categoría (requiere join)
    if categoria_id is not None:
        query = (
            query.join(Gasto.detalles)
            .join(GastoDetalle.articulo)
            .filter(Articulo.categoria_id == categoria_id)
            .distinct()
        )

    # Contar y sumar antes de paginar. La suma va por ids: con el join de categoría
    # un gasto con N líneas de la misma categoría se repetiría N veces.
    total = query.count()
    ids_filtrados = query.with_entities(Gasto.id).distinct().subquery()
    suma_total = (
        db.query(func.coalesce(func.sum(Gasto.total), 0))
        .filter(Gasto.id.in_(select(ids_filtrados.c.id)))
        .scalar()
    )

    # Aplicar orden y paginación
    query = (
        query.options(
            joinedload(Gasto.proveedor),
            joinedload(Gasto.concepto),
            joinedload(Gasto.detalles)
            .joinedload(GastoDetalle.articulo)
            .joinedload(Articulo.categoria),
            selectinload(Gasto.nomina_detalles).joinedload(NominaDetalle.usuario),
            selectinload(Gasto.adjuntos),
        )
        .order_by(Gasto.fecha_gasto.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    items = query.all()

    return PaginatedGastosResponse(
        items=items,
        total=total,
        suma_total=float(suma_total or 0),
        page=page,
        page_size=page_size,
    )


@router.get("/analiticas/resumen", response_model=GastosResumenResponse)
def get_gastos_analiticas(
    fecha_inicio: Optional[str] = None,
    fecha_fin: Optional[str] = None,
    sucursal_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    fecha_inicio_date = _parse_date(fecha_inicio, "fecha_inicio")
    fecha_fin_date = _parse_date(fecha_fin, "fecha_fin")

    base_query = db.query(Gasto)
    if current_user.rol not in ("administrador", "compras"):
        base_query = base_query.filter(Gasto.tipo_gasto != "nomina")

    if current_user.rol != "administrador":
        base_query = base_query.filter(Gasto.sucursal_id == current_user.sucursal_id)
    elif sucursal_id is not None:
        base_query = base_query.filter(Gasto.sucursal_id == sucursal_id)

    if fecha_inicio_date:
        start_dt = rango_jornada(fecha_inicio_date)[0]
        base_query = base_query.filter(Gasto.fecha_gasto >= start_dt)
    if fecha_fin_date:
        end_dt = rango_jornada(fecha_fin_date)[1]
        base_query = base_query.filter(Gasto.fecha_gasto < end_dt)

    # 1. Total Gastado

    total_gastado = base_query.with_entities(func.sum(Gasto.total)).scalar() or 0

    # 2. Promedio Diario
    if fecha_inicio_date and fecha_fin_date:
        dias = (fecha_fin_date - fecha_inicio_date).days + 1
        promedio_diario = float(total_gastado) / dias if dias > 0 else 0
    else:
        # Si no hay rango, calculamos sobre el rango de datos existente
        min_date = base_query.with_entities(func.min(Gasto.fecha_gasto)).scalar()
        max_date = base_query.with_entities(func.max(Gasto.fecha_gasto)).scalar()
        if min_date and max_date:
            dias = (max_date - min_date).days + 1
            promedio_diario = float(total_gastado) / dias if dias > 0 else 0
        else:
            promedio_diario = 0

    # 3. Por Categoría (más complejo porque 'nomina' no tiene articulos/categorias)
    # Estrategia: Consultar GastoDetalle -> Articulo -> Categoria para gastos normales
    # Y sumar gastos tipo 'nomina' o sin detalles como 'Otros'

    # A. Gastos con detalle
    gastos_con_detalle = (
        db.query(
            CategoriaArticulo.nombre.label("categoria"),
            func.sum(GastoDetalle.subtotal_linea).label("total"),
        )
        .join(Articulo, GastoDetalle.articulo_id == Articulo.id)
        .join(CategoriaArticulo, Articulo.categoria_id == CategoriaArticulo.id)
        .join(Gasto, GastoDetalle.gasto_id == Gasto.id)
    )

    # Aplicar mismos filtros a esta subquery
    if current_user.rol != "administrador":
        gastos_con_detalle = gastos_con_detalle.filter(
            Gasto.sucursal_id == current_user.sucursal_id
        )
    elif sucursal_id:
        gastos_con_detalle = gastos_con_detalle.filter(Gasto.sucursal_id == sucursal_id)
    # Mismo rango que base_query: jornadas inicio..fin (05:00→05:00 hora México).
    # Antes comparaba timestamptz contra un `date` (medianoche UTC) y descuadraba la categoría.
    if fecha_inicio_date:
        gastos_con_detalle = gastos_con_detalle.filter(Gasto.fecha_gasto >= start_dt)
    if fecha_fin_date:
        gastos_con_detalle = gastos_con_detalle.filter(Gasto.fecha_gasto < end_dt)

    res_categorias = gastos_con_detalle.group_by(CategoriaArticulo.nombre).all()

    por_categoria = [
        GastoPorCategoria(categoria=r.categoria, total=float(r.total or 0)) for r in res_categorias
    ]

    # B. Agregar Nomina e Indirectos sin detalle
    # Nómina
    nomina_query = base_query.filter(Gasto.tipo_gasto == "nomina")
    total_nomina = nomina_query.with_entities(func.sum(Gasto.total)).scalar() or 0
    if total_nomina > 0:
        por_categoria.append(GastoPorCategoria(categoria="Nómina", total=float(total_nomina)))

    # 4. Top Proveedor
    top_prov = (
        base_query.with_entities(
            Proveedor.id, Proveedor.nombre, func.sum(Gasto.total).label("total")
        )
        .join(Proveedor, Gasto.proveedor_id == Proveedor.id)
        .group_by(Proveedor.id, Proveedor.nombre)
        .order_by(func.sum(Gasto.total).desc())
        .first()
    )

    top_proveedor_obj = None
    if top_prov:
        top_proveedor_obj = GastoTopProveedor(
            id=top_prov.id, nombre=top_prov.nombre, total=float(top_prov.total)
        )

    # 4b. Por proveedor (lista completa; nómina queda fuera por el join)
    por_proveedor = [
        GastoPorProveedor(id=r.id, nombre=r.nombre, total=float(r.total or 0), compras=r.compras)
        for r in base_query.with_entities(
            Proveedor.id,
            Proveedor.nombre,
            func.sum(Gasto.total).label("total"),
            func.count(Gasto.id).label("compras"),
        )
        .join(Proveedor, Gasto.proveedor_id == Proveedor.id)
        .group_by(Proveedor.id, Proveedor.nombre)
        .order_by(func.sum(Gasto.total).desc())
        .all()
    ]

    # 4c. Por artículo: cantidad y costo (solo gastos con detalle)
    por_articulo = [
        GastoPorArticulo(
            id=r.id,
            nombre=r.nombre,
            unidad=r.unidad,
            categoria=r.categoria,
            cantidad=float(r.cantidad or 0),
            total=float(r.total or 0),
        )
        for r in db.query(
            Articulo.id,
            Articulo.nombre,
            Articulo.unidad,
            CategoriaArticulo.nombre.label("categoria"),
            func.sum(GastoDetalle.cantidad).label("cantidad"),
            func.sum(GastoDetalle.subtotal_linea).label("total"),
        )
        .select_from(GastoDetalle)
        .join(Articulo, GastoDetalle.articulo_id == Articulo.id)
        .outerjoin(CategoriaArticulo, Articulo.categoria_id == CategoriaArticulo.id)
        .filter(GastoDetalle.gasto_id.in_(base_query.with_entities(Gasto.id).scalar_subquery()))
        .group_by(Articulo.id, Articulo.nombre, Articulo.unidad, CategoriaArticulo.nombre)
        .order_by(func.sum(GastoDetalle.subtotal_linea).desc())
        .all()
    ]

    # 4d. Por concepto indirecto (luz, gas, renta...): no tienen detalle de artículos.
    por_concepto = [
        GastoPorConcepto(id=r.id, nombre=r.nombre, total=float(r.total or 0), pagos=r.pagos)
        for r in base_query.with_entities(
            ConceptoGasto.id,
            ConceptoGasto.nombre,
            func.sum(Gasto.total).label("total"),
            func.count(Gasto.id).label("pagos"),
        )
        .join(ConceptoGasto, Gasto.concepto_id == ConceptoGasto.id)
        .group_by(ConceptoGasto.id, ConceptoGasto.nombre)
        .order_by(func.sum(Gasto.total).desc())
        .all()
    ]

    # 5. Timeline por jornada (05:00→05:00 hora México), agrupado en Python para no
    # depender de funciones de zona horaria del dialecto.
    por_dia: dict = {}
    for ts, total in base_query.with_entities(Gasto.fecha_gasto, Gasto.total).all():
        dia = jornada_de(ts)
        por_dia[dia] = por_dia.get(dia, 0.0) + float(total or 0)
    timeline = [GastoTimeline(fecha=d.isoformat(), total=t) for d, t in sorted(por_dia.items())]

    return GastosResumenResponse(
        total_gastado=float(total_gastado),
        gasto_promedio_diario=promedio_diario,
        por_categoria=por_categoria,
        top_proveedor=top_proveedor_obj,
        por_proveedor=por_proveedor,
        por_articulo=por_articulo,
        por_concepto=por_concepto,
        timeline=timeline,
    )


@router.get("/analiticas/historial-precios/{articulo_id}", response_model=HistorialPreciosResponse)
def get_historial_precios(
    articulo_id: int,
    limit: int = 20,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    articulo = db.query(Articulo).filter(Articulo.id == articulo_id).first()
    if not articulo:
        raise HTTPException(status_code=404, detail="Artículo no encontrado")

    query = (
        db.query(
            Gasto.fecha_gasto,
            GastoDetalle.precio_unitario,
            Proveedor.nombre.label("proveedor_nombre"),
            GastoDetalle.cantidad,
        )
        .select_from(GastoDetalle)
        .join(Gasto)
        .join(Proveedor)
        .filter(GastoDetalle.articulo_id == articulo_id)
    )
    if current_user.rol != "administrador":
        query = query.filter(Gasto.sucursal_id == current_user.sucursal_id)
    rows = query.order_by(Gasto.fecha_gasto.desc()).limit(limit).all()

    items = [
        HistorialPrecioItem(
            fecha=row.fecha_gasto,
            precio_unitario=float(row.precio_unitario),
            proveedor_nombre=row.proveedor_nombre,
            cantidad_comprada=float(row.cantidad),
        )
        for row in rows
    ]

    return HistorialPreciosResponse(
        articulo_id=articulo.id, articulo_nombre=articulo.nombre, historial=items
    )


@router.get("/{gasto_id}", response_model=GastoResponse)
def get_gasto(
    gasto_id: int,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    gasto = (
        db.query(Gasto)
        .options(
            joinedload(Gasto.proveedor),
            joinedload(Gasto.concepto),
            joinedload(Gasto.detalles)
            .joinedload(GastoDetalle.articulo)
            .joinedload(Articulo.categoria),
            selectinload(Gasto.nomina_detalles).joinedload(NominaDetalle.usuario),
            selectinload(Gasto.adjuntos),
        )
        .filter(Gasto.id == gasto_id)
        .first()
    )
    if not gasto:
        raise HTTPException(status_code=404, detail="Gasto no encontrado")
    if gasto.tipo_gasto == "nomina" and not (
        accesos_efectivos(current_user) & {"administrador", "compras"}
    ):
        raise HTTPException(status_code=404, detail="Gasto no encontrado")

    if current_user.rol != "administrador" and gasto.sucursal_id != current_user.sucursal_id:
        raise HTTPException(status_code=404, detail="Gasto no encontrado")
    return gasto


@router.put("/{gasto_id}", response_model=GastoResponse)
def update_gasto(
    gasto_id: int,
    data: GastoCreate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    _validate_gasto_inputs(data)
    if data.tipo_gasto == "nomina" and not (
        accesos_efectivos(current_user) & {"administrador", "compras"}
    ):
        raise HTTPException(status_code=403, detail="No tienes acceso a nómina")

    gasto = db.query(Gasto).filter(Gasto.id == gasto_id).first()
    if not gasto:
        raise HTTPException(status_code=404, detail="Gasto no encontrado")
    if gasto.tipo_gasto == "nomina" and not (
        accesos_efectivos(current_user) & {"administrador", "compras"}
    ):
        raise HTTPException(status_code=404, detail="Gasto no encontrado")

    if current_user.rol != "administrador" and gasto.sucursal_id != current_user.sucursal_id:
        raise HTTPException(status_code=404, detail="Gasto no encontrado")

    detalles: list[GastoDetalle] = []
    nomina_detalles: list[NominaDetalle] = []
    proveedor_id = None
    concepto_id = None

    if data.tipo_gasto == "nomina":
        nomina_detalles, subtotal = _build_nomina_detalles(
            data.nomina_detalles, db, current_user.sucursal_id
        )
        total = subtotal
    else:
        if data.proveedor_id is not None:
            proveedor = db.query(Proveedor).filter(Proveedor.id == data.proveedor_id).first()
            if not proveedor:
                raise HTTPException(status_code=404, detail="Proveedor no encontrado")
            if proveedor.sucursal_id != current_user.sucursal_id:
                raise HTTPException(status_code=403, detail="Proveedor no pertenece a tu sucursal")
            proveedor_id = proveedor.id
        concepto_id = _resolve_concepto(db, data, current_user.sucursal_id, gasto.concepto_id)
        detalles, subtotal = _build_gasto_detalles(data.detalles, db)
        total = _normalize_decimal(data.total_manual) if data.total_manual is not None else subtotal

    gasto.proveedor_id = proveedor_id
    gasto.tipo_gasto = data.tipo_gasto
    gasto.metodo_pago = data.metodo_pago
    gasto.descripcion = data.descripcion
    gasto.folio = data.folio
    gasto.subtotal = subtotal
    gasto.total = total
    gasto.total_manual = (
        _normalize_decimal(data.total_manual) if data.total_manual is not None else None
    )
    if data.fecha_gasto:
        gasto.fecha_gasto = data.fecha_gasto
    gasto.notas = data.notas
    gasto.turno_id = data.turno_id if data.tipo_gasto != "nomina" else None
    gasto.concepto_id = concepto_id

    gasto.detalles.clear()
    for detalle in detalles:
        gasto.detalles.append(detalle)

    gasto.nomina_detalles.clear()
    for nd in nomina_detalles:
        gasto.nomina_detalles.append(nd)

    db.commit()
    db.refresh(gasto)
    return gasto


@router.delete("/{gasto_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_gasto(
    gasto_id: int,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "compras", "cajero")),
):
    gasto = (
        db.query(Gasto).filter(Gasto.id == gasto_id).with_for_update().populate_existing().first()
    )
    if not gasto:
        raise HTTPException(status_code=404, detail="Gasto no encontrado")
    if gasto.tipo_gasto == "nomina" and not (
        accesos_efectivos(current_user) & {"administrador", "compras"}
    ):
        raise HTTPException(status_code=404, detail="Gasto no encontrado")

    if current_user.rol != "administrador" and gasto.sucursal_id != current_user.sucursal_id:
        raise HTTPException(status_code=404, detail="Gasto no encontrado")

    db.query(OperacionGasto).filter(OperacionGasto.gasto_id == gasto.id).update({"gasto_id": None})
    for adjunto in gasto.adjuntos:
        programar_borrado(db, adjunto.storage_key)
    db.delete(gasto)
    db.commit()
    return None
