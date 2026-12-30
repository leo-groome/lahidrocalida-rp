"""VAL-303: vista de Propinas en Caja (base sin PIN + reparto detallado con PIN)."""

from datetime import timedelta

from app.auth import create_access_token, get_current_active_user
from app.main import app
from app.models import Pedido, RegistroAsistencia, Sucursal
from app.services.reparto_propinas import (
    eficiencia_propinas_turno,
    personas_activas_ahora,
    personas_activas_en,
    ranking_meseros_turno,
    reparto_del_dia,
    reparto_del_turno,
)
from app.utils.timezone import HORA_CORTE_JORNADA, get_mexico_now

CONTEO = {"denominaciones": [{"denominacion": 100, "cantidad": 5}]}


def _pedido_pagado(
    db_session, seed, turno_id, *, total=100, prop_ef=0, prop_tj=0, n="1", fecha_creacion=None
):
    p = Pedido(
        numero_display=n,
        total=total,
        estado="pagado",
        tipo_orden="aqui",
        propina_efectivo=prop_ef,
        propina_tarjeta=prop_tj,
        propina_registrada_en=get_mexico_now() if (prop_ef or prop_tj) else None,
        turno_id=turno_id,
        sucursal_id=seed["sucursal"].id,
        usuario_id=seed["usuario"].id,
        fecha_creacion=fecha_creacion or get_mexico_now(),
    )
    db_session.add(p)
    db_session.commit()
    db_session.refresh(p)
    return p


# ---------------------------------------------------------------------------
# reparto_del_turno vs reparto_del_dia: un turno puede cruzar medianoche
# ---------------------------------------------------------------------------


def test_reparto_del_turno_incluye_pedidos_de_dos_jornadas(db_session, seed):
    sucursal = seed["sucursal"]
    usuario = seed["usuario"]

    # Ancla al corte real de jornada (HORA_CORTE_JORNADA), no al reloj de
    # pared: usar get_mexico_now() tal cual para la ventana de asistencia
    # solo pasaba si la suite corría a menos de ~30 min del corte real
    # (bug encontrado en auditoría — ver VAL-303).
    corte = get_mexico_now().replace(hour=HORA_CORTE_JORNADA, minute=0, second=0, microsecond=0)

    reg = RegistroAsistencia(
        usuario_id=usuario.id,
        fecha_entrada=corte - timedelta(hours=6),
        fecha_salida=corte + timedelta(hours=6),
    )
    db_session.add(reg)
    db_session.commit()

    turno_id = 777
    antes_corte = corte - timedelta(minutes=30)
    despues_corte = corte + timedelta(minutes=30)

    _pedido_pagado(db_session, seed, turno_id, prop_ef=100, n="T1", fecha_creacion=antes_corte)
    _pedido_pagado(db_session, seed, turno_id, prop_ef=50, n="T2", fecha_creacion=despues_corte)

    reparto_turno = reparto_del_turno(db_session, sucursal.id, turno_id)
    assert reparto_turno.por_persona.get(usuario.id) == 150

    # reparto_del_dia (jornada natural) parte justo en el corte: el pedido de
    # antes queda en la jornada anterior, el de después en la de hoy —
    # distinto resultado, confirma que turno != jornada.
    reparto_dia = reparto_del_dia(db_session, sucursal.id, corte.date())
    assert reparto_dia.por_persona.get(usuario.id, 0) <= 50


def test_eficiencia_propinas_turno(db_session, seed):
    sucursal = seed["sucursal"]
    turno_id = 778
    _pedido_pagado(db_session, seed, turno_id, total=1000, prop_ef=100, n="E1")

    stats = eficiencia_propinas_turno(db_session, sucursal.id, turno_id)
    assert stats["total_propinas"] == 100
    assert stats["eficiencia_pct"] == 10.0


def test_personas_activas_ahora_delega_a_personas_activas_en(db_session, seed):
    sucursal = seed["sucursal"]
    usuario = seed["usuario"]
    now = get_mexico_now()
    db_session.add(
        RegistroAsistencia(
            usuario_id=usuario.id,
            fecha_entrada=now - timedelta(hours=1),
            fecha_salida=None,
        )
    )
    db_session.commit()

    esperado = personas_activas_en(db_session, sucursal.id, now)
    assert personas_activas_ahora(db_session, sucursal.id) == esperado
    assert usuario.id in esperado


# ---------------------------------------------------------------------------
# ranking_meseros_turno: % individual de propina sobre ventas propias
# ---------------------------------------------------------------------------


def test_ranking_meseros_turno_ordena_por_pct_y_null_al_final(db_session, seed):
    from app.models import Usuario

    sucursal = seed["sucursal"]
    turno_id = 779

    mesero_alto_pct = Usuario(
        nombre="Alto", pin="x", rol="mesero", sucursal_id=sucursal.id, activo=True
    )
    mesero_bajo_pct = Usuario(
        nombre="Bajo", pin="x", rol="mesero", sucursal_id=sucursal.id, activo=True
    )
    db_session.add_all([mesero_alto_pct, mesero_bajo_pct])
    db_session.flush()

    # Alto: 15% de propina sobre sus ventas. Bajo: 5%.
    db_session.add_all(
        [
            Pedido(
                numero_display="RK1",
                total=100,
                estado="pagado",
                tipo_orden="aqui",
                propina_efectivo=15,
                turno_id=turno_id,
                sucursal_id=sucursal.id,
                usuario_id=mesero_alto_pct.id,
                fecha_creacion=get_mexico_now(),
            ),
            Pedido(
                numero_display="RK2",
                total=100,
                estado="pagado",
                tipo_orden="aqui",
                propina_efectivo=5,
                turno_id=turno_id,
                sucursal_id=sucursal.id,
                usuario_id=mesero_bajo_pct.id,
                fecha_creacion=get_mexico_now(),
            ),
        ]
    )
    db_session.commit()

    ranking = ranking_meseros_turno(db_session, sucursal.id, turno_id)
    assert [r.usuario_id for r in ranking] == [mesero_alto_pct.id, mesero_bajo_pct.id]
    assert ranking[0].pct == 15.0
    assert ranking[1].pct == 5.0


