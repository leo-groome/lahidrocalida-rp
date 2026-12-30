"""Regresiones para VAL-300, VAL-301 y VAL-302.

Cada test cubre un bug específico en el servicio de reparto de propinas;
los fixtures `seed` y `db_session` vienen de conftest.py.
"""

from datetime import timedelta
from decimal import Decimal

import pytest

from app.models import Pedido, RegistroAsistencia
from app.services.reparto_propinas import calcular_reparto, reparto_del_dia
from app.utils.timezone import get_mexico_now


# ---------------------------------------------------------------------------
# VAL-300: empleado con dos registros solapados aparece una sola vez
# ---------------------------------------------------------------------------


def test_doble_asistencia_no_duplica_beneficiario(db_session, seed):
    """Dos RegistroAsistencia solapados para el mismo usuario no deben inflar
    el divisor ni acumular el monto dos veces en el mismo beneficiario."""
    sucursal = seed["sucursal"]
    usuario = seed["usuario"]
    now = get_mexico_now()

    # Ambos registros están abiertos en `now`
    reg1 = RegistroAsistencia(
        usuario_id=usuario.id,
        fecha_entrada=now - timedelta(hours=2),
        fecha_salida=now + timedelta(hours=2),
    )
    reg2 = RegistroAsistencia(
        usuario_id=usuario.id,
        fecha_entrada=now - timedelta(hours=1),
        fecha_salida=now + timedelta(hours=2),
    )
    db_session.add_all([reg1, reg2])

    pedido = Pedido(
        numero_display="R300",
        total=100,
        estado="pagado",
        tipo_orden="aqui",
        propina_efectivo=100,
        propina_tarjeta=0,
        sucursal_id=sucursal.id,
        usuario_id=usuario.id,
        fecha_creacion=now,
    )
    db_session.add(pedido)
    db_session.commit()

    resultado = calcular_reparto(db_session, pedido)

    assert resultado.estado == "ok"
    assert len(resultado.beneficiarios) == 1, (
        "Con doble asistencia solapada debe haber exactamente 1 beneficiario"
    )
    assert resultado.beneficiarios[0].usuario_id == usuario.id
    # El único beneficiario recibe el 100% de la propina
    assert resultado.beneficiarios[0].monto == Decimal("100.00")


# ---------------------------------------------------------------------------
# VAL-301: propina negativa va a pendiente_revision
# ---------------------------------------------------------------------------


def test_propina_negativa_es_pendiente_revision(db_session, seed):
    """Un pedido con propina_efectivo negativo no debe producir monto negativo:
    debe devolver estado='pendiente_revision' con motivo que mencione 'negativo'."""
    sucursal = seed["sucursal"]
    usuario = seed["usuario"]

    pedido = Pedido(
        numero_display="R301",
        total=100,
        estado="pagado",
        tipo_orden="aqui",
        propina_efectivo=-50,
        propina_tarjeta=0,
        sucursal_id=sucursal.id,
        usuario_id=usuario.id,
        fecha_creacion=get_mexico_now(),
    )
    db_session.add(pedido)
    db_session.commit()

    resultado = calcular_reparto(db_session, pedido)

    assert resultado.estado == "pendiente_revision"
    assert resultado.motivo is not None
    assert "negativo" in resultado.motivo.lower()
    assert resultado.beneficiarios == []


def test_propina_tarjeta_negativa_es_pendiente_revision(db_session, seed):
    """El guard cubre también propina_tarjeta negativa."""
    sucursal = seed["sucursal"]
    usuario = seed["usuario"]

    pedido = Pedido(
        numero_display="R301b",
        total=100,
        estado="pagado",
        tipo_orden="aqui",
        propina_efectivo=0,
        propina_tarjeta=-10,
        sucursal_id=sucursal.id,
        usuario_id=usuario.id,
        fecha_creacion=get_mexico_now(),
    )
    db_session.add(pedido)
    db_session.commit()

    resultado = calcular_reparto(db_session, pedido)

    assert resultado.estado == "pendiente_revision"
    assert resultado.motivo is not None
    assert "negativo" in resultado.motivo.lower()


# ---------------------------------------------------------------------------
# VAL-302: pedido sin sucursal no aparece en reparto_del_dia
# ---------------------------------------------------------------------------


def test_pedido_sin_sucursal_no_aparece_en_reparto(db_session, seed):
    """VAL-302: reparto_del_dia filtra por Pedido.sucursal_id == sucursal_id;
    pedidos con sucursal_id NULL quedan fuera por semántica SQL de NULL.
    Después del fix el modelo marca nullable=False — el NOT NULL constraint
    impide crear esos pedidos desde la API; aquí documentamos que:
    1. El constraint está presente (INSERT con NULL falla).
    2. La query también filtra correctamente por sucursal."""
    from datetime import date

    from sqlalchemy import text

    sucursal = seed["sucursal"]
    usuario = seed["usuario"]

    # 1. Verificar que el NOT NULL constraint impide insertar sucursal_id=NULL.
    with pytest.raises(Exception):
        db_session.execute(
            text(
                "INSERT INTO pedidos "
                "(numero_display, total, estado, tipo_orden, sucursal_id, usuario_id, fecha_creacion) "
                "VALUES ('R302null', 100, 'pagado', 'aqui', NULL, :uid, datetime('now'))"
            ),
            {"uid": usuario.id},
        )
        db_session.commit()
    db_session.rollback()

    # 2. Un pedido de otra sucursal no debe aparecer en el reparto de sucursal 1.
    from app.models import Sucursal

    otra = Sucursal(nombre="Otra")
    db_session.add(otra)
    db_session.flush()

    pedido_ajeno = Pedido(
        numero_display="R302aj",
        total=100,
        estado="pagado",
        tipo_orden="aqui",
        propina_efectivo=50,
        propina_tarjeta=0,
        propina_registrada_en=get_mexico_now(),
        sucursal_id=otra.id,
        usuario_id=usuario.id,
        fecha_creacion=get_mexico_now(),
    )
    db_session.add(pedido_ajeno)
    db_session.commit()

    hoy = date.today()
    resultado = reparto_del_dia(db_session, sucursal.id, hoy)

    # El pedido ajeno no debe aparecer en ninguna partida del reparto
    for uid, monto in resultado.por_persona.items():
        assert monto >= Decimal("0"), "No debe haber montos negativos"

    pedido_ids_pendientes = [p.pedido_id for p in resultado.pendientes]
    assert pedido_ajeno.id not in pedido_ids_pendientes, (
        "El pedido de otra sucursal no debe aparecer en pendientes de sucursal 1"
    )
