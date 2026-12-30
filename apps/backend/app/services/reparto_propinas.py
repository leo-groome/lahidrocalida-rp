"""Reparto de propinas por asistencia.

Calcula qué porción de cada propina le corresponde a cada persona que estaba activa
(entrada registrada y no salida) en el momento de creación del pedido.
"""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models import Pedido, RegistroAsistencia, Usuario
from app.utils.timezone import get_mexico_now, rango_jornada


@dataclass
class Beneficiario:
    usuario_id: int
    nombre: str
    monto: Decimal


@dataclass
class RepartoResultado:
    estado: str  # "ok" | "pendiente_revision"
    beneficiarios: list[Beneficiario]
    motivo: Optional[str] = None


ROLES_ELEGIBLES_PROPINA = {"mesero", "cocina"}


def personas_activas_en(db: Session, sucursal_id: int, instante: datetime) -> Optional[list[int]]:
    """IDs de meseros/cocina con registro de asistencia abierto en `instante`.

    Solo roles elegibles para el pool de propinas (mesero, cocina). Cajeros y
    administradores quedan excluidos aunque estén presentes — si solo hay
    cajeros activos el pedido va a pendiente_revision.

    Devuelve None si algún registro involucrado tiene `requiere_revision=True`.
    """
    registros = (
        db.query(RegistroAsistencia)
        .join(Usuario, Usuario.id == RegistroAsistencia.usuario_id)
        .filter(
            Usuario.sucursal_id == sucursal_id,
            Usuario.rol.in_(ROLES_ELEGIBLES_PROPINA),
            RegistroAsistencia.fecha_entrada <= instante,
            or_(
                RegistroAsistencia.fecha_salida.is_(None),
                RegistroAsistencia.fecha_salida >= instante,
            ),
        )
        .all()
    )

    for r in registros:
        if r.requiere_revision:
            return None

    return list(dict.fromkeys(r.usuario_id for r in registros))


@dataclass
class PersonaActiva:
    usuario_id: int
    nombre: str
    fecha_entrada: datetime


def personas_activas_ahora(db: Session, sucursal_id: int) -> Optional[list[int]]:
    """IDs de personas activas en este instante — para la vista base sin PIN."""
    return personas_activas_en(db, sucursal_id, get_mexico_now())


def personas_activas_detalle_en(
    db: Session, sucursal_id: int, instante: datetime
) -> list[PersonaActiva]:
    """Como `personas_activas_en`, pero con nombre y hora de entrada — solo para
    la vista detallada detrás de PIN (la vista base no expone horarios)."""
    registros = (
        db.query(RegistroAsistencia)
        .join(Usuario, Usuario.id == RegistroAsistencia.usuario_id)
        .filter(
            Usuario.sucursal_id == sucursal_id,
            Usuario.rol.in_(ROLES_ELEGIBLES_PROPINA),
            RegistroAsistencia.fecha_entrada <= instante,
            or_(
                RegistroAsistencia.fecha_salida.is_(None),
                RegistroAsistencia.fecha_salida >= instante,
            ),
        )
        .all()
    )

    vistos: dict[int, PersonaActiva] = {}
    for r in registros:
        if r.usuario_id not in vistos:
            vistos[r.usuario_id] = PersonaActiva(
                usuario_id=r.usuario_id,
                nombre=r.usuario.nombre,
                fecha_entrada=r.fecha_entrada,
            )
    return list(vistos.values())


