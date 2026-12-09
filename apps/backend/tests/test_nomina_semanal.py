"""Nómina semanal: reglas de cálculo, edición, bloqueos y pago."""

from datetime import date, datetime, time
from decimal import Decimal
from uuid import uuid4

from app.models import (
    EmpleadoPago,
    Gasto,
    HorarioEmpleado,
    NominaDetalle,
    RegistroAsistencia,
    Sucursal,
    Turno,
    Usuario,
)
from app.services.nomina import (
    Reglas,
    calcular_montos,
    desglose_jornada,
    dias_y_extras,
    horas_por_jornada,
    horas_proyectadas,
    proyeccion_abiertas,
    salida_para_nomina,
    total_linea,
)
from app.utils.timezone import MEXICO_TZ

# Semana cerrada: martes 13 al lunes 19 de octubre de 2026.
DIA_SEMANA = "2026-10-15"
REGLAS = Reglas(Decimal(40), Decimal(80), Decimal(8))


def _dt(dia, h, m=0):
    return datetime(2026, 10, dia, h, m, tzinfo=MEXICO_TZ)


# ---- reglas puras ----------------------------------------------------------------------------


def test_horas_normales_y_extras_a_su_tarifa():
    # 50 h con 2 extras: 48 × 40 + 2 × 80
    m = calcular_montos(REGLAS, Decimal(50), Decimal(2))
    assert (m.base, m.extra_monto) == (Decimal("1920.00"), Decimal("160.00"))


def test_desglose_diario_conserva_bloques_de_quince_minutos():
    assert desglose_jornada(Decimal(8) + Decimal(20) / 60, Decimal(8)) == (
        Decimal(8) + Decimal(5) / 60,
        Decimal("0.25"),
    )
    assert desglose_jornada(Decimal("0.5"), Decimal(8)) == (Decimal(0), Decimal(0))


def test_horas_extra_en_bloques_de_cuarto_y_jornada_minima():
    horas = horas_por_jornada(
        [(_dt(13, 8), _dt(13, 16, 7)), (_dt(14, 8), _dt(14, 17, 40)), (_dt(15, 8), _dt(15, 8, 30))]
    )
    dias, extra, total = dias_y_extras(horas, Decimal(8))
    assert dias == 2  # la checada de media hora no es un día
    assert extra == Decimal("1.50")  # 8h07 → 0 ; 9h40 → 1h40 → 1.5
    assert total > 17


def test_total_no_baja_de_cero():
    m = calcular_montos(REGLAS, Decimal(8), Decimal(0))
    assert total_linea(m, Decimal(0), Decimal(9999)) == Decimal(0)


def test_proyecta_entrada_abierta_hasta_las_2359():
    h = horas_proyectadas(_dt(15, 15))
    assert h == Decimal("9")


def test_solo_cierre_por_nomina_incluye_ultimo_minuto():
    entrada, salida = _dt(15, 13), _dt(15, 23, 59)
    assert dias_y_extras(
        horas_por_jornada([(entrada, salida_para_nomina(salida, True))]), Decimal(8)
    )[1] == Decimal(3)
    assert dias_y_extras(
        horas_por_jornada([(entrada, salida_para_nomina(salida, False))]), Decimal(8)
    )[1] == Decimal("2.75")


def test_proyeccion_suma_horas_y_extras_sobre_lo_confirmado():
    cerrados = [(_dt(13, 8), _dt(13, 16))]  # 8 h confirmadas, sin extras
    dh, de = proyeccion_abiertas(cerrados, [_dt(15, 15)], Decimal(8))
    assert dh == Decimal("9")
    assert de == Decimal("1")


def test_proyeccion_tope_de_jornada_y_sin_abiertas():
    assert proyeccion_abiertas([], [], Decimal(8)) == (Decimal(0), Decimal(0))
    assert horas_proyectadas(_dt(15, 5)) <= Decimal(16)


def test_pagar_cierra_abierta_y_respeta_salida_real(
    como_rol, seed, db_session, admin_pin, monkeypatch
):
    monkeypatch.setattr("app.routers.nomina.jornada_actual", lambda: date(2026, 10, 18))
    ana = _empleado(db_session, seed, "Ana")
    _asistencia(db_session, ana, dias=(13,))
    abierta = RegistroAsistencia(usuario_id=ana.id, fecha_entrada=_dt(18, 15))
    db_session.add(abierta)
    db_session.commit()
    admin = como_rol("administrador")
    p = _abrir(admin)
    linea = p["lineas"][0]
    assert linea["bloqueo"] is None
    previsto = Decimal(linea["total_proyectado"])
    r = admin.post(
        f"/nomina/periodos/{p['id']}/pagar",
        json={"pin_autorizacion": admin_pin["pin"], "usuario_ids": [ana.id]},
    )
    assert r.status_code == 200, r.text
    assert Decimal(r.json()["lineas"][0]["total"]) == previsto
    db_session.refresh(abierta)
    assert abierta.fecha_salida.replace(tzinfo=None) == _dt(18, 23, 59).replace(tzinfo=None)
    assert abierta.cierre_por_nomina_en is not None
    assert (
        db_session.query(RegistroAsistencia)
        .filter_by(usuario_id=ana.id)
        .order_by(RegistroAsistencia.fecha_entrada)
        .first()
        .fecha_salida.hour
        == 16
    )
    assert (
        admin.post(
            f"/nomina/periodos/{p['id']}/pagar",
            json={"pin_autorizacion": admin_pin["pin"], "usuario_ids": [ana.id]},
        ).status_code
        == 200
    )
    assert db_session.query(Gasto).filter_by(tipo_gasto="nomina").count() == 1


