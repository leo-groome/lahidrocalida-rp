"""VAL-289: puede_caja=True da acceso a /turnos igual que rol='cajero', sin
perder el aislamiento por dueño/sucursal que antes comparaba contra
`rol == "cajero"` literal (un acceso adicional se colaba sin ese filtro)."""


def test_mesero_sin_puede_caja_no_entra_a_turnos(como_rol):
    r = como_rol("mesero").get("/turnos/activo")
    assert r.status_code == 403


def test_mesero_con_puede_caja_opera_turnos_como_cajero(como_rol):
    client = como_rol("mesero", puede_caja=True)

    r = client.post("/turnos/iniciar", json={"conteo_inicial": {"denominaciones": []}})
    assert r.status_code == 200, r.text
    turno_id = r.json()["id"]

    r = client.get("/turnos/activo")
    assert r.status_code == 200
    assert r.json()["id"] == turno_id

    r = client.get(f"/turnos/{turno_id}")
    assert r.status_code == 200


def test_mesero_con_puede_caja_no_ve_turno_de_otro(como_rol, db_session, seed):
    from app.models import Turno

    otro = Turno(
        sucursal_id=seed["sucursal"].id,
        usuario_id=999999,
        estado="abierto",
        total_inicial=0,
    )
    db_session.add(otro)
    db_session.commit()
    db_session.refresh(otro)

    client = como_rol("mesero", puede_caja=True)
    r = client.get(f"/turnos/{otro.id}")
    assert r.status_code == 403
