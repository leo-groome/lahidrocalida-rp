from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.analytics_access import verificar_acceso
from app.db.session import get_db
from app.deps import require_roles
from app.models import Pedido, Usuario
from app.services.reparto_propinas import eficiencia_propinas, reparto_del_dia
from app.utils.timezone import MEXICO_TZ, get_mexico_now, jornada_de, rango_jornada

router = APIRouter(prefix="/propinas", tags=["propinas"])


@router.get("/reporte", dependencies=[Depends(verificar_acceso)])
def get_reporte_propinas(
    fecha: Optional[str] = None,  # Formato YYYY-MM-DD, por defecto hoy
    mesero_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("cajero", "administrador")),
):
    """
    Obtener reporte de propinas para una fecha específica.
    Para cajeros: solo pedidos de su sucursal.
    Para administradores: todos los pedidos.
    """

    # Determinar fecha a usar
    if fecha:
        try:
            target_date = datetime.strptime(fecha, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Formato de fecha inválido. Use YYYY-MM-DD")
    else:
        # Usar hoy en zona horaria local
        target_date = get_mexico_now().date()

    # Calcular rangos de fecha en zona horaria local
    start_dt = datetime.combine(target_date, datetime.min.time(), tzinfo=MEXICO_TZ)
    end_dt = datetime.combine(
        target_date + timedelta(days=1), datetime.min.time(), tzinfo=MEXICO_TZ
    )

    # Construir consulta base
    query = (
        db.query(
            Pedido.usuario_id,
            Usuario.nombre.label("mesero_nombre"),
            func.sum(Pedido.propina_efectivo).label("total_efectivo"),
            func.sum(Pedido.propina_tarjeta).label("total_tarjeta"),
            func.sum(Pedido.propina_efectivo + Pedido.propina_tarjeta).label("total_general"),
        )
        .join(Usuario, Pedido.usuario_id == Usuario.id)
        .filter(
            Pedido.fecha_creacion >= start_dt,
            Pedido.fecha_creacion < end_dt,
            Pedido.estado == "pagado",  # Solo pedidos pagados tienen propinas registradas
        )
    )

    # Filtro por sucursal para cajeros
    if current_user.rol != "administrador":
        query = query.filter(Pedido.sucursal_id == current_user.sucursal_id)

    # Filtro por mesero si se especifica
    if mesero_id is not None:
        query = query.filter(Pedido.usuario_id == mesero_id)

    # Agrupar por mesero
    query = query.group_by(Pedido.usuario_id, Usuario.nombre)

    # Ejecutar consulta
    resultados = query.all()

    # Calcular totales generales
    total_efectivo_general = sum(r.total_efectivo or 0 for r in resultados)
    total_tarjeta_general = sum(r.total_tarjeta or 0 for r in resultados)
    total_general = total_efectivo_general + total_tarjeta_general

    # Construir respuesta
    reporte = {
        "fecha": target_date.isoformat(),
        "total_efectivo": float(total_efectivo_general),
        "total_tarjeta": float(total_tarjeta_general),
        "total_general": float(total_general),
        "por_mesero": [],
    }

    for resultado in resultados:
        reporte["por_mesero"].append(
            {
                "mesero_id": resultado.usuario_id,
                "nombre": resultado.mesero_nombre,
                "propina_efectivo": float(resultado.total_efectivo or 0),
                "propina_tarjeta": float(resultado.total_tarjeta or 0),
                "total": float((resultado.total_efectivo or 0) + (resultado.total_tarjeta or 0)),
            }
        )

    return reporte


@router.get("/detalle", dependencies=[Depends(verificar_acceso)])
def get_detalle_propinas(
    fecha: Optional[str] = None,
    mesero_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("cajero", "administrador")),
):
    """
    Obtener detalle de propinas por pedido para una fecha específica.
    Útil para verificar pedidos individuales.
    """

    # Determinar fecha a usar (misma lógica que reporte)
    if fecha:
        try:
            target_date = datetime.strptime(fecha, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Formato de fecha inválido. Use YYYY-MM-DD")
    else:
        target_date = get_mexico_now().date()

    # Calcular rangos de fecha
    start_dt = datetime.combine(target_date, datetime.min.time(), tzinfo=MEXICO_TZ)
    end_dt = datetime.combine(
        target_date + timedelta(days=1), datetime.min.time(), tzinfo=MEXICO_TZ
    )

    # Proyección de columnas con join: evita traer el modelo completo y el
    # N+1 de pedido.usuario dentro del loop
    query = (
        db.query(
            Pedido.id,
            Pedido.numero_display,
            Pedido.mesa,
            Pedido.nombre_cliente,
            Pedido.usuario_id,
            Usuario.nombre.label("mesero_nombre"),
            Pedido.total,
            Pedido.propina_efectivo,
            Pedido.propina_tarjeta,
            Pedido.metodo_pago,
            Pedido.fecha_creacion,
        )
        .outerjoin(Usuario, Pedido.usuario_id == Usuario.id)
        .filter(
            Pedido.fecha_creacion >= start_dt,
            Pedido.fecha_creacion < end_dt,
            Pedido.estado == "pagado",
        )
    )

    # Filtro por sucursal para cajeros
    if current_user.rol != "administrador":
        query = query.filter(Pedido.sucursal_id == current_user.sucursal_id)

    # Filtro por mesero si se especifica
    if mesero_id is not None:
        query = query.filter(Pedido.usuario_id == mesero_id)

    # Ordenar por fecha
    query = query.order_by(Pedido.fecha_creacion.desc())

    rows = query.all()

    # Formatear respuesta
    detalle = []
    for row in rows:
        detalle.append(
            {
                "pedido_id": row.id,
                "numero_display": row.numero_display,
                "mesa": row.mesa,
                "nombre_cliente": row.nombre_cliente,
                "mesero_id": row.usuario_id,
                "mesero_nombre": row.mesero_nombre or "N/A",
                "total_pedido": float(row.total or 0),
                "propina_efectivo": float(row.propina_efectivo or 0),
                "propina_tarjeta": float(row.propina_tarjeta or 0),
                "propina_total": float((row.propina_efectivo or 0) + (row.propina_tarjeta or 0)),
                "metodo_pago": row.metodo_pago,
                "fecha_pago": row.fecha_creacion.isoformat(),
            }
        )

    return {"fecha": target_date.isoformat(), "total_pedidos": len(rows), "detalle": detalle}


@router.get("/dia", dependencies=[Depends(verificar_acceso)])
def get_propinas_dia(
    fecha: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("cajero", "administrador")),
):
    """
    Vista de propinas del día para Caja: eficiencia (%), mesas sin propina, ranking.
    NO expone total de ventas — solo el porcentaje calculado en backend.
    """
    if fecha:
        try:
            target_date = datetime.strptime(fecha, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Formato de fecha inválido. Use YYYY-MM-DD")
    else:
        target_date = jornada_de(get_mexico_now())

    sucursal_id = current_user.sucursal_id

    # Eficiencia (% propinas/ventas) — el total de ventas nunca sale al JSON
    stats = eficiencia_propinas(db, sucursal_id, target_date)

    # Mesas sin propina: pagadas, sin propina_registrada_en
    inicio, fin = rango_jornada(target_date)
    mesas_sin_propina = (
        db.query(Pedido)
        .filter(
            Pedido.sucursal_id == sucursal_id,
            Pedido.estado == "pagado",
            Pedido.propina_registrada_en.is_(None),
            Pedido.fecha_creacion >= inicio,
            Pedido.fecha_creacion < fin,
        )
        .order_by(Pedido.fecha_pago.desc())
        .all()
    )

    # Ranking de meseros (por monto absoluto de propinas)
    ranking_query = (
        db.query(
            Pedido.usuario_id,
            Usuario.nombre.label("nombre"),
            func.sum(Pedido.propina_efectivo + Pedido.propina_tarjeta).label("total"),
        )
        .join(Usuario, Pedido.usuario_id == Usuario.id)
        .filter(
            Pedido.sucursal_id == sucursal_id,
            Pedido.estado == "pagado",
            Pedido.propina_registrada_en.isnot(None),
            Pedido.fecha_creacion >= inicio,
            Pedido.fecha_creacion < fin,
        )
        .group_by(Pedido.usuario_id, Usuario.nombre)
        .order_by(func.sum(Pedido.propina_efectivo + Pedido.propina_tarjeta).desc())
        .all()
    )

    return {
        "fecha": target_date.isoformat(),
        "eficiencia_pct": stats["eficiencia_pct"],
        # total_propinas_registradas omitido: combinado con eficiencia_pct
        # permitiría calcular el volumen de ventas (spec VAL-288 lo prohíbe en Caja).
        "mesas_sin_propina": [
            {
                "pedido_id": p.id,
                "numero_display": p.numero_display,
                "mesa": p.mesa,
                # total omitido: dato financiero que no debe exponerse al personal de Caja
                "metodo_pago": p.metodo_pago,
                "fecha_pago": p.fecha_pago.isoformat() if p.fecha_pago else None,
            }
            for p in mesas_sin_propina
        ],
        # ranking por posición ordinal: nombre visible, monto omitido
        "ranking_meseros": [
            {
                "posicion": idx + 1,
                "usuario_id": r.usuario_id,
                "nombre": r.nombre,
            }
            for idx, r in enumerate(ranking_query)
        ],
    }


@router.get("/reparto", dependencies=[Depends(verificar_acceso)])
def get_propinas_reparto(
    fecha: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    """
    Desglose de reparto de propinas por asistencia — solo Admin.
    Muestra qué porción de cada propina le tocó a cada persona activa.
    """
    if fecha:
        try:
            target_date = datetime.strptime(fecha, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Formato de fecha inválido. Use YYYY-MM-DD")
    else:
        target_date = jornada_de(get_mexico_now())

    sucursal_id = current_user.sucursal_id
    reparto = reparto_del_dia(db, sucursal_id, target_date)

    return {
        "fecha": target_date.isoformat(),
        "por_persona": [
            {
                "usuario_id": uid,
                "nombre": reparto.nombres[uid],
                "total_asignado": float(reparto.por_persona[uid]),
            }
            for uid in sorted(reparto.por_persona.keys())
        ],
        "pendientes_revision": [
            {
                "pedido_id": p.pedido_id,
                "numero_display": p.numero_display,
                "mesa": p.mesa,
                "total_propina": float(p.total_propina),
                "motivo": p.motivo,
            }
            for p in reparto.pendientes
        ],
    }