def test_pago_fallido_no_cierra_asistencia(como_rol, seed, db_session, admin_pin, monkeypatch):
    monkeypatch.setattr("app.routers.nomina.jornada_actual", lambda: date(2026, 10, 18))
    ana = _empleado(db_session, seed, "Ana")
    abierta = RegistroAsistencia(usuario_id=ana.id, fecha_entrada=_dt(18, 15))
    db_session.add(abierta)
    db_session.commit()
    admin = como_rol("administrador")
    p = _abrir(admin)
    r = admin.post(
        f"/nomina/periodos/{p['id']}/pagar",
        json={"pin_autorizacion": "0000", "usuario_ids": [ana.id]},
    )
    assert r.status_code == 403
    db_session.refresh(abierta)
    assert abierta.fecha_salida is None and abierta.cierre_por_nomina_en is None


def test_checado_posterior_a_cierre_por_nomina_no_abre_otra_entrada(
    como_rol, seed, db_session, monkeypatch
):
    ana = _empleado(db_session, seed, "Ana")
    db_session.add(
        RegistroAsistencia(
            usuario_id=ana.id,
            fecha_entrada=_dt(18, 15),
            fecha_salida=_dt(18, 23, 59),
            cierre_por_nomina_en=_dt(18, 23, 10),
        )
    )
    db_session.commit()
    monkeypatch.setattr("app.routers.auth.get_mexico_now", lambda: _dt(18, 23, 30))
    monkeypatch.setattr("app.routers.auth.reconciliar_jornada", lambda *args: None)
    monkeypatch.setattr("app.routers.auth.verify_password", lambda *args: True)
    r = como_rol("administrador").post(
        "/auth/asistencia", json={"usuario_id": ana.id, "pin": "1234"}
    )
    assert r.status_code == 409
    assert db_session.query(RegistroAsistencia).filter_by(usuario_id=ana.id).count() == 1


# ---- endpoints -------------------------------------------------------------------------------


def _empleado(db, seed, nombre, extra=80, horario=(1, 2, 3, 4, 5, 6), sucursal_id=None):
    u = Usuario(
        nombre=nombre,
        pin="x",
        rol="mesero",
        activo=True,
        sucursal_id=sucursal_id or seed["sucursal"].id,
    )
    db.add(u)
    db.flush()
    db.add(
        EmpleadoPago(
            usuario_id=u.id,
            sucursal_id=u.sucursal_id,
            tarifa_hora=40,
            tarifa_hora_extra=extra,
            horas_jornada=8,
        )
    )
    db.add_all(
        HorarioEmpleado(
            usuario_id=u.id,
            sucursal_id=u.sucursal_id,
            dia_semana=d,
            hora_entrada=time(8),
            hora_salida=time(16),
        )
        for d in horario
    )
    db.flush()
    return u


def _asistencia(db, usuario, dias=(13, 14, 15, 16, 17, 18), salida_h=16):
    for d in dias:
        db.add(
            RegistroAsistencia(
                usuario_id=usuario.id, fecha_entrada=_dt(d, 8), fecha_salida=_dt(d, salida_h)
            )
        )
    db.flush()


def _abrir(admin):
    r = admin.post("/nomina/periodos", json={"fecha_inicio": DIA_SEMANA})
    assert r.status_code == 200, r.text
    return r.json()


def test_calcula_semana_desde_asistencia(como_rol, seed, db_session):
    ana = _empleado(db_session, seed, "Ana")
    _asistencia(db_session, ana, dias=(13, 14, 15, 16, 17))
    db_session.add(  # el sábado salió 2 h tarde → 2 h extra dobles
        RegistroAsistencia(usuario_id=ana.id, fecha_entrada=_dt(18, 8), fecha_salida=_dt(18, 18))
    )
    db_session.commit()
    p = _abrir(como_rol("administrador"))
    assert (p["fecha_inicio"], p["fecha_fin"], p["estado"]) == (
        "2026-10-13",
        "2026-10-19",
        "borrador",
    )
    linea = p["lineas"][0]
    assert linea["dias_trabajados"] == 6
    assert Decimal(linea["horas_extra"]) == Decimal("2.00")
    assert Decimal(linea["total"]) == Decimal("2080.00")  # 48 h × 40 + 2 h × 80