def calcular_reparto(db: Session, pedido: Pedido) -> RepartoResultado:
    """Calcula el reparto de propina de un pedido entre las personas activas."""
    if pedido.fecha_creacion is None:
        return RepartoResultado(
            estado="pendiente_revision",
            beneficiarios=[],
            motivo="sin hora de entrada del pedido",
        )

    propina_total = Decimal(pedido.propina_efectivo or 0) + Decimal(pedido.propina_tarjeta or 0)
    if Decimal(pedido.propina_efectivo or 0) < 0 or Decimal(pedido.propina_tarjeta or 0) < 0:
        return RepartoResultado(
            estado="pendiente_revision",
            beneficiarios=[],
            motivo="propina con valor negativo — requiere revisión manual",
        )
    if propina_total == 0:
        return RepartoResultado(estado="ok", beneficiarios=[])

    usuario_ids = personas_activas_en(db, pedido.sucursal_id, pedido.fecha_creacion)
    if usuario_ids is None:
        return RepartoResultado(
            estado="pendiente_revision",
            beneficiarios=[],
            motivo="asistencia pendiente de revisión en ese horario",
        )
    if not usuario_ids:
        return RepartoResultado(
            estado="pendiente_revision",
            beneficiarios=[],
            motivo="no se encontró personal activo en ese horario",
        )

    usuarios = db.query(Usuario).filter(Usuario.id.in_(usuario_ids)).all()
    usuarios_por_id = {u.id: u for u in usuarios}

    n = len(usuario_ids)
    # Dividir en centavos enteros con divmod para nunca distribuir más de lo que hay.
    # ROUND_HALF_UP puede producir sobrante negativo (ej: $0.05 / 3 → $0.02*3 = $0.06).
    total_cents = int(propina_total * 100)
    base_cents, remainder = divmod(total_cents, n)

    # Ordenar por id para asignar centavo sobrante de forma determinista
    usuario_ids_sorted = sorted(usuario_ids)
    beneficiarios = []
    for idx, uid in enumerate(usuario_ids_sorted):
        cents = base_cents + (1 if idx < remainder else 0)
        u = usuarios_por_id[uid]
        beneficiarios.append(
            Beneficiario(usuario_id=uid, nombre=u.nombre, monto=Decimal(cents) / 100)
        )

    return RepartoResultado(estado="ok", beneficiarios=beneficiarios)


@dataclass
class PedidoPendiente:
    pedido_id: int
    numero_display: str
    mesa: Optional[str]
    total_propina: Decimal
    motivo: str


@dataclass
class RepartoDia:
    por_persona: dict[int, Decimal]  # usuario_id -> total asignado
    nombres: dict[int, str]  # usuario_id -> nombre
    pendientes: list[PedidoPendiente]


def reparto_del_dia(db: Session, sucursal_id: int, fecha: date) -> RepartoDia:
    """Calcula el reparto del día para todos los pedidos pagados con propina registrada."""
    inicio, fin = rango_jornada(fecha)

    pedidos = (
        db.query(Pedido)
        .filter(
            Pedido.sucursal_id == sucursal_id,
            Pedido.estado == "pagado",
            Pedido.fecha_creacion >= inicio,
            Pedido.fecha_creacion < fin,
        )
        .all()
    )
    return _reparto_pedidos(db, pedidos)


def reparto_del_turno(db: Session, sucursal_id: int, turno_id: int) -> RepartoDia:
    """Como `reparto_del_dia`, pero acotado al turno — un turno puede cruzar
    medianoche y no coincidir con la jornada natural."""
    pedidos = (
        db.query(Pedido)
        .filter(
            Pedido.sucursal_id == sucursal_id,
            Pedido.estado == "pagado",
            Pedido.turno_id == turno_id,
        )
        .all()
    )
    return _reparto_pedidos(db, pedidos)


def _reparto_pedidos(db: Session, pedidos: list[Pedido]) -> RepartoDia:
    por_persona: dict[int, Decimal] = {}
    nombres: dict[int, str] = {}
    pendientes: list[PedidoPendiente] = []

    for pedido in pedidos:
        propina_total_raw = Decimal(pedido.propina_efectivo or 0) + Decimal(
            pedido.propina_tarjeta or 0
        )
        # Propina con monto pero sin timestamp de registro: llegó antes de que
        # el handler estampara propina_registrada_en (datos previos al fix) o
        # por inserción directa en DB. Tratar como pendiente, no ignorar.
        if propina_total_raw > 0 and pedido.propina_registrada_en is None:
            pendientes.append(
                PedidoPendiente(
                    pedido_id=pedido.id,
                    numero_display=pedido.numero_display,
                    mesa=pedido.mesa,
                    total_propina=propina_total_raw,
                    motivo="propina sin fecha de registro",
                )
            )
            continue

        resultado = calcular_reparto(db, pedido)
        if resultado.estado == "ok":
            for b in resultado.beneficiarios:
                por_persona[b.usuario_id] = por_persona.get(b.usuario_id, Decimal(0)) + b.monto
                nombres[b.usuario_id] = b.nombre
        else:
            propina_total = Decimal(pedido.propina_efectivo or 0) + Decimal(
                pedido.propina_tarjeta or 0
            )
            pendientes.append(
                PedidoPendiente(
                    pedido_id=pedido.id,
                    numero_display=pedido.numero_display,
                    mesa=pedido.mesa,
                    total_propina=propina_total,
                    motivo=resultado.motivo or "desconocido",
                )
            )

    return RepartoDia(por_persona=por_persona, nombres=nombres, pendientes=pendientes)


