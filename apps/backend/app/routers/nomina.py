"""Configuración de sueldo y horario por empleado (base del cálculo de nómina)."""

import hashlib
import hmac
import json
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import verificar_pin_admin
from app.db.session import get_db
from app.deps import obtener_turno_activo, require_roles
from app.domain.estados import MAX_HORAS_JORNADA
from app.models import (
    AutorizacionPin,
    EmpleadoPago,
    Gasto,
    HorarioEmpleado,
    NominaDetalle,
    NominaJornadaPagada,
    NominaLinea,
    NominaPeriodo,
    OperacionNomina,
    RegistroAsistencia,
    Usuario,
    get_local_datetime,
)
from app.schemas import (
    DesgloseJornadaNomina,
    DiaNomina,
    EmpleadoNominaResponse,
    EmpleadoPagoResponse,
    EmpleadoPagoUpdate,
    HorarioDia,
    HorarioUpdate,
    LineaNominaResponse,
    LineaNominaUpdate,
    PagarNominaRequest,
    PeriodoNominaCreate,
    PeriodoNominaResponse,
)
from app.services.nomina import (
    Reglas,
    calcular_montos,
    desglose_jornada,
    dias_y_extras,
    faltas,
    horas_por_jornada,
    horas_proyectadas,
    proyeccion_abiertas,
    salida_para_nomina,
    total_linea,
)
from app.services.nomina_revision import calcular_balance_entradas, calcular_entrada
from app.utils.timezone import (
    MEXICO_TZ,
    jornada_actual,
    jornada_de,
    rango_jornadas,
    semana_hidrocalida,
    to_mexico_aware,
)

router = APIRouter(prefix="/nomina", tags=["nomina"])

# Los administradores no checan asistencia: no entran a nómina.
ROLES_NOMINA = ("cajero", "cocina", "mesero", "compras")


def _empleado(db: Session, usuario_id: int, sucursal_id: int) -> Usuario:
    usuario = (
        db.query(Usuario)
        .filter(
            Usuario.id == usuario_id,
            Usuario.sucursal_id == sucursal_id,
            Usuario.activo == True,  # noqa: E712
            Usuario.rol.in_(ROLES_NOMINA),
        )
        .first()
    )
    if usuario is None:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    return usuario