def test_anomalia_no_cuenta_y_lista_sin_configurar(como_rol, seed, db_session):
    ana = _empleado(db_session, seed, "Ana")
    _asistencia(db_session, ana, dias=(13, 14, 15, 16, 17, 18))
    db_session.add(
        Usuario(
            nombre="Sin Config", pin="x", rol="cajero", activo=True, sucursal_id=seed["sucursal"].id
        )
    )
    db_session.add(
        RegistroAsistencia(
            usuario_id=ana.id, fecha_entrada=_dt(19, 8), requiere_revision=True, fecha_salida=None
        )
    )
    db_session.commit()
    p = _abrir(como_rol("administrador"))
    assert "Sin Config" in p["sin_configurar"]
    assert p["pendientes_asistencia"] == 1
    assert p["lineas"][0]["dias_trabajados"] == 6


def test_editar_linea_recalcula_y_tarjeta_quita_caja(como_rol, seed, db_session):
    ana = _empleado(db_session, seed, "Ana")
    _asistencia(db_session, ana)
    db_session.commit()
    admin = como_rol("administrador")
    p = _abrir(admin)
    url = f"/nomina/periodos/{p['id']}/lineas/{ana.id}"
    r = admin.put(url, json={"bonos": 100, "descuentos": 50, "sale_de_caja": True})
    assert r.status_code == 200, r.text
    linea = r.json()["lineas"][0]
    assert Decimal(linea["total"]) == Decimal("1970.00") and linea["sale_de_caja"] is True
    linea = admin.put(url, json={"metodo_pago": "tarjeta"}).json()["lineas"][0]
    assert linea["sale_de_caja"] is False
    corregida = admin.put(url, json={"horas_trabajadas": 40, "horas_extra": 0}).json()["lineas"][0]
    assert Decimal(corregida["base"]) == Decimal("1600.00")
    mal = admin.put(url, json={"horas_extra": 41})
    assert mal.status_code == 400
    # Lo corregido a mano sobrevive a reabrir la semana; "Recalcular" lo descarta.
    assert Decimal(_abrir(admin)["lineas"][0]["horas_trabajadas"]) == Decimal("40")
    de_nuevo = admin.post(f"/nomina/periodos/{p['id']}/recalcular").json()["lineas"][0]
    assert Decimal(de_nuevo["horas_trabajadas"]) == Decimal("48")


def test_pagar_crea_gastos_por_metodo_e_idempotente(como_rol, seed, db_session, admin_pin):
    ana, beto = (
        _empleado(db_session, seed, "Ana"),
        _empleado(db_session, seed, "Beto", extra=40),
    )
    _asistencia(db_session, ana)
    _asistencia(db_session, beto)
    db_session.commit()
    admin = como_rol("administrador")
    p = _abrir(admin)
    admin.put(f"/nomina/periodos/{p['id']}/lineas/{beto.id}", json={"metodo_pago": "tarjeta"})
    body = {"pin_autorizacion": admin_pin["pin"]}
    malo = admin.post(f"/nomina/periodos/{p['id']}/pagar", json={"pin_autorizacion": "0000"})
    assert malo.status_code == 403
    r = admin.post(f"/nomina/periodos/{p['id']}/pagar", json=body)
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "pagada" and all(ln["pagada"] for ln in r.json()["lineas"])
    gastos = db_session.query(Gasto).filter(Gasto.tipo_gasto == "nomina").all()
    assert sorted((g.metodo_pago, g.total, g.turno_id) for g in gastos) == [
        ("efectivo", Decimal("1920.00"), None),
        ("tarjeta", Decimal("1920.00"), None),
    ]
    assert db_session.query(NominaDetalle).count() == 2
    # Repetir no duplica.
    assert admin.post(f"/nomina/periodos/{p['id']}/pagar", json=body).status_code == 200
    assert db_session.query(Gasto).filter(Gasto.tipo_gasto == "nomina").count() == 2
    # Ya pagada: no se edita.
    assert (
        admin.put(f"/nomina/periodos/{p['id']}/lineas/{ana.id}", json={"bonos": 1}).status_code
        == 409
    )


def test_pagar_desde_caja_exige_turno_y_lo_liga(como_rol, seed, db_session, admin_pin):
    ana = _empleado(db_session, seed, "Ana")
    _asistencia(db_session, ana)
    db_session.commit()
    admin = como_rol("administrador")
    p = _abrir(admin)
    admin.put(f"/nomina/periodos/{p['id']}/lineas/{ana.id}", json={"sale_de_caja": True})
    body = {"pin_autorizacion": admin_pin["pin"]}
    sin = admin.post(f"/nomina/periodos/{p['id']}/pagar", json=body)
    assert sin.status_code == 409 and db_session.query(Gasto).count() == 0
    turno = Turno(sucursal_id=seed["sucursal"].id, usuario_id=seed["usuario"].id, total_inicial=500)
    db_session.add(turno)
    db_session.commit()
    assert admin.post(f"/nomina/periodos/{p['id']}/pagar", json=body).status_code == 200
    assert db_session.query(Gasto).one().turno_id == turno.id