def eficiencia_propinas(db: Session, sucursal_id: int, fecha: date) -> dict[str, Optional[float]]:
    """Calcula el % de eficiencia (propinas/ventas) sin exponer el total de ventas."""
    inicio, fin = rango_jornada(fecha)

    pedidos = (
        db.query(Pedido)
        .filter(
            Pedido.sucursal_id == sucursal_id,
            Pedido.estado == "pagado",
            Pedido.fecha_creacion >= inicio,
            Pedido.fecha_creacion < fin,
        )
        .all()
    )
    return _eficiencia_pedidos(pedidos)


def eficiencia_propinas_turno(
    db: Session, sucursal_id: int, turno_id: int
) -> dict[str, Optional[float]]:
    """Como `eficiencia_propinas`, acotado al turno en vez de la jornada natural."""
    pedidos = (
        db.query(Pedido)
        .filter(
            Pedido.sucursal_id == sucursal_id,
            Pedido.estado == "pagado",
            Pedido.turno_id == turno_id,
        )
        .all()
    )
    return _eficiencia_pedidos(pedidos)


def _eficiencia_pedidos(pedidos: list[Pedido]) -> dict[str, Optional[float]]:
    total_ventas = sum(Decimal(p.total or 0) for p in pedidos)
    total_propinas = sum(
        Decimal(p.propina_efectivo or 0) + Decimal(p.propina_tarjeta or 0)
        for p in pedidos
        if p.propina_registrada_en is not None
    )

    if total_ventas == 0:
        return {"eficiencia_pct": None, "total_propinas": float(total_propinas)}

    pct = float((total_propinas / total_ventas) * 100)
    return {"eficiencia_pct": round(pct, 1), "total_propinas": float(total_propinas)}


@dataclass
class RankingMesero:
    usuario_id: int
    nombre: str
    ventas_atendidas: Decimal
    propinas_atendidas: Decimal
    pct: Optional[float]


def ranking_meseros_turno(db: Session, sucursal_id: int, turno_id: int) -> list[RankingMesero]:
    """% individual de propina sobre las ventas que cada mesero atendió en el turno.

    Distinto del reparto por asistencia: aquí la propina se atribuye a quien
    tomó el pedido (`Pedido.usuario_id`), no a quien estaba activo cuando se
    creó. Es una métrica de desempeño, no de reparto.

    Filtra también por `sucursal_id` (no solo `turno_id`) por defensa en
    profundidad: hoy `turno_id` ya implica la sucursal porque un pedido solo
    se liga al turno abierto de su propia sucursal, pero esta función no
    debe depender de esa invariante implícita — igual que `reparto_del_turno`
    y `eficiencia_propinas_turno`.
    """
    filas = (
        db.query(
            Pedido.usuario_id,
            Usuario.nombre,
            func.sum(Pedido.total).label("ventas"),
            func.sum(Pedido.propina_efectivo + Pedido.propina_tarjeta).label("propinas"),
        )
        .join(Usuario, Usuario.id == Pedido.usuario_id)
        .filter(
            Pedido.sucursal_id == sucursal_id,
            Pedido.turno_id == turno_id,
            Pedido.estado == "pagado",
        )
        .group_by(Pedido.usuario_id, Usuario.nombre)
        .all()
    )

    ranking = []
    for usuario_id, nombre, ventas, propinas in filas:
        ventas = Decimal(ventas or 0)
        propinas = Decimal(propinas or 0)
        pct = float(propinas / ventas * 100) if ventas > 0 else None
        ranking.append(
            RankingMesero(
                usuario_id=usuario_id,
                nombre=nombre,
                ventas_atendidas=ventas,
                propinas_atendidas=propinas,
                pct=pct,
            )
        )

    ranking.sort(key=lambda r: (r.pct is None, -(r.pct or 0)))
    return ranking