@router.get("/empleados", response_model=List[EmpleadoNominaResponse])
def list_empleados(
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    usuarios = (
        db.query(Usuario)
        .filter(
            Usuario.sucursal_id == current_user.sucursal_id,
            Usuario.activo == True,  # noqa: E712
            Usuario.rol.in_(ROLES_NOMINA),
        )
        .order_by(Usuario.nombre)
        .all()
    )
    ids = [u.id for u in usuarios]
    pagos = {
        p.usuario_id: p
        for p in db.query(EmpleadoPago).filter(
            EmpleadoPago.sucursal_id == current_user.sucursal_id, EmpleadoPago.usuario_id.in_(ids)
        )
    }
    horarios: dict[int, list[HorarioEmpleado]] = {}
    for h in (
        db.query(HorarioEmpleado)
        .filter(
            HorarioEmpleado.sucursal_id == current_user.sucursal_id,
            HorarioEmpleado.usuario_id.in_(ids),
        )
        .order_by(HorarioEmpleado.dia_semana)
    ):
        horarios.setdefault(h.usuario_id, []).append(h)
    return [
        EmpleadoNominaResponse(
            usuario_id=u.id,
            nombre=u.nombre,
            rol=u.rol,
            pago=EmpleadoPagoResponse.model_validate(pagos[u.id]) if u.id in pagos else None,
            horario=[HorarioDia.model_validate(h) for h in horarios.get(u.id, [])],
        )
        for u in usuarios
    ]


@router.put("/empleados/{usuario_id}/pago", response_model=EmpleadoPagoResponse)
def set_pago(
    usuario_id: int,
    data: EmpleadoPagoUpdate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    _empleado(db, usuario_id, current_user.sucursal_id)
    db.query(Usuario).filter_by(
        id=usuario_id, sucursal_id=current_user.sucursal_id
    ).with_for_update().one()
    pago = db.query(EmpleadoPago).filter(EmpleadoPago.usuario_id == usuario_id).first()
    valores = data.model_dump(exclude_unset=True)
    base_semanal = valores.get("base_semanal", pago.base_semanal if pago else None)
    base_diaria = valores.get("base_diaria", pago.base_diaria if pago else None)
    if base_semanal is not None and base_diaria is not None:
        raise HTTPException(status_code=422, detail="Selecciona una sola base de pago")
    if pago is None:
        pago = EmpleadoPago(usuario_id=usuario_id, sucursal_id=current_user.sucursal_id)
        db.add(pago)
    for campo, valor in valores.items():
        setattr(pago, campo, valor)
    db.commit()
    db.refresh(pago)
    return pago


@router.put("/empleados/{usuario_id}/horario", response_model=List[HorarioDia])
def set_horario(
    usuario_id: int,
    data: HorarioUpdate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    """Reemplaza el horario semanal completo (los días que no vengan quedan de descanso)."""
    _empleado(db, usuario_id, current_user.sucursal_id)
    db.query(Usuario).filter_by(
        id=usuario_id, sucursal_id=current_user.sucursal_id
    ).with_for_update().one()
    db.query(HorarioEmpleado).filter(HorarioEmpleado.usuario_id == usuario_id).delete()
    filas = [
        HorarioEmpleado(
            usuario_id=usuario_id, sucursal_id=current_user.sucursal_id, **d.model_dump()
        )
        for d in sorted(data.dias, key=lambda d: d.dia_semana)
    ]
    db.add_all(filas)
    db.commit()
    return [HorarioDia.model_validate(f) for f in filas]


# ===== Nómina semanal =====

DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def _reglas(pago: EmpleadoPago) -> Reglas:
    return Reglas(
        tarifa_hora=Decimal(pago.tarifa_hora),
        tarifa_hora_extra=Decimal(pago.tarifa_hora_extra),
        horas_jornada=Decimal(pago.horas_jornada),
    )


def _semana(fecha: date) -> tuple[date, date]:
    """Martes a lunes de la semana operativa que contiene `fecha`."""
    martes, _ = semana_hidrocalida(fecha)
    return martes, martes + timedelta(days=6)


def _empleados_activos(db: Session, sucursal_id: int) -> list[Usuario]:
    return (
        db.query(Usuario)
        .filter(
            Usuario.sucursal_id == sucursal_id,
            Usuario.activo == True,  # noqa: E712
            Usuario.rol.in_(ROLES_NOMINA),
        )
        .order_by(Usuario.nombre)
        .all()
    )


def _dias_horario(db: Session, ids: list[int]) -> dict[int, set[int]]:
    """Días de la semana (0=lunes) que trabaja cada empleado según su horario."""
    dias: dict[int, set[int]] = {}
    for uid, dia in db.query(HorarioEmpleado.usuario_id, HorarioEmpleado.dia_semana).filter(
        HorarioEmpleado.usuario_id.in_(ids)
    ):
        dias.setdefault(uid, set()).add(dia)
    return dias


def _ultimo_dia(periodo: NominaPeriodo, dias_semana: set[int]) -> date:
    """Último día del periodo que le toca trabajar; sin horario, el domingo."""
    if not dias_semana:
        return periodo.fecha_inicio + timedelta(days=5)
    fechas = (periodo.fecha_inicio + timedelta(days=i) for i in range(7))
    return max(f for f in fechas if f.weekday() in dias_semana)


def _sin_salida_por_usuario(
    db: Session, sucursal_id: int, inicio: date, fin: date
) -> dict[int, int]:
    desde, hasta = rango_jornadas(inicio, fin)
    return dict(
        db.query(RegistroAsistencia.usuario_id, func.count(RegistroAsistencia.id))
        .join(Usuario, Usuario.id == RegistroAsistencia.usuario_id)
        .filter(
            Usuario.sucursal_id == sucursal_id,
            RegistroAsistencia.fecha_salida.is_(None),
            RegistroAsistencia.fecha_entrada >= desde,
            RegistroAsistencia.fecha_entrada < hasta,
        )
        .group_by(RegistroAsistencia.usuario_id)
        .all()
    )


def _recalcular(db: Session, periodo: NominaPeriodo, forzar: bool = False) -> None:
    """Crea/actualiza las líneas desde asistencia.

    Conserva bonos, descuentos, método y notas. Las líneas ya pagadas no se tocan; las
    que el admin corrigió a mano conservan sus horas salvo que `forzar`.
    """
    sucursal_id = periodo.sucursal_id
    pagos = {
        p.usuario_id: p
        for p in db.query(EmpleadoPago).filter(EmpleadoPago.sucursal_id == sucursal_id)
    }
    empleados = [u for u in _empleados_activos(db, sucursal_id) if u.id in pagos]
    ids = [u.id for u in empleados]
    desde, hasta = rango_jornadas(periodo.fecha_inicio, periodo.fecha_fin)
    pagadas = {
        (p.usuario_id, p.fecha): p.registro_id
        for p in db.query(NominaJornadaPagada).filter(
            NominaJornadaPagada.periodo_id == periodo.id,
            NominaJornadaPagada.sucursal_id == sucursal_id,
        )
    }
    registros: dict[int, list[tuple]] = {}
    for uid, entrada, salida, cierre_nomina in db.query(
        RegistroAsistencia.usuario_id,
        RegistroAsistencia.fecha_entrada,
        RegistroAsistencia.fecha_salida,
        RegistroAsistencia.cierre_por_nomina_en,
    ).filter(
        RegistroAsistencia.usuario_id.in_(ids),
        RegistroAsistencia.fecha_salida.isnot(None),
        RegistroAsistencia.requiere_revision == False,  # noqa: E712
        RegistroAsistencia.fecha_entrada >= desde,
        RegistroAsistencia.fecha_entrada < hasta,
    ):
        if (uid, jornada_de(to_mexico_aware(entrada))) not in pagadas:
            registros.setdefault(uid, []).append(
                (entrada, salida_para_nomina(salida, cierre_nomina is not None))
            )
    dias_horario = _dias_horario(db, ids)
    horarios = {
        (h.usuario_id, h.dia_semana): h
        for h in db.query(HorarioEmpleado).filter(
            HorarioEmpleado.sucursal_id == sucursal_id, HorarioEmpleado.usuario_id.in_(ids)
        )
    }
    todos_registros: dict[int, list[RegistroAsistencia]] = {}
    for reg in db.query(RegistroAsistencia).filter(
        RegistroAsistencia.usuario_id.in_(ids),
        RegistroAsistencia.fecha_entrada >= desde,
        RegistroAsistencia.fecha_entrada < hasta,
    ):
        todos_registros.setdefault(reg.usuario_id, []).append(reg)
    existentes = {ln.usuario_id: ln for ln in periodo.lineas}
    for u in empleados:
        linea = existentes.get(u.id)
        if linea is not None and linea.gasto_id is not None:
            continue
        reglas = _reglas(pagos[u.id])
        dias, extra, horas = dias_y_extras(
            horas_por_jornada(registros.get(u.id, [])), reglas.horas_jornada
        )
        if linea is None:
            linea = NominaLinea(usuario_id=u.id, bonos=Decimal(0), descuentos=Decimal(0))
            periodo.lineas.append(linea)
        if forzar:
            linea.horas_ajustadas = False
        if (
            not linea.horas_ajustadas
            or pagos[u.id].base_semanal is not None
            or pagos[u.id].base_diaria is not None
        ):
            linea.horas_trabajadas, linea.horas_extra = horas, extra
        linea.dias_esperados = len(dias_horario.get(u.id, ()))
        linea.dias_trabajados = dias
        linea.faltas = faltas(dias, linea.dias_esperados)
        pago = pagos[u.id]
        if pago.base_diaria is None and any(uid == u.id for uid, _ in pagadas):
            linea.revision_nomina = "Hay jornadas pagadas con tarifa diaria; restaura esa modalidad para liquidar la semana"
            linea.total = Decimal(0)
            continue
        if pago.base_semanal is not None or pago.base_diaria is not None:
            entradas = []
            dias_validos = set()
            problemas = []
            vistos = set()
            for reg in todos_registros.get(u.id, []):
                real = to_mexico_aware(reg.fecha_entrada)
                dia = jornada_de(real)
                horario = horarios.get((u.id, dia.weekday()))
                if (u.id, dia) in pagadas:
                    if pagadas[(u.id, dia)] != reg.id:
                        problemas.append(
                            "Hay otra checada en una jornada ya pagada; requiere revisión"
                        )
                    continue
                if pago.base_diaria is not None and dia > jornada_actual():
                    problemas.append("La asistencia corresponde a una jornada futura")
                    continue
                if dia in vistos:
                    problemas.append("Varias checadas en una jornada")
                vistos.add(dia)
                if horario is None and pago.base_diaria is None:
                    problemas.append("Checada en día sin horario")
                    continue
                if reg.fecha_salida is None or reg.requiere_revision or reg.cierre_automatico:
                    problemas.append("Asistencia incompleta o sin salida confirmada")
                    continue
                salida = to_mexico_aware(reg.fecha_salida)
                if salida - real < timedelta(hours=1) or salida - real > timedelta(
                    hours=MAX_HORAS_JORNADA
                ):
                    problemas.append("Duración de asistencia inválida")
                    continue
                if horario is None:
                    dias_validos.add(dia)
                    continue
                fin = datetime.combine(dia, horario.hora_salida, tzinfo=MEXICO_TZ)
                if horario.hora_salida <= horario.hora_entrada:
                    fin += timedelta(days=1)
                if salida > fin + timedelta(hours=1):
                    problemas.append("Salida tardía requiere revisión")
                prevista = datetime.combine(dia, horario.hora_entrada, tzinfo=MEXICO_TZ)
                calculada = calcular_entrada(real, prevista)
                if calculada.redondeada is None:
                    problemas.append("Entrada en empate de redondeo pendiente")
                else:
                    entradas.append(calculada)
                    dias_validos.add(dia)
            esperados = {
                periodo.fecha_inicio + timedelta(days=i)
                for i in range(7)
                if (periodo.fecha_inicio + timedelta(days=i)).weekday()
                in dias_horario.get(u.id, set())
            }
            if pago.base_semanal is not None and (not esperados or not esperados.issubset(vistos)):
                problemas.append("Días programados sin checada")
            base = (
                Decimal(pago.base_semanal)
                if pago.base_semanal is not None
                else Decimal(pago.base_diaria) * len(dias_validos)
            )
            balance = calcular_balance_entradas(
                entradas, base, reglas.tarifa_hora, reglas.tarifa_hora_extra
            )
            linea.base_semanal_calculada = pago.base_semanal
            linea.base_diaria_calculada = pago.base_diaria
            if pago.base_diaria is not None:
                linea.dias_trabajados = len(dias_validos)
                linea.faltas = 0
            linea.retraso_residual = balance.retraso_residual
            linea.descuento_retraso = balance.descuento
            linea.revision_nomina = "; ".join(dict.fromkeys(problemas)) or None
            linea.horas_extra = balance.extras_netas
            linea.horas_ajustadas = False
            linea.base = base
            linea.extra_monto = balance.importe_extras
            linea.total = max(
                Decimal(0),
                linea.base
                + linea.extra_monto
                - balance.descuento
                + Decimal(linea.bonos)
                - Decimal(linea.descuentos),
            )
        else:
            linea.base_semanal_calculada = linea.base_diaria_calculada = linea.retraso_residual = (
                linea.descuento_retraso
            ) = None
            linea.revision_nomina = None
            _aplicar_montos(linea, reglas)
    db.flush()


def _aplicar_montos(linea: NominaLinea, reglas: Reglas) -> None:
    montos = calcular_montos(reglas, Decimal(linea.horas_trabajadas), Decimal(linea.horas_extra))
    linea.base, linea.extra_monto = montos.base, montos.extra_monto
    linea.total = total_linea(montos, Decimal(linea.bonos), Decimal(linea.descuentos))


def _bloqueo(ln: NominaLinea, ultimo: date, hoy: date, sin_salida: int) -> str | None:
    if ln.gasto_id is not None:
        return None
    if ln.revision_nomina:
        return ln.revision_nomina
    if ln.base_diaria_calculada is None and hoy < ultimo:
        return f"Se paga el {DIAS[ultimo.weekday()]} {ultimo:%d/%m}, su último día"
    if sin_salida:
        return f"Tiene {sin_salida} entrada(s) sin salida: pídele que checke salida o espera al cierre automático"
    return None


def _proyecciones(
    db: Session,
    periodo: NominaPeriodo,
    lineas: list[NominaLinea],
    cerrados: dict[int, list[tuple]],
    abiertas: dict[int, list],
) -> dict[int, tuple[Decimal, Decimal]]:
    """{usuario_id: (horas, total)} si trabaja hasta las 23:59 de hoy. Solo informativo:
    no se guarda ni desbloquea el pago."""
    if periodo.estado != "borrador" or not abiertas:
        return {}
    pagos = {
        p.usuario_id: p
        for p in db.query(EmpleadoPago).filter(
            EmpleadoPago.usuario_id.in_(abiertas), EmpleadoPago.sucursal_id == periodo.sucursal_id
        )
    }
    resultado: dict[int, tuple[Decimal, Decimal]] = {}
    for ln in lineas:
        pago = pagos.get(ln.usuario_id)
        if (
            ln.gasto_id is not None
            or pago is None
            or pago.base_semanal is not None
            or pago.base_diaria is not None
            or ln.usuario_id not in abiertas
        ):
            continue
        reglas = _reglas(pago)
        d_horas, d_extra = proyeccion_abiertas(
            cerrados.get(ln.usuario_id, []), abiertas[ln.usuario_id], reglas.horas_jornada
        )
        horas = Decimal(ln.horas_trabajadas) + d_horas
        montos = calcular_montos(reglas, horas, Decimal(ln.horas_extra) + d_extra)
        total = total_linea(montos, Decimal(ln.bonos), Decimal(ln.descuentos))
        resultado[ln.usuario_id] = (horas.quantize(Decimal("0.01")), total)
    return resultado


def _respuesta(db: Session, periodo: NominaPeriodo) -> PeriodoNominaResponse:
    sucursal_id = periodo.sucursal_id
    con_linea = {ln.usuario_id for ln in periodo.lineas}
    configurados = {
        uid
        for (uid,) in db.query(EmpleadoPago.usuario_id).filter(
            EmpleadoPago.sucursal_id == sucursal_id
        )
    }
    sin_configurar = (
        [
            u.nombre
            for u in _empleados_activos(db, sucursal_id)
            if u.id not in configurados and u.id not in con_linea
        ]
        if periodo.estado == "borrador"
        else []
    )
    lineas = sorted(periodo.lineas, key=lambda ln: ln.usuario.nombre.lower())
    ids = [ln.usuario_id for ln in lineas]
    desde, hasta = rango_jornadas(periodo.fecha_inicio, periodo.fecha_fin)
    automaticas = dict(
        db.query(RegistroAsistencia.usuario_id, func.count(RegistroAsistencia.id))
        .filter(
            RegistroAsistencia.usuario_id.in_(ids),
            RegistroAsistencia.cierre_automatico == True,  # noqa: E712
            RegistroAsistencia.fecha_entrada >= desde,
            RegistroAsistencia.fecha_entrada < hasta,
        )
        .group_by(RegistroAsistencia.usuario_id)
        .all()
    )
    sin_salida = _sin_salida_por_usuario(db, sucursal_id, periodo.fecha_inicio, periodo.fecha_fin)
    dias_por_usuario: dict[int, list[DiaNomina]] = {}
    ids_pagados = {
        p.registro_id
        for p in db.query(NominaJornadaPagada).filter(
            NominaJornadaPagada.periodo_id == periodo.id,
            NominaJornadaPagada.sucursal_id == sucursal_id,
        )
    }
    dias_horario = _dias_horario(db, ids)
    hoy = jornada_actual()
    cerrados: dict[int, list[tuple]] = {}
    abiertas_hoy: dict[int, list] = {}
    pagos_por_usuario = {
        p.usuario_id: p
        for p in db.query(EmpleadoPago).filter(
            EmpleadoPago.usuario_id.in_(ids), EmpleadoPago.sucursal_id == sucursal_id
        )
    }
    for reg in (
        db.query(RegistroAsistencia)
        .filter(
            RegistroAsistencia.usuario_id.in_(ids),
            RegistroAsistencia.fecha_entrada >= desde,
            RegistroAsistencia.fecha_entrada < hasta,
        )
        .order_by(RegistroAsistencia.fecha_entrada)
    ):
        entrada = to_mexico_aware(reg.fecha_entrada)
        horas = Decimal(0)
        if reg.fecha_salida is not None:
            salida_calculo = salida_para_nomina(
                to_mexico_aware(reg.fecha_salida), reg.cierre_por_nomina_en is not None
            )
            segundos = (salida_calculo - entrada).total_seconds()
            horas = min(max(Decimal(str(segundos / 3600)), Decimal(0)), Decimal(MAX_HORAS_JORNADA))
        proyectada = None
        if not reg.requiere_revision:
            if reg.fecha_salida is not None:
                cerrados.setdefault(reg.usuario_id, []).append(
                    (
                        reg.fecha_entrada,
                        salida_para_nomina(reg.fecha_salida, reg.cierre_por_nomina_en is not None),
                    )
                )
            elif jornada_de(entrada) == hoy and entrada < datetime.combine(
                hoy, time(23, 59), tzinfo=MEXICO_TZ
            ):
                proyectada = horas_proyectadas(entrada).quantize(Decimal("0.01"))
                abiertas_hoy.setdefault(reg.usuario_id, []).append(reg.fecha_entrada)
        dias_por_usuario.setdefault(reg.usuario_id, []).append(
            DiaNomina(
                registro_id=reg.id,
                fecha=jornada_de(entrada),
                entrada=reg.fecha_entrada,
                salida=reg.fecha_salida,
                horas=horas.quantize(Decimal("0.01")),
                automatica=bool(reg.cierre_automatico),
                abierta=reg.fecha_salida is None,
                horas_proyectadas=proyectada,
                cierre_por_nomina=reg.cierre_por_nomina_en is not None,
                pagada=reg.id in ids_pagados,
                fuera_horario=jornada_de(entrada).weekday()
                not in dias_horario.get(reg.usuario_id, set()),
            )
        )
    proyecciones = _proyecciones(db, periodo, lineas, cerrados, abiertas_hoy)
    desglose_por_usuario = {}
    for ln in lineas:
        pago = pagos_por_usuario.get(ln.usuario_id)
        limite = (
            ln.jornada_pagada
            if ln.jornada_pagada is not None
            else (pago.horas_jornada if pago else None)
        )
        if limite is None:
            continue
        dias = horas_por_jornada(cerrados.get(ln.usuario_id, []))
        proyectados = set()
        for entrada in abiertas_hoy.get(ln.usuario_id, []):
            dia = jornada_de(entrada)
            dias[dia] = dias.get(dia, Decimal(0)) + horas_proyectadas(entrada)
            proyectados.add(dia)
        desglose_por_usuario[ln.usuario_id] = []
        for dia, horas in sorted(dias.items()):
            normales, extra = desglose_jornada(horas, Decimal(limite))
            desglose_por_usuario[ln.usuario_id].append(
                DesgloseJornadaNomina(
                    fecha=dia,
                    horas=horas.quantize(Decimal("0.01")),
                    normales=normales.quantize(Decimal("0.01")),
                    extra=extra,
                    proyectado=dia in proyectados,
                )
            )
    respuesta = PeriodoNominaResponse(
        id=periodo.id,
        fecha_inicio=periodo.fecha_inicio,
        fecha_fin=periodo.fecha_fin,
        estado=periodo.estado,
        pagado_en=periodo.pagado_en,
        total=sum((Decimal(ln.total) for ln in lineas), Decimal(0)),
        pendientes_asistencia=sum(sin_salida.values()),
        sin_configurar=sin_configurar,
        lineas=[
            LineaNominaResponse(
                usuario_id=ln.usuario_id,
                nombre=ln.usuario.nombre,
                dias_esperados=ln.dias_esperados,
                dias_trabajados=ln.dias_trabajados,
                faltas=ln.faltas,
                horas_trabajadas=ln.horas_trabajadas,
                horas_extra=ln.horas_extra,
                base=ln.base,
                extra_monto=ln.extra_monto,
                bonos=ln.bonos,
                descuentos=ln.descuentos,
                total=ln.total,
                metodo_pago=ln.metodo_pago,
                sale_de_caja=ln.sale_de_caja,
                notas=ln.notas,
                pagada=ln.gasto_id is not None,
                dias=dias_por_usuario.get(ln.usuario_id, []),
                desglose_jornadas=desglose_por_usuario.get(ln.usuario_id, []),
                ultimo_dia=(ultimo := _ultimo_dia(periodo, dias_horario.get(ln.usuario_id, set()))),
                bloqueo=_bloqueo(
                    ln,
                    ultimo,
                    hoy,
                    sin_salida.get(ln.usuario_id, 0) - len(abiertas_hoy.get(ln.usuario_id, [])),
                ),
                salidas_automaticas=automaticas.get(ln.usuario_id, 0),
                horas_proyectadas=proyecciones.get(ln.usuario_id, (None, None))[0],
                total_proyectado=proyecciones.get(ln.usuario_id, (None, None))[1],
                base_semanal_calculada=ln.base_semanal_calculada,
                base_diaria_calculada=ln.base_diaria_calculada,
                retraso_residual=ln.retraso_residual,
                descuento_retraso=ln.descuento_retraso,
                tarifa_hora=ln.tarifa_hora_pagada
                if ln.tarifa_hora_pagada is not None
                else (
                    pagos_por_usuario[ln.usuario_id].tarifa_hora
                    if ln.usuario_id in pagos_por_usuario
                    else None
                ),
                tarifa_hora_extra=ln.tarifa_extra_pagada
                if ln.tarifa_extra_pagada is not None
                else (
                    pagos_por_usuario[ln.usuario_id].tarifa_hora_extra
                    if ln.usuario_id in pagos_por_usuario
                    else None
                ),
                horas_jornada=ln.jornada_pagada
                if ln.jornada_pagada is not None
                else (
                    pagos_por_usuario[ln.usuario_id].horas_jornada
                    if ln.usuario_id in pagos_por_usuario
                    else None
                ),
            )
            for ln in lineas
        ],
    )
    for vista in respuesta.lineas:
        if vista.base_diaria_calculada is None or vista.pagada:
            continue
        pago = pagos_por_usuario.get(vista.usuario_id)
        if pago is None:
            continue
        horarios = (
            db.query(HorarioEmpleado)
            .filter_by(sucursal_id=sucursal_id, usuario_id=vista.usuario_id)
            .order_by(HorarioEmpleado.dia_semana)
            .all()
        )
        estado = {
            "sucursal": sucursal_id,
            "periodo": periodo.id,
            "linea": vista.model_dump(mode="json", exclude={"huella_confirmacion"}),
            "pago": {
                "base_diaria": str(pago.base_diaria),
                "base_semanal": str(pago.base_semanal),
                "tarifa": str(pago.tarifa_hora),
                "extra": str(pago.tarifa_hora_extra),
                "jornada": str(pago.horas_jornada),
            },
            "horarios": [
                (h.dia_semana, h.hora_entrada.isoformat(), h.hora_salida.isoformat())
                for h in horarios
            ],
        }
        vista.huella_confirmacion = hashlib.sha256(
            json.dumps(estado, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        ).hexdigest()
    return respuesta


def _periodo(
    db: Session, periodo_id: int, sucursal_id: int, bloquear: bool = False
) -> NominaPeriodo:
    query = db.query(NominaPeriodo).filter(
        NominaPeriodo.id == periodo_id, NominaPeriodo.sucursal_id == sucursal_id
    )
    periodo = (query.with_for_update() if bloquear else query).first()
    if periodo is None:
        raise HTTPException(status_code=404, detail="Periodo no encontrado")
    return periodo


@router.post("/periodos", response_model=PeriodoNominaResponse)
def abrir_periodo(
    data: PeriodoNominaCreate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    """Devuelve la nómina de la semana, calculada con la asistencia al momento (borrador)."""
    inicio, fin = _semana(data.fecha_inicio)
    periodo = (
        db.query(NominaPeriodo)
        .filter(
            NominaPeriodo.sucursal_id == current_user.sucursal_id,
            NominaPeriodo.fecha_inicio == inicio,
        )
        .with_for_update()
        .first()
    )
    if periodo is None:
        periodo = NominaPeriodo(
            sucursal_id=current_user.sucursal_id,
            fecha_inicio=inicio,
            fecha_fin=fin,
            estado="borrador",
        )
        db.add(periodo)
    if periodo.estado == "borrador":
        _recalcular(db, periodo)
        db.commit()
        db.refresh(periodo)
    return _respuesta(db, periodo)


@router.post("/periodos/{periodo_id}/recalcular", response_model=PeriodoNominaResponse)
def recalcular_periodo(
    periodo_id: int,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    """Vuelve a leer la asistencia descartando las horas corregidas a mano (conserva bonos)."""
    periodo = _periodo(db, periodo_id, current_user.sucursal_id, bloquear=True)
    if periodo.estado != "borrador":
        raise HTTPException(status_code=409, detail="La nómina ya fue pagada")
    _recalcular(db, periodo, forzar=True)
    db.commit()
    db.refresh(periodo)
    return _respuesta(db, periodo)


@router.put("/periodos/{periodo_id}/lineas/{usuario_id}", response_model=PeriodoNominaResponse)
def editar_linea(
    periodo_id: int,
    usuario_id: int,
    data: LineaNominaUpdate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    periodo = _periodo(db, periodo_id, current_user.sucursal_id, bloquear=True)
    if periodo.estado != "borrador":
        raise HTTPException(status_code=409, detail="La nómina ya fue pagada")
    linea = next((ln for ln in periodo.lineas if ln.usuario_id == usuario_id), None)
    if linea is None:
        raise HTTPException(status_code=404, detail="Empleado no está en este periodo")
    if linea.gasto_id is not None:
        raise HTTPException(status_code=409, detail="A este empleado ya se le pagó")
    pago = db.query(EmpleadoPago).filter(EmpleadoPago.usuario_id == usuario_id).first()
    if pago is None:
        raise HTTPException(status_code=409, detail="El empleado ya no tiene tarifas de pago")
    campos = data.model_fields_set
    if (pago.base_semanal is not None or pago.base_diaria is not None) and (
        {"horas_trabajadas", "horas_extra"} & campos
    ):
        raise HTTPException(
            status_code=400, detail="Las horas se calculan desde las checadas en el esquema semanal"
        )
    if "horas_trabajadas" in campos and data.horas_trabajadas is not None:
        linea.horas_trabajadas = data.horas_trabajadas
        linea.horas_ajustadas = True
    if "horas_extra" in campos and data.horas_extra is not None:
        linea.horas_extra = data.horas_extra
        linea.horas_ajustadas = True
    if Decimal(linea.horas_extra) > Decimal(linea.horas_trabajadas):
        raise HTTPException(
            status_code=400, detail="Las horas extra no pueden superar las horas trabajadas"
        )
    if "bonos" in campos and data.bonos is not None:
        linea.bonos = data.bonos
    if "descuentos" in campos and data.descuentos is not None:
        linea.descuentos = data.descuentos
    if "metodo_pago" in campos and data.metodo_pago is not None:
        linea.metodo_pago = data.metodo_pago
    if "sale_de_caja" in campos and data.sale_de_caja is not None:
        linea.sale_de_caja = data.sale_de_caja
    if "notas" in campos:
        linea.notas = (data.notas or "").strip() or None
    # Solo el efectivo puede salir de caja.
    if linea.metodo_pago != "efectivo":
        linea.sale_de_caja = False
    if pago.base_semanal is not None or pago.base_diaria is not None:
        _recalcular(db, periodo)
    else:
        _aplicar_montos(linea, _reglas(pago))
    db.commit()
    db.refresh(periodo)
    return _respuesta(db, periodo)


@router.post("/periodos/{periodo_id}/pagar", response_model=PeriodoNominaResponse)
async def pagar_periodo(
    periodo_id: int,
    data: PagarNominaRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    """Registra como gasto de nómina el pago de los empleados elegidos (uno por método/origen).

    Cada empleado se paga a partir de su último día de trabajo de la semana. Idempotente:
    quien ya está pagado se omite.
    """
    periodo = _periodo(db, periodo_id, current_user.sucursal_id, bloquear=True)
    admin = await verificar_pin_admin(db, data.pin_autorizacion, request, current_user)
    payload_hash = hashlib.sha256(
        json.dumps(
            data.model_dump(mode="json", exclude={"pin_autorizacion"}),
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    if data.client_request_id:
        anterior = (
            db.query(OperacionNomina)
            .filter_by(
                sucursal_id=current_user.sucursal_id, client_request_id=str(data.client_request_id)
            )
            .first()
        )
        if anterior:
            if (
                anterior.periodo_id != periodo_id
                or anterior.usuario_id != current_user.id
                or not hmac.compare_digest(anterior.payload_hash, payload_hash)
            ):
                raise HTTPException(
                    status_code=409, detail="La clave de pago ya se usó con otros datos"
                )
            return PeriodoNominaResponse.model_validate_json(anterior.respuesta_json)
    if periodo.estado == "pagada":
        return _respuesta(db, periodo)
    db.query(Usuario).filter(
        Usuario.sucursal_id == periodo.sucursal_id,
        Usuario.id.in_([ln.usuario_id for ln in periodo.lineas]),
    ).order_by(Usuario.id).with_for_update().all()
    # Serialize against clock-out and concurrent payments before computing amounts.
    desde, hasta = rango_jornadas(periodo.fecha_inicio, periodo.fecha_fin)
    bloqueados_asistencia = (
        db.query(RegistroAsistencia)
        .join(Usuario, Usuario.id == RegistroAsistencia.usuario_id)
        .filter(
            Usuario.sucursal_id == periodo.sucursal_id,
            RegistroAsistencia.fecha_entrada >= desde,
            RegistroAsistencia.fecha_entrada < hasta,
        )
        .order_by(RegistroAsistencia.id)
        .with_for_update(of=RegistroAsistencia)
        .all()
    )
    asistencia_por_id = {reg.id: reg for reg in bloqueados_asistencia}
    abiertas = (
        db.query(RegistroAsistencia)
        .join(Usuario)
        .filter(
            Usuario.sucursal_id == periodo.sucursal_id,
            RegistroAsistencia.fecha_entrada >= desde,
            RegistroAsistencia.fecha_entrada < hasta,
            RegistroAsistencia.fecha_salida.is_(None),
        )
        .with_for_update()
        .all()
    )
    _recalcular(db, periodo)
    # Normaliza el snapshot con los tipos y precisión persistidos antes de comparar.
    db.expire_all()
    respuesta = _respuesta(db, periodo)
    bloqueos = {ln.usuario_id: ln.bloqueo for ln in respuesta.lineas}
    elegidas = [
        ln
        for ln in periodo.lineas
        if ln.gasto_id is None and (not data.usuario_ids or ln.usuario_id in data.usuario_ids)
    ]
    if data.usuario_ids and not elegidas:
        return respuesta  # ya estaban pagados
    if data.usuario_ids:
        bloqueado = next(
            (bloqueos[ln.usuario_id] for ln in elegidas if bloqueos[ln.usuario_id]), None
        )
        if bloqueado:
            raise HTTPException(status_code=409, detail=bloqueado)
    vista = {ln.usuario_id: ln for ln in respuesta.lineas}
    diarias = [ln for ln in elegidas if vista[ln.usuario_id].base_diaria_calculada is not None]
    ids_confirmados = []
    if diarias:
        if (
            len(diarias) != 1
            or len(elegidas) != 1
            or not data.client_request_id
            or not data.confirmacion
        ):
            raise HTTPException(
                status_code=422, detail="Confirma una nómina diaria con su clave de operación"
            )
        ln = diarias[0]
        actual = vista[ln.usuario_id]
        confirmacion = data.confirmacion
        ids_confirmados = sorted(d.registro_id for d in actual.dias if not d.pagada)
        if (
            confirmacion.usuario_id != ln.usuario_id
            or confirmacion.monto != Decimal(actual.total)
            or sorted(confirmacion.registro_ids) != ids_confirmados
            or len(set(confirmacion.registro_ids)) != len(confirmacion.registro_ids)
            or not actual.huella_confirmacion
            or not hmac.compare_digest(confirmacion.huella, actual.huella_confirmacion)
        ):
            raise HTTPException(
                status_code=409, detail="La nómina cambió. Revísala antes de confirmar el pago"
            )
    elif data.client_request_id or data.confirmacion:
        raise HTTPException(
            status_code=422, detail="La confirmación corresponde a una nómina con tarifa diaria"
        )
    a_pagar = [
        ln
        for ln in elegidas
        if Decimal(
            vista[ln.usuario_id].total_proyectado
            if vista[ln.usuario_id].total_proyectado is not None
            else ln.total
        )
        > 0
        and bloqueos[ln.usuario_id] is None
        and (ln.base_diaria_calculada is None or ln.dias_trabajados > 0)
    ]
    if not a_pagar:
        if data.usuario_ids and all(
            Decimal(ln.total) <= 0
            and bloqueos[ln.usuario_id] is None
            and vista[ln.usuario_id].base_diaria_calculada is not None
            for ln in elegidas
        ):
            return respuesta
        hay_bloqueados = any(Decimal(ln.total) > 0 and bloqueos[ln.usuario_id] for ln in elegidas)
        raise HTTPException(
            status_code=409 if hay_bloqueados else 400,
            detail="Nadie se puede pagar todavía" if hay_bloqueados else "No hay montos que pagar",
        )
    turno = None
    if any(ln.sale_de_caja for ln in a_pagar):
        turno = obtener_turno_activo(db, periodo.sucursal_id)
        if turno is None:
            raise HTTPException(
                status_code=409, detail="Inicia un turno para pagar nómina desde la caja"
            )
    seleccion = {ln.usuario_id: ln for ln in a_pagar}
    for registro in abiertas:
        linea = seleccion.get(registro.usuario_id)
        if linea is None:
            continue
        entrada = to_mexico_aware(registro.fecha_entrada)
        fin = datetime.combine(jornada_actual(), time(23, 59), tzinfo=MEXICO_TZ)
        if registro.requiere_revision or jornada_de(entrada) != jornada_actual() or entrada >= fin:
            raise HTTPException(
                status_code=409, detail="La asistencia abierta requiere revisión antes de pagar"
            )
        if linea.horas_ajustadas:
            pago = db.query(EmpleadoPago).filter(EmpleadoPago.usuario_id == linea.usuario_id).one()
            cerrados = (
                db.query(
                    RegistroAsistencia.fecha_entrada,
                    RegistroAsistencia.fecha_salida,
                    RegistroAsistencia.cierre_por_nomina_en,
                )
                .filter(
                    RegistroAsistencia.usuario_id == linea.usuario_id,
                    RegistroAsistencia.fecha_entrada >= desde,
                    RegistroAsistencia.fecha_entrada < hasta,
                    RegistroAsistencia.fecha_salida.isnot(None),
                    RegistroAsistencia.requiere_revision.is_(False),
                )
                .all()
            )
            registros_cerrados = [
                (inicio, salida_para_nomina(salida, cierre is not None))
                for inicio, salida, cierre in cerrados
            ]
            dh, de = proyeccion_abiertas(registros_cerrados, [entrada], Decimal(pago.horas_jornada))
            linea.horas_trabajadas = Decimal(linea.horas_trabajadas) + dh
            linea.horas_extra = Decimal(linea.horas_extra) + de
        registro.fecha_salida = fin
        registro.cierre_por_nomina_en = get_local_datetime()
    db.flush()
    # El pago diario usa exactamente el importe confirmado; solo las modalidades
    # anteriores necesitan recalcular tras el cierre proyectado de asistencia.
    if not diarias:
        _recalcular(db, periodo)
    grupos: dict[tuple[str, bool], list[NominaLinea]] = {}
    for ln in a_pagar:
        pago = (
            db.query(EmpleadoPago)
            .filter(
                EmpleadoPago.usuario_id == ln.usuario_id,
                EmpleadoPago.sucursal_id == periodo.sucursal_id,
            )
            .one()
        )
        ln.tarifa_hora_pagada = pago.tarifa_hora
        ln.tarifa_extra_pagada = pago.tarifa_hora_extra
        ln.jornada_pagada = pago.horas_jornada
        grupos.setdefault((ln.metodo_pago, ln.sale_de_caja), []).append(ln)
    descripcion = f"Nómina {periodo.fecha_inicio:%d/%m} al {periodo.fecha_fin:%d/%m}"
    for (metodo, de_caja), lineas in grupos.items():
        total = sum((Decimal(ln.total) for ln in lineas), Decimal(0))
        gasto = Gasto(
            tipo_gasto="nomina",
            metodo_pago=metodo,
            descripcion=descripcion,
            subtotal=total,
            total=total,
            fecha_gasto=get_local_datetime(),
            sucursal_id=periodo.sucursal_id,
            turno_id=turno.id if (de_caja and turno) else None,
            nomina_detalles=[
                NominaDetalle(usuario_id=ln.usuario_id, monto=ln.total, notas=ln.notas)
                for ln in lineas
            ],
        )
        db.add(gasto)
        db.flush()
        for ln in lineas:
            if ln.base_diaria_calculada is None:
                ln.gasto_id = gasto.id
                continue
            for registro_id in ids_confirmados:
                reg = asistencia_por_id[registro_id]
                fecha = jornada_de(to_mexico_aware(reg.fecha_entrada))
                db.add(
                    NominaJornadaPagada(
                        sucursal_id=periodo.sucursal_id,
                        periodo_id=periodo.id,
                        usuario_id=ln.usuario_id,
                        registro_id=reg.id,
                        fecha=fecha,
                        gasto_id=gasto.id,
                    )
                )
            ln.bonos = ln.descuentos = Decimal(0)
            ln.notas = None
    db.flush()
    _recalcular(db, periodo)
    # Las tarifas diarias permiten nuevos pagos mientras el periodo permanezca editable.
    if (
        jornada_actual() > periodo.fecha_fin
        and all(ln.base_diaria_calculada is None for ln in periodo.lineas)
        and all(ln.gasto_id is not None or Decimal(ln.total) <= 0 for ln in periodo.lineas)
    ):
        periodo.estado = "pagada"
        periodo.pagado_en = get_local_datetime()
        periodo.pagado_por_id = admin.id
    db.add(
        AutorizacionPin(
            accion="pagar_nomina", ejecutado_por_id=current_user.id, autorizado_por_id=admin.id
        )
    )
    db.flush()
    resultado = _respuesta(db, periodo)
    if diarias:
        db.add(
            OperacionNomina(
                sucursal_id=current_user.sucursal_id,
                periodo_id=periodo.id,
                usuario_id=current_user.id,
                client_request_id=str(data.client_request_id),
                payload_hash=payload_hash,
                respuesta_json=resultado.model_dump_json(),
            )
        )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="La operación de nómina ya fue registrada")
    return resultado