def test_bloqueo_por_entrada_sin_salida_solo_a_su_dueno(como_rol, seed, db_session, admin_pin):
    ana, beto = _empleado(db_session, seed, "Ana"), _empleado(db_session, seed, "Beto")
    _asistencia(db_session, ana)
    _asistencia(db_session, beto)
    db_session.add(
        RegistroAsistencia(usuario_id=ana.id, fecha_entrada=_dt(19, 9), fecha_salida=None)
    )
    db_session.commit()
    admin = como_rol("administrador")
    p = _abrir(admin)
    bloqueos = {ln["nombre"]: ln["bloqueo"] for ln in p["lineas"]}
    assert "sin salida" in bloqueos["Ana"] and bloqueos["Beto"] is None
    body = {"pin_autorizacion": admin_pin["pin"], "usuario_ids": [ana.id]}
    r = admin.post(f"/nomina/periodos/{p['id']}/pagar", json=body)
    assert r.status_code == 409 and "sin salida" in r.json()["detail"]
    # Sin elegir a nadie se paga a quien sí se puede: Beto.
    r = admin.post(f"/nomina/periodos/{p['id']}/pagar", json={"pin_autorizacion": admin_pin["pin"]})
    assert r.status_code == 200, r.text
    pagadas = {ln["nombre"]: ln["pagada"] for ln in r.json()["lineas"]}
    assert pagadas == {"Ana": False, "Beto": True} and r.json()["estado"] == "borrador"
    assert db_session.query(Gasto).filter(Gasto.tipo_gasto == "nomina").count() == 1


def test_se_paga_desde_el_ultimo_dia_de_cada_quien(
    como_rol, seed, db_session, admin_pin, monkeypatch
):
    # Hoy es jueves 15/10: Ana solo va martes y miércoles; Beto, de martes a domingo.
    monkeypatch.setattr("app.routers.nomina.jornada_actual", lambda: date(2026, 10, 15))
    ana = _empleado(db_session, seed, "Ana", horario=(1, 2))
    beto = _empleado(db_session, seed, "Beto")
    _asistencia(db_session, ana, dias=(13, 14))
    _asistencia(db_session, beto, dias=(13, 14, 15))
    db_session.commit()
    admin = como_rol("administrador")
    p = _abrir(admin)
    lineas = {ln["nombre"]: ln for ln in p["lineas"]}
    assert lineas["Ana"]["bloqueo"] is None and lineas["Ana"]["ultimo_dia"] == "2026-10-14"
    assert lineas["Beto"]["ultimo_dia"] == "2026-10-18"
    assert "domingo 18/10" in lineas["Beto"]["bloqueo"]
    body = {"pin_autorizacion": admin_pin["pin"]}
    assert (
        admin.post(
            f"/nomina/periodos/{p['id']}/pagar", json={**body, "usuario_ids": [beto.id]}
        ).status_code
        == 409
    )
    r = admin.post(f"/nomina/periodos/{p['id']}/pagar", json=body)
    assert r.status_code == 200, r.text
    assert {ln["nombre"]: ln["pagada"] for ln in r.json()["lineas"]} == {"Ana": True, "Beto": False}
    assert r.json()["estado"] == "borrador"
    gasto = db_session.query(Gasto).filter(Gasto.tipo_gasto == "nomina").one()
    assert gasto.total == Decimal("640.00")  # 16 h × 40
    # Ana ya cobrada: ya no se edita ni se recalcula; Beto sigue abierto.
    assert (
        admin.put(f"/nomina/periodos/{p['id']}/lineas/{ana.id}", json={"bonos": 1}).status_code
        == 409
    )


def test_solo_admin_y_aislamiento_de_sucursal(como_rol, seed, db_session):
    ana = _empleado(db_session, seed, "Ana")
    _asistencia(db_session, ana)
    db_session.commit()
    assert (
        como_rol("cajero").post("/nomina/periodos", json={"fecha_inicio": DIA_SEMANA}).status_code
        == 403
    )
    p = _abrir(como_rol("administrador"))
    otra = Sucursal(nombre="Norte")
    db_session.add(otra)
    db_session.flush()
    ajeno = como_rol("administrador", sucursal_id=otra.id)
    assert (
        ajeno.put(f"/nomina/periodos/{p['id']}/lineas/{ana.id}", json={"bonos": 1}).status_code
        == 404
    )
    assert (
        ajeno.post(f"/nomina/periodos/{p['id']}/pagar", json={"pin_autorizacion": "1"}).status_code
        == 404
    )
    assert _abrir(ajeno)["lineas"] == []


