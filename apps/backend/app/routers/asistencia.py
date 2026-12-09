from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import require_roles
from app.domain.estados import MAX_HORAS_JORNADA
from app.models import NominaJornadaPagada, RegistroAsistencia, Usuario
from app.schemas import (
    AsistenciaAnomaliasResumen,
    AsistenciaResumenItem,
    AsistenciaResumenResponse,
    ConfirmarSalidaRequest,
    RegistroAsistenciaResponse,
)
from app.utils.timezone import MEXICO_TZ

router = APIRouter(prefix="/asistencia", tags=["asistencia"])


def _to_response(
    r: RegistroAsistencia, usuario_nombre: Optional[str] = None
) -> RegistroAsistenciaResponse:
    horas = None
    if r.fecha_salida:
        delta = r.fecha_salida - r.fecha_entrada
        horas = round(min(delta.total_seconds() / 3600, MAX_HORAS_JORNADA), 2)
    return RegistroAsistenciaResponse(
        id=r.id,
        usuario_id=r.usuario_id,
        fecha_entrada=r.fecha_entrada,
        fecha_salida=r.fecha_salida,
        notas=r.notas,
        usuario_nombre=usuario_nombre or (r.usuario.nombre if r.usuario else None),
        horas_trabajadas=horas,
        cierre_automatico=r.cierre_automatico,
        requiere_revision=r.requiere_revision,
        fecha_salida_estimada=r.fecha_salida_estimada,
    )