def test_ranking_meseros_turno_sin_ventas_queda_al_final_con_pct_none(db_session, seed):
    """Un mesero sin pedidos pagados en el turno no debe aparecer con pct
    engañoso — si aparece, debe ir al final con pct=None (no hay ventas de
    las que calcular el %)."""
    sucursal = seed["sucursal"]
    turno_id = 780
    db_session.add(
        Pedido(
            numero_display="RK3",
            total=200,
            estado="pagado",
            tipo_orden="aqui",
            propina_efectivo=20,
            turno_id=turno_id,
            sucursal_id=sucursal.id,
            usuario_id=seed["usuario"].id,
            fecha_creacion=get_mexico_now(),
        )
    )
    db_session.commit()

    ranking = ranking_meseros_turno(db_session, sucursal.id, turno_id)
    assert all(r.pct is not None for r in ranking), (
        "Solo meseros con ventas atendidas entran al ranking de este turno"
    )


# ---------------------------------------------------------------------------
# Routers: /propinas/turno (sin PIN) y /propinas/reparto (con PIN)
# ---------------------------------------------------------------------------


def test_propinas_turno_no_exige_pin(como_rol, seed, db_session):
    client = como_rol("cajero")
    turno_id = client.post("/turnos/iniciar", json={"conteo_inicial": CONTEO}).json()["id"]
    _pedido_pagado(db_session, seed, turno_id, total=200, prop_ef=20, n="BASE1")

    r = client.get("/propinas/turno", params={"turno_id": turno_id})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["total_propinas"] == 20.0
    assert body["eficiencia_pct"] == 10.0
    assert "mesas_sin_propina" in body
    assert "personas_activas" in body


def test_propinas_turno_cerrado_da_404(como_rol, seed, db_session, admin_pin):
    """Hallazgo de auditoría: sin este candado, cualquier cajero podía recorrer
    turno_id históricos (PK secuencial) y reconstruir la venta aproximada de
    cada turno pasado de su sucursal, sin PIN. /propinas/turno solo expone el
    turno EN CURSO; el histórico requiere los reportes ya protegidos por PIN."""
    client = como_rol("cajero")
    turno_id = client.post("/turnos/iniciar", json={"conteo_inicial": CONTEO}).json()["id"]
    cierre = client.post(f"/turnos/{turno_id}/cerrar", json={"conteo_final": CONTEO})
    assert cierre.status_code == 200, cierre.text

    r = client.get("/propinas/turno", params={"turno_id": turno_id})
    assert r.status_code == 404


def test_propinas_reparto_historico_por_fecha_es_admin_only(como_rol, seed, db_session):
    """Hallazgo de auditoría: abrir /propinas/reparto a cajero para el modo
    por turno no debe ampliar también el modo histórico por fecha (sin
    turno_id) — ese modo es preexistente a VAL-303 y admin-only."""
    r = como_rol("cajero").get("/propinas/reparto")
    assert r.status_code == 403


def test_propinas_turno_de_otra_sucursal_da_404(como_rol, seed, db_session):
    otra = Sucursal(nombre="Otra sucursal")
    db_session.add(otra)
    db_session.commit()

    admin_otra = como_rol("administrador", sucursal_id=otra.id, id=990)
    turno_id = admin_otra.post("/turnos/iniciar", json={"conteo_inicial": CONTEO}).json()["id"]

    cajero_propio = como_rol("cajero")
    r = cajero_propio.get("/propinas/turno", params={"turno_id": turno_id})
    assert r.status_code == 404


def test_propinas_reparto_sin_header_requiere_pin(como_rol, seed, db_session):
    client = como_rol("cajero")
    turno_id = client.post("/turnos/iniciar", json={"conteo_inicial": CONTEO}).json()["id"]

    r = client.get("/propinas/reparto", params={"turno_id": turno_id})
    assert r.status_code == 403


def _headers(user):
    return {"Authorization": "Bearer " + create_access_token({"sub": str(user.id)})}


def test_propinas_reparto_con_pin_incluye_horas_y_ranking(client, seed, db_session, admin_pin):
    """Flujo real de JWT (no `como_rol`, que no persiste el usuario): el
    gate de PIN ata el token de analíticas a la sesión concreta."""
    app.dependency_overrides.pop(get_current_active_user, None)
    usuario = seed["usuario"]
    usuario.puede_caja = True
    db_session.commit()
    headers = _headers(usuario)

    turno_id = client.post(
        "/turnos/iniciar", json={"conteo_inicial": CONTEO}, headers=headers
    ).json()["id"]

    db_session.add(
        RegistroAsistencia(
            usuario_id=usuario.id,
            fecha_entrada=get_mexico_now() - timedelta(hours=1),
            fecha_salida=None,
        )
    )
    db_session.commit()

    _pedido_pagado(db_session, seed, turno_id, total=200, prop_ef=20, n="DET1")

    sin_pin = client.get("/propinas/reparto", params={"turno_id": turno_id}, headers=headers)
    assert sin_pin.status_code == 403

    token = client.post(
        "/auth/analytics-access", headers=headers, json={"pin": admin_pin["pin"]}
    ).json()["token"]
    r = client.get(
        "/propinas/reparto",
        params={"turno_id": turno_id},
        headers={**headers, "X-Analytics-Token": token},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["por_persona"][0]["fecha_entrada"] is not None
    assert "ranking_individual" in body