def test_marca_salidas_automaticas_para_revision(como_rol, seed, db_session):
    ana = _empleado(db_session, seed, "Ana")
    _asistencia(db_session, ana, dias=(13, 14, 15, 16, 17))
    db_session.add(
        RegistroAsistencia(
            usuario_id=ana.id,
            fecha_entrada=_dt(18, 9),
            fecha_salida=datetime(2026, 10, 19, 0, 30, tzinfo=MEXICO_TZ),
            cierre_automatico=True,
        )
    )
    db_session.commit()
    linea = _abrir(como_rol("administrador"))["lineas"][0]
    assert linea["salidas_automaticas"] == 1
    assert Decimal(linea["horas_extra"]) == Decimal("7.50")  # 15.5 h: por eso se avisa


def test_base_semanal_reproduce_empleado_a_y_paga(
    como_rol, seed, db_session, admin_pin, monkeypatch
):
    monkeypatch.setattr("app.routers.nomina.jornada_actual", lambda: date(2026, 10, 19))
    ana = _empleado(db_session, seed, "Empleado a")
    pago = db_session.query(EmpleadoPago).filter_by(usuario_id=ana.id).one()
    pago.base_semanal = Decimal(2200)
    for horario in db_session.query(HorarioEmpleado).filter_by(usuario_id=ana.id):
        horario.hora_entrada, horario.hora_salida = time(16), time(0)
    for dia, h, m in [
        (13, 13, 49),
        (14, 13, 38),
        (15, 13, 53),
        (16, 13, 1),
        (17, 13, 31),
        (18, 12, 58),
    ]:
        db_session.add(
            RegistroAsistencia(
                usuario_id=ana.id, fecha_entrada=_dt(dia, h, m), fecha_salida=_dt(dia, 23, 30)
            )
        )
    db_session.commit()
    admin = como_rol("administrador")
    periodo = _abrir(admin)
    linea = periodo["lineas"][0]
    assert linea["bloqueo"] is None
    assert Decimal(linea["horas_extra"]) == Decimal(15)
    assert Decimal(linea["total"]) == Decimal(3400)
    r = admin.post(
        f"/nomina/periodos/{periodo['id']}/pagar",
        json={"pin_autorizacion": admin_pin["pin"], "usuario_ids": [ana.id]},
    )
    assert r.status_code == 200, r.text
    assert Decimal(r.json()["lineas"][0]["total"]) == Decimal(3400)
    assert db_session.query(Gasto).one().total == Decimal(3400)


def test_base_semanal_bloquea_checadas_incompletas(
    como_rol, seed, db_session, admin_pin, monkeypatch
):
    monkeypatch.setattr("app.routers.nomina.jornada_actual", lambda: date(2026, 10, 19))
    ana = _empleado(db_session, seed, "Ana")
    db_session.query(EmpleadoPago).filter_by(usuario_id=ana.id).one().base_semanal = Decimal(2200)
    _asistencia(db_session, ana, dias=(13,))
    db_session.commit()
    admin = como_rol("administrador")
    periodo = _abrir(admin)
    assert "sin checada" in periodo["lineas"][0]["bloqueo"]
    r = admin.post(
        f"/nomina/periodos/{periodo['id']}/pagar",
        json={"pin_autorizacion": admin_pin["pin"], "usuario_ids": [ana.id]},
    )
    assert r.status_code == 409
    assert db_session.query(Gasto).count() == 0


def _pago_confirmado(linea, pin):
    return {
        "pin_autorizacion": pin,
        "usuario_ids": [linea["usuario_id"]],
        "client_request_id": str(uuid4()),
        "confirmacion": {
            "usuario_id": linea["usuario_id"],
            "monto": linea["total"],
            "registro_ids": [d["registro_id"] for d in linea["dias"] if not d["pagada"]],
            "huella": linea["huella_confirmacion"],
        },
    }