@router.get("/", response_model=List[RegistroAsistenciaResponse])
def list_registros(
    usuario_id: Optional[int] = None,
    fecha_inicio: Optional[str] = None,  # YYYY-MM-DD
    fecha_fin: Optional[str] = None,  # YYYY-MM-DD
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    """Listar registros de asistencia. Solo admin."""

    query = db.query(RegistroAsistencia)

    if usuario_id:
        query = query.filter(RegistroAsistencia.usuario_id == usuario_id)

    if fecha_inicio:
        try:
            dt_inicio = datetime.strptime(fecha_inicio, "%Y-%m-%d").replace(tzinfo=MEXICO_TZ)
            query = query.filter(RegistroAsistencia.fecha_entrada >= dt_inicio)
        except ValueError:
            raise HTTPException(
                status_code=400, detail="fecha_inicio inválida. Formato: YYYY-MM-DD"
            )

    if fecha_fin:
        try:
            dt_fin = datetime.strptime(fecha_fin, "%Y-%m-%d").replace(
                hour=23, minute=59, second=59, tzinfo=MEXICO_TZ
            )
            query = query.filter(RegistroAsistencia.fecha_entrada <= dt_fin)
        except ValueError:
            raise HTTPException(status_code=400, detail="fecha_fin inválida. Formato: YYYY-MM-DD")

    registros = query.order_by(RegistroAsistencia.fecha_entrada.desc()).all()

    return [_to_response(r) for r in registros]


@router.get("/usuario/{usuario_id}", response_model=List[RegistroAsistenciaResponse])
def historial_usuario(
    usuario_id: int,
    limit: int = 30,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    """Historial de asistencia de un empleado específico. Solo admin."""

    usuario = db.query(Usuario).filter(Usuario.id == usuario_id).first()
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    registros = (
        db.query(RegistroAsistencia)
        .filter(RegistroAsistencia.usuario_id == usuario_id)
        .order_by(RegistroAsistencia.fecha_entrada.desc())
        .limit(limit)
        .all()
    )

    return [_to_response(r, usuario_nombre=usuario.nombre) for r in registros]


@router.get("/resumen", response_model=AsistenciaResumenResponse)
def resumen_asistencia(
    fecha_inicio: str,  # YYYY-MM-DD
    fecha_fin: str,  # YYYY-MM-DD
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    """Resumen de horas trabajadas por empleado en un rango de fechas. Solo admin."""

    try:
        dt_inicio = datetime.strptime(fecha_inicio, "%Y-%m-%d").replace(tzinfo=MEXICO_TZ)
        dt_fin = datetime.strptime(fecha_fin, "%Y-%m-%d").replace(
            hour=23, minute=59, second=59, tzinfo=MEXICO_TZ
        )
    except ValueError:
        raise HTTPException(status_code=400, detail="Formato de fecha inválido. Usar YYYY-MM-DD")

    if dt_inicio > dt_fin:
        raise HTTPException(status_code=400, detail="fecha_inicio debe ser anterior a fecha_fin")

    # Usuarios no-admin activos
    usuarios = (
        db.query(Usuario)
        .filter(Usuario.activo == True, Usuario.rol.notin_(["administrador"]))
        .all()
    )

    empleados_resumen = []
    for usuario in usuarios:
        registros = (
            db.query(RegistroAsistencia)
            .filter(
                RegistroAsistencia.usuario_id == usuario.id,
                RegistroAsistencia.fecha_entrada >= dt_inicio,
                RegistroAsistencia.fecha_entrada <= dt_fin,
            )
            .all()
        )

        horas_totales = 0.0
        ultima_entrada = None
        ultima_salida = None

        for r in registros:
            # Un registro requiere_revision no cuenta para nómina hasta que
            # un admin confirme la hora real (S3.7) — sin fecha_salida real
            # no hay horas que sumar de todas formas.
            if r.fecha_salida and not r.requiere_revision:
                delta = r.fecha_salida - r.fecha_entrada
                horas_totales += min(delta.total_seconds() / 3600, MAX_HORAS_JORNADA)
            if ultima_entrada is None or r.fecha_entrada > ultima_entrada:
                ultima_entrada = r.fecha_entrada
            if r.fecha_salida and (ultima_salida is None or r.fecha_salida > ultima_salida):
                ultima_salida = r.fecha_salida

        empleados_resumen.append(
            AsistenciaResumenItem(
                usuario_id=usuario.id,
                usuario_nombre=usuario.nombre,
                rol=usuario.rol,
                total_registros=len(registros),
                horas_totales=round(horas_totales, 2),
                ultima_entrada=ultima_entrada,
                ultima_salida=ultima_salida,
            )
        )

    return AsistenciaResumenResponse(
        fecha_inicio=dt_inicio,
        fecha_fin=dt_fin,
        empleados=empleados_resumen,
    )


@router.get("/anomalias", response_model=List[RegistroAsistenciaResponse])
def listar_anomalias(
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    """Registros cerrados automáticamente por reconciliar_jornada que esperan
    que un admin confirme la hora real de salida. Detalle completo (nombres,
    horas) — admin-only; el aviso a cajero usa el resumen sin detalle de
    `GET /asistencia/anomalias/resumen`."""
    registros = (
        db.query(RegistroAsistencia)
        .filter(RegistroAsistencia.requiere_revision == True)
        .order_by(RegistroAsistencia.fecha_entrada.desc())
        .all()
    )
    return [_to_response(r) for r in registros]


@router.get("/anomalias/resumen", response_model=AsistenciaAnomaliasResumen)
def resumen_anomalias_sucursal(
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador", "cajero", "mesero", "cocina")),
):
    """Conteo de anomalías pendientes en la sucursal del usuario — sin
    nombres ni horas, solo lo necesario para el aviso al abrir turno en Caja.
    Accesible a cualquier rol de staff, no solo admin."""
    pendientes = (
        db.query(RegistroAsistencia)
        .join(Usuario, Usuario.id == RegistroAsistencia.usuario_id)
        .filter(
            Usuario.sucursal_id == current_user.sucursal_id,
            RegistroAsistencia.requiere_revision == True,
        )
        .count()
    )
    return AsistenciaAnomaliasResumen(sucursal_id=current_user.sucursal_id, pendientes=pendientes)


@router.patch("/{registro_id}/confirmar-salida", response_model=RegistroAsistenciaResponse)
def confirmar_salida(
    registro_id: int,
    data: ConfirmarSalidaRequest,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    """Un admin fija la hora real de salida de un registro cerrado
    automáticamente. Limpia `requiere_revision`; conserva `cierre_automatico`
    como histórico de que este registro fue auto-cerrado."""
    empleado_id = (
        db.query(RegistroAsistencia.usuario_id)
        .join(Usuario, Usuario.id == RegistroAsistencia.usuario_id)
        .filter(
            RegistroAsistencia.id == registro_id, Usuario.sucursal_id == current_user.sucursal_id
        )
        .scalar()
    )
    if empleado_id is None:
        raise HTTPException(status_code=404, detail="Registro no encontrado")
    db.query(Usuario).filter_by(
        id=empleado_id, sucursal_id=current_user.sucursal_id
    ).with_for_update().one()
    registro = (
        db.query(RegistroAsistencia)
        .filter_by(id=registro_id, usuario_id=empleado_id)
        .with_for_update()
        .one()
    )

    if (
        db.query(NominaJornadaPagada.id)
        .filter_by(sucursal_id=current_user.sucursal_id, registro_id=registro.id)
        .first()
    ):
        raise HTTPException(
            status_code=409, detail="La asistencia ya fue incluida en un pago de nómina"
        )

    registro.fecha_salida = data.fecha_salida
    registro.requiere_revision = False
    db.commit()
    db.refresh(registro)
    return _to_response(registro)
