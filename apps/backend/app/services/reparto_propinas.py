"""Reparto de propinas por asistencia.

Calcula qué porción de cada propina le corresponde a cada persona que estaba activa
(entrada registrada y no salida) en el momento de creación del pedido.
"""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models import Pedido, RegistroAsistencia, Usuario
from app.utils.timezone import rango_jornada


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


def personas_activas_en(
    db: Session, sucursal_id: int, instante: datetime
) -> Optional[list[int]]:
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


def calcular_reparto(db: Session, pedido: Pedido) -> RepartoResultado:
    """Calcula el reparto de propina de un pedido entre las personas activas."""
    if pedido.fecha_creacion is None:
        return RepartoResultado(
            estado="pendiente_revision",
            beneficiarios=[],
            motivo="sin hora de entrada del pedido",
        )

    propina_total = Decimal(pedido.propina_efectivo or 0) + Decimal(
        pedido.propina_tarjeta or 0
    )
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
        beneficiarios.append(Beneficiario(usuario_id=uid, nombre=u.nombre, monto=Decimal(cents) / 100))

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
                por_persona[b.usuario_id] = por_persona.get(
                    b.usuario_id, Decimal(0)
                ) + b.monto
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


def eficiencia_propinas(
    db: Session, sucursal_id: int, fecha: date
) -> dict[str, Optional[float]]:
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