def test_tarifa_diaria_acumula_dos_dias_y_paga_una_vez(
    como_rol, seed, db_session, admin_pin, monkeypatch
):
    monkeypatch.setattr("app.routers.nomina.jornada_actual", lambda: date(2026, 10, 19))
    u = _empleado(db_session, seed, "Empleado F", horario=(4, 5))
    db_session.query(EmpleadoPago).filter_by(usuario_id=u.id).one().base_diaria = Decimal(300)
    _asistencia(db_session, u, dias=(16, 17))
    db_session.commit()
    admin = como_rol("administrador")
    periodo = _abrir(admin)
    linea = periodo["lineas"][0]
    assert linea["dias_trabajados"] == 2
    assert {d["fecha"] for d in linea["dias"]} == {"2026-10-16", "2026-10-17"}
    assert Decimal(linea["base_diaria_calculada"]) == Decimal(300)
    assert Decimal(linea["total"]) == Decimal(600)
    assert Decimal(linea["horas_trabajadas"]) == Decimal(16)
    assert linea["bloqueo"] is None
    from app.models import NominaLinea

    anterior = db_session.query(NominaLinea).filter_by(usuario_id=u.id).one()
    anterior.horas_trabajadas = Decimal(9)
    anterior.horas_ajustadas = True
    db_session.commit()
    linea = _abrir(admin)["lineas"][0]
    assert Decimal(linea["horas_trabajadas"]) == Decimal(16)
    url = f"/nomina/periodos/{periodo['id']}/pagar"
    payload = _pago_confirmado(linea, admin_pin["pin"])
    assert admin.post(url, json=payload).status_code == 200
    assert admin.post(url, json=payload).status_code == 200
    assert db_session.query(Gasto).count() == 1
    assert db_session.query(Gasto).one().total == Decimal(600)


def test_tarifa_diaria_solo_paga_dia_trabajado_y_bloquea_asistencia_incompleta(
    como_rol, seed, db_session, admin_pin, monkeypatch
):
    monkeypatch.setattr("app.routers.nomina.jornada_actual", lambda: date(2026, 10, 19))
    u = _empleado(db_session, seed, "Empleado F", horario=(4, 5))
    db_session.query(EmpleadoPago).filter_by(usuario_id=u.id).one().base_diaria = Decimal(300)
    _asistencia(db_session, u, dias=(16,))
    db_session.commit()
    admin = como_rol("administrador")
    periodo = _abrir(admin)
    ln = periodo["lineas"][0]
    assert ln["dias_trabajados"] == 1 and ln["faltas"] == 0
    assert Decimal(ln["total"]) == Decimal(300) and ln["bloqueo"] is None
    db_session.add(RegistroAsistencia(usuario_id=u.id, fecha_entrada=_dt(17, 8)))
    db_session.commit()
    periodo = _abrir(admin)
    assert "incompleta" in periodo["lineas"][0]["bloqueo"]
    r = admin.post(
        f"/nomina/periodos/{periodo['id']}/pagar",
        json={"pin_autorizacion": admin_pin["pin"], "usuario_ids": [u.id]},
    )
    assert r.status_code == 409
    assert db_session.query(Gasto).count() == 0


def test_tarifa_diaria_paga_checada_fuera_horario(
    como_rol, seed, db_session, admin_pin, monkeypatch
):
    monkeypatch.setattr("app.routers.nomina.jornada_actual", lambda: date(2026, 10, 19))
    u = _empleado(db_session, seed, "Empleado G", horario=(4, 5))
    db_session.query(EmpleadoPago).filter_by(usuario_id=u.id).one().base_diaria = Decimal(300)
    _asistencia(db_session, u, dias=(13,))  # martes, fuera de viernes/sábado
    db_session.commit()
    admin = como_rol("administrador")
    periodo = _abrir(admin)
    ln = periodo["lineas"][0]
    assert ln["dias_trabajados"] == 1
    assert ln["dias"][0]["fuera_horario"] is True
    assert Decimal(ln["base"]) == Decimal(300)
    assert Decimal(ln["horas_extra"]) == 0
    assert ln["bloqueo"] is None
    r = admin.post(
        f"/nomina/periodos/{periodo['id']}/pagar",
        json=_pago_confirmado(ln, admin_pin["pin"]),
    )
    assert r.status_code == 200, r.text
    assert db_session.query(Gasto).one().total == Decimal(300)


def test_fuera_horario_incompleto_sigue_bloqueado(
    como_rol, seed, db_session, admin_pin, monkeypatch
):
    monkeypatch.setattr("app.routers.nomina.jornada_actual", lambda: date(2026, 10, 19))
    u = _empleado(db_session, seed, "Empleado G", horario=(4, 5))
    db_session.query(EmpleadoPago).filter_by(usuario_id=u.id).one().base_diaria = Decimal(300)
    db_session.add(RegistroAsistencia(usuario_id=u.id, fecha_entrada=_dt(13, 8)))
    db_session.commit()
    admin = como_rol("administrador")
    periodo = _abrir(admin)
    ln = periodo["lineas"][0]
    assert ln["dias"][0]["fuera_horario"] is True
    assert ln["dias_trabajados"] == 0 and Decimal(ln["total"]) == 0
    assert "incompleta" in ln["bloqueo"]
    r = admin.post(
        f"/nomina/periodos/{periodo['id']}/pagar",
        json={"pin_autorizacion": admin_pin["pin"], "usuario_ids": [u.id]},
    )
    assert r.status_code == 409
    assert db_session.query(Gasto).count() == 0


def test_pagos_parciales_miercoles_y_sabado_sin_duplicar(
    como_rol, seed, db_session, admin_pin, monkeypatch
):
    from app.models import NominaJornadaPagada

    hoy = [date(2026, 10, 14)]
    monkeypatch.setattr("app.routers.nomina.jornada_actual", lambda: hoy[0])
    u = _empleado(db_session, seed, "Empleado G", horario=(4, 5))
    db_session.query(EmpleadoPago).filter_by(usuario_id=u.id).one().base_diaria = Decimal(300)
    _asistencia(db_session, u, dias=(14,))
    db_session.commit()
    admin = como_rol("administrador", id=admin_pin["usuario"].id)
    periodo = _abrir(admin)
    assert periodo["lineas"][0]["bloqueo"] is None
    assert Decimal(periodo["lineas"][0]["total"]) == 300
    url = f"/nomina/periodos/{periodo['id']}/pagar"
    payload = _pago_confirmado(periodo["lineas"][0], admin_pin["pin"])
    r = admin.post(url, json=payload)
    assert r.status_code == 200, r.text
    assert Decimal(r.json()["lineas"][0]["total"]) == 0
    assert r.json()["lineas"][0]["dias"][0]["pagada"] is True
    assert admin.post(url, json=payload).status_code == 200
    assert db_session.query(Gasto).count() == 1
    hoy[0] = date(2026, 10, 17)
    _asistencia(db_session, u, dias=(17,))
    db_session.commit()
    periodo = _abrir(admin)
    ln = periodo["lineas"][0]
    assert Decimal(ln["total"]) == 300
    assert [(d["fecha"], d["pagada"]) for d in ln["dias"]] == [
        ("2026-10-14", True),
        ("2026-10-17", False),
    ]
    # Reintentar la operación original no paga la jornada nueva.
    assert admin.post(url, json=payload).status_code == 200
    assert db_session.query(Gasto).count() == 1
    nuevo_payload = _pago_confirmado(ln, admin_pin["pin"])
    assert admin.post(url, json=nuevo_payload).status_code == 200
    assert db_session.query(Gasto).count() == 2
    assert db_session.query(NominaJornadaPagada).count() == 2
    assert sum(g.total for g in db_session.query(Gasto)) == Decimal(600)


def test_confirmacion_rechaza_cambios_y_claves_reutilizadas(
    como_rol, seed, db_session, admin_pin, monkeypatch
):
    from app.models import NominaJornadaPagada, OperacionNomina

    monkeypatch.setattr("app.routers.nomina.jornada_actual", lambda: date(2026, 10, 19))
    u = _empleado(db_session, seed, "Empleado prueba", horario=(4, 5))
    db_session.query(EmpleadoPago).filter_by(usuario_id=u.id).one().base_diaria = Decimal(300)
    _asistencia(db_session, u, dias=(16,))
    db_session.commit()
    admin = como_rol("administrador", id=admin_pin["usuario"].id)
    periodo = _abrir(admin)
    url = f"/nomina/periodos/{periodo['id']}/pagar"
    anterior = _pago_confirmado(periodo["lineas"][0], admin_pin["pin"])
    assert (
        admin.post(
            url, json={"pin_autorizacion": admin_pin["pin"], "usuario_ids": [u.id]}
        ).status_code
        == 422
    )
    importe_distinto = {**anterior, "confirmacion": {**anterior["confirmacion"], "monto": "1.00"}}
    assert admin.post(url, json=importe_distinto).status_code == 409
    ids_duplicados = {
        **anterior,
        "confirmacion": {
            **anterior["confirmacion"],
            "registro_ids": anterior["confirmacion"]["registro_ids"] * 2,
        },
    }
    assert admin.post(url, json=ids_duplicados).status_code == 409
    # Un ajuste de asistencia entre la vista y la confirmación invalida el snapshot.
    reg = db_session.query(RegistroAsistencia).filter_by(usuario_id=u.id).one()
    reg.fecha_entrada = _dt(16, 8, 31)
    db_session.commit()
    r = admin.post(url, json=anterior)
    assert r.status_code == 409, r.text
    assert db_session.query(Gasto).count() == 0
    assert db_session.query(NominaJornadaPagada).count() == 0
    assert db_session.query(OperacionNomina).count() == 0
    # Una confirmación nueva paga exactamente la jornada mostrada.
    actual = _abrir(admin)["lineas"][0]
    confirmado = _pago_confirmado(actual, admin_pin["pin"])
    primera = admin.post(url, json=confirmado)
    assert primera.status_code == 200, primera.text
    assert db_session.query(NominaJornadaPagada).count() == 1
    registro_pagado = confirmado["confirmacion"]["registro_ids"][0]
    assert (
        admin.patch(
            f"/asistencia/{registro_pagado}/confirmar-salida",
            json={"fecha_salida": _dt(16, 17).isoformat()},
        ).status_code
        == 409
    )
    # La misma clave con otro monto no puede convertirse en otra operación.
    modificado = {**confirmado, "confirmacion": {**confirmado["confirmacion"], "monto": "1.00"}}
    assert admin.post(url, json=modificado).status_code == 409
    assert db_session.query(Gasto).count() == 1


def test_confirmacion_caducada_rechaza_jornada_nueva_y_tarifa_cambiada(
    como_rol, seed, db_session, admin_pin, monkeypatch
):
    monkeypatch.setattr("app.routers.nomina.jornada_actual", lambda: date(2026, 10, 19))
    u = _empleado(db_session, seed, "Empleado prueba", horario=(4, 5))
    pago = db_session.query(EmpleadoPago).filter_by(usuario_id=u.id).one()
    pago.base_diaria = Decimal(300)
    _asistencia(db_session, u, dias=(16,))
    db_session.commit()
    admin = como_rol("administrador", id=admin_pin["usuario"].id)
    periodo = _abrir(admin)
    url = f"/nomina/periodos/{periodo['id']}/pagar"
    anterior = _pago_confirmado(periodo["lineas"][0], admin_pin["pin"])
    _asistencia(db_session, u, dias=(17,))
    db_session.commit()
    assert admin.post(url, json=anterior).status_code == 409
    nuevo = _pago_confirmado(_abrir(admin)["lineas"][0], admin_pin["pin"])
    pago.base_diaria = Decimal(350)
    db_session.commit()
    assert admin.post(url, json=nuevo).status_code == 409
    assert db_session.query(Gasto).count() == 0


def test_reintentos_concurrentes_de_pago_en_postgres(
    como_rol, seed, db_engine, db_session, admin_pin, monkeypatch
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    import pytest

    from app.models import NominaJornadaPagada, OperacionNomina

    if db_engine.dialect.name != "postgresql":
        pytest.skip("Requiere PostgreSQL desechable")
    monkeypatch.setattr("app.routers.nomina.jornada_actual", lambda: date(2026, 10, 19))
    u = _empleado(db_session, seed, "Empleado prueba", horario=(4, 5))
    db_session.query(EmpleadoPago).filter_by(usuario_id=u.id).one().base_diaria = Decimal(300)
    _asistencia(db_session, u, dias=(16,))
    db_session.commit()
    admin = como_rol("administrador", id=admin_pin["usuario"].id)
    periodo = _abrir(admin)
    payload = _pago_confirmado(periodo["lineas"][0], admin_pin["pin"])
    url = f"/nomina/periodos/{periodo['id']}/pagar"
    barrera = Barrier(2)

    def enviar():
        barrera.wait(timeout=10)
        return admin.post(url, json=payload)

    with ThreadPoolExecutor(max_workers=2) as pool:
        respuestas = list(pool.map(lambda _: enviar(), range(2)))
    assert [r.status_code for r in respuestas] == [200, 200]
    assert respuestas[0].json() == respuestas[1].json()
    db_session.expire_all()
    assert db_session.query(Gasto).count() == 1
    assert db_session.query(NominaJornadaPagada).count() == 1
    assert db_session.query(OperacionNomina).count() == 1


def test_pago_registra_solo_jornadas_confirmadas_si_aparece_otra_durante_pago(
    como_rol, seed, db_session, admin_pin, monkeypatch
):
    from app.models import NominaJornadaPagada
    from app.routers import nomina

    monkeypatch.setattr("app.routers.nomina.jornada_actual", lambda: date(2026, 10, 19))
    u = _empleado(db_session, seed, "Empleado prueba", horario=(4, 5))
    db_session.query(EmpleadoPago).filter_by(usuario_id=u.id).one().base_diaria = Decimal(300)
    _asistencia(db_session, u, dias=(16,))
    db_session.commit()
    admin = como_rol("administrador", id=admin_pin["usuario"].id)
    periodo = _abrir(admin)
    payload = _pago_confirmado(periodo["lineas"][0], admin_pin["pin"])
    original = nomina._respuesta
    insertada = False

    def respuesta_con_nueva_jornada(db, periodo):
        nonlocal insertada
        vista = original(db, periodo)
        if not insertada:
            insertada = True
            db.add(
                RegistroAsistencia(
                    usuario_id=u.id, fecha_entrada=_dt(17, 8), fecha_salida=_dt(17, 16)
                )
            )
            db.flush()
        return vista

    monkeypatch.setattr(nomina, "_respuesta", respuesta_con_nueva_jornada)
    r = admin.post(f"/nomina/periodos/{periodo['id']}/pagar", json=payload)
    assert r.status_code == 200, r.text
    assert db_session.query(Gasto).one().total == Decimal(300)
    assert db_session.query(NominaJornadaPagada).count() == 1
    assert [(d["fecha"], d["pagada"]) for d in r.json()["lineas"][0]["dias"]] == [
        ("2026-10-16", True),
        ("2026-10-17", False),
    ]
    assert Decimal(r.json()["lineas"][0]["total"]) == 300
