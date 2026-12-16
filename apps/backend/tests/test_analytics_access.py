"""El PIN concede acceso limitado a la sesión y puede revocarse."""

from datetime import timedelta

from app.auth import create_access_token, get_current_active_user
from app.main import app
from app.models import AccesoAnaliticas
from app.utils.timezone import get_mexico_now


def _headers(user):
    return {"Authorization": "Bearer " + create_access_token({"sub": str(user.id)})}


def test_resumen_turno_requiere_pin_para_detalle(client, db_session, seed, admin_pin):
    from app.models import Turno

    app.dependency_overrides.pop(get_current_active_user, None)
    user = seed["usuario"]
    user.puede_caja = True
    turno = Turno(
        sucursal_id=user.sucursal_id, usuario_id=user.id, estado="abierto", total_inicial=100
    )
    db_session.add(turno)
    db_session.commit()
    headers = _headers(user)
    operativo = client.get(f"/turnos/{turno.id}/resumen", headers=headers)
    assert operativo.status_code == 200
    assert "uber_eats" not in operativo.json() and "comandas_cobradas" not in operativo.json()
    for ruta in ("/turnos/activo", f"/turnos/{turno.id}"):
        respuesta = client.get(ruta, headers=headers)
        assert respuesta.status_code == 200
        assert "ventas_uber" not in respuesta.json() and "pedidos_uber" not in respuesta.json()
    listado = client.get("/turnos/", headers=headers)
    assert listado.status_code == 200
    assert "ventas_uber" not in listado.json()[0] and "pedidos_uber" not in listado.json()[0]
    assert client.get(f"/turnos/{turno.id}/resumen/detallado", headers=headers).status_code == 403
    token = client.post(
        "/auth/analytics-access", headers=headers, json={"pin": admin_pin["pin"]}
    ).json()["token"]
    autorizado = {**headers, "X-Analytics-Token": token}
    assert (
        client.get(f"/turnos/{turno.id}/resumen/detallado", headers=autorizado).status_code == 200
    )
    assert (
        client.get(
            f"/turnos/{turno.id}/resumen/detallado",
            headers={**_headers(user), "X-Analytics-Token": token},
        ).status_code
        == 403
    )
    assert client.delete("/auth/analytics-access", headers=autorizado).status_code == 204
    assert (
        client.get(f"/turnos/{turno.id}/resumen/detallado", headers=autorizado).status_code == 403
    )
    token = client.post(
        "/auth/analytics-access", headers=headers, json={"pin": admin_pin["pin"]}
    ).json()["token"]
    autorizado["X-Analytics-Token"] = token
    db_session.query(AccesoAnaliticas).filter_by(revocado_en=None).update(
        {"expira_en": get_mexico_now() - timedelta(seconds=1)}
    )
    db_session.commit()
    assert (
        client.get(f"/turnos/{turno.id}/resumen/detallado", headers=autorizado).status_code == 403
    )


def test_acceso_analiticas_sesion_expiracion_y_revocacion(client, db_session, seed, admin_pin):
    app.dependency_overrides.pop(get_current_active_user, None)
    user = seed["usuario"]
    user.puede_caja = True
    db_session.commit()
    sesion = _headers(user)
    otra_sesion = _headers(user)
    assert client.get("/reportes/dia/analytics", headers=sesion).status_code == 403
    assert (
        client.post("/auth/analytics-access", headers=sesion, json={"pin": "0000"}).status_code
        == 403
    )
    response = client.post("/auth/analytics-access", headers=sesion, json={"pin": admin_pin["pin"]})
    assert response.status_code == 200
    grant = response.json()["token"]
    autorizado = {**sesion, "X-Analytics-Token": grant}
    assert client.get("/reportes/dia/analytics", headers=autorizado).status_code == 200
    assert client.get("/propinas/detalle", headers=autorizado).status_code == 200
    assert client.get("/reportes/dia/tickets", headers=autorizado).status_code == 200
    assert (
        client.get(
            "/reportes/dia/analytics", headers={**otra_sesion, "X-Analytics-Token": grant}
        ).status_code
        == 403
    )
    assert client.delete("/auth/analytics-access", headers=autorizado).status_code == 204
    assert client.get("/reportes/dia/analytics", headers=autorizado).status_code == 403
    response = client.post("/auth/analytics-access", headers=sesion, json={"pin": admin_pin["pin"]})
    autorizado["X-Analytics-Token"] = response.json()["token"]
    db_session.query(AccesoAnaliticas).filter_by(revocado_en=None).update(
        {"expira_en": get_mexico_now() - timedelta(seconds=1)}
    )
    db_session.commit()
    assert client.get("/reportes/dia/analytics", headers=autorizado).status_code == 403


def test_analiticas_se_revocan_al_quitar_caja_o_desactivar_autorizador(
    client, db_session, seed, admin_pin
):
    app.dependency_overrides.pop(get_current_active_user, None)
    user = seed["usuario"]
    user.puede_caja = True
    db_session.commit()
    headers = _headers(user)
    for route in (
        "/reportes/dia/analytics",
        "/reportes/dia/tickets",
        "/propinas/reporte",
        "/propinas/detalle",
    ):
        assert client.get(route, headers=headers).status_code == 403
    token = client.post(
        "/auth/analytics-access", headers=headers, json={"pin": admin_pin["pin"]}
    ).json()["token"]
    headers["X-Analytics-Token"] = token
    user.puede_caja = False
    db_session.commit()
    assert client.get("/reportes/dia/analytics", headers=headers).status_code == 403
    user.puede_caja = True
    admin_pin["usuario"].activo = False
    db_session.commit()
    assert client.get("/reportes/dia/analytics", headers=headers).status_code == 403


def test_permiso_temporal_no_revive_al_restaurar_caja(client, db_session, seed, admin_pin):
    app.dependency_overrides.pop(get_current_active_user, None)
    user = seed["usuario"]
    user.puede_caja = True
    db_session.commit()
    sesion = _headers(user)
    grant = client.post(
        "/auth/analytics-access", headers=sesion, json={"pin": admin_pin["pin"]}
    ).json()["token"]
    autorizado = {**sesion, "X-Analytics-Token": grant}
    admin_headers = _headers(admin_pin["usuario"])
    assert (
        client.put(
            f"/usuarios/{user.id}", headers=admin_headers, json={"puede_caja": False}
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"/usuarios/{user.id}", headers=admin_headers, json={"puede_caja": True}
        ).status_code
        == 200
    )
    assert client.get("/reportes/dia/analytics", headers=autorizado).status_code == 403


def test_pedidos_finales_no_eluden_pin_y_pendientes_siguen_visibles(
    client, db_session, seed, admin_pin
):
    from app.models import Pedido

    app.dependency_overrides.pop(get_current_active_user, None)
    user = seed["usuario"]
    user.puede_caja = True
    paid = db_session.query(Pedido).first()
    paid.estado = "pagado"
    db_session.commit()
    headers = _headers(user)
    response = client.get("/pedidos", headers=headers)
    assert response.status_code == 200
    assert paid.id not in {item["id"] for item in response.json()}
    assert client.get("/pedidos?estado=pagado", headers=headers).status_code == 403
    assert client.get(f"/pedidos/{paid.id}").status_code == 401
    assert client.get(f"/pedidos/{paid.id}", headers=headers).status_code == 403
    grant = client.post(
        "/auth/analytics-access", headers=headers, json={"pin": admin_pin["pin"]}
    ).json()["token"]
    headers["X-Analytics-Token"] = grant
    assert client.get(f"/pedidos/{paid.id}", headers=headers).status_code == 200
    # El modo KDS público no tiene acceso.
    assert client.get("/pedidos").status_code == 401


def test_impresion_operativa_y_final_requiere_permiso(
    client, db_session, seed, admin_pin, monkeypatch
):
    from app.models import Pedido

    async def no_print(*args, **kwargs):
        pass

    monkeypatch.setattr("app.routers.pedidos.print_ticket_automatic", no_print)
    app.dependency_overrides.pop(get_current_active_user, None)
    user = seed["usuario"]
    user.puede_caja = True
    active, paid = db_session.query(Pedido).limit(2).all()
    paid.estado = "pagado"
    db_session.commit()
    headers = _headers(user)
    assert client.post(f"/pedidos/{active.id}/imprimir", headers=headers).status_code == 200
    assert client.post(f"/pedidos/{paid.id}/imprimir", headers=headers).status_code == 403
    grant = client.post(
        "/auth/analytics-access", headers=headers, json={"pin": admin_pin["pin"]}
    ).json()["token"]
    headers["X-Analytics-Token"] = grant
    assert client.post(f"/pedidos/{paid.id}/imprimir", headers=headers).status_code == 409


def test_usuario_sin_modulos_no_consulta_pedidos_autenticado(client, db_session, seed):
    from app.models import Pedido

    app.dependency_overrides.pop(get_current_active_user, None)
    user = seed["usuario"]
    user.puede_meseros = False
    db_session.commit()
    headers = _headers(user)
    pedido = db_session.query(Pedido).first()
    assert client.get("/pedidos", headers=headers).status_code == 403
    assert client.get(f"/pedidos/{pedido.id}", headers=headers).status_code == 403
    assert client.post(f"/pedidos/{pedido.id}/imprimir", headers=headers).status_code == 403


def test_pedido_final_otra_sucursal_rechaza_por_sucursal_y_comodines_idempotencia(
    client, db_session, seed, admin_pin
):
    from app.models import Pedido, Sucursal

    app.dependency_overrides.pop(get_current_active_user, None)
    user = seed["usuario"]
    user.puede_caja = True
    otra = Sucursal(nombre="Norte")
    db_session.add(otra)
    db_session.flush()
    pedido_ajeno = Pedido(
        numero_display="Z9",
        total=90,
        estado="pagado",
        tipo_orden="aqui",
        sucursal_id=otra.id,
        usuario_id=user.id,
    )
    db_session.add(pedido_ajeno)
    db_session.commit()

    headers = _headers(user)
    grant = client.post(
        "/auth/analytics-access", headers=headers, json={"pin": admin_pin["pin"]}
    ).json()["token"]
    headers_con_pin = {**headers, "X-Analytics-Token": grant}

    # Incluso sin PIN, el rechazo es por sucursal (no revela si el pedido es terminal)
    r_get = client.get(f"/pedidos/{pedido_ajeno.id}", headers=headers)
    assert r_get.status_code == 403
    assert "permisos" in r_get.json()["detail"].lower()

    r_print = client.post(f"/pedidos/{pedido_ajeno.id}/imprimir", headers=headers_con_pin)
    assert r_print.status_code == 403
    assert "permisos" in r_print.json()["detail"].lower()

    # Un client_request_id con comodín LIKE (%) no debe coincidir con otro batch previo
    pedido_propio = (
        db_session.query(Pedido)
        .filter(Pedido.sucursal_id == user.sucursal_id, Pedido.estado == "pendiente")
        .first()
    )
    platillo = seed["platillos"][0]
    r1 = client.put(
        f"/pedidos/{pedido_propio.id}/agregar-articulos",
        headers=headers,
        json={
            "client_request_id": "req-real-1",
            "articulos": [{"platillo_id": platillo.id, "cantidad": 1}],
        },
    )
    assert r1.status_code == 200
    cantidad_tras_r1 = len(r1.json()["articulos_pedido"])

    r2 = client.put(
        f"/pedidos/{pedido_propio.id}/agregar-articulos",
        headers=headers,
        json={
            "client_request_id": "%",
            "articulos": [{"platillo_id": platillo.id, "cantidad": 1}],
        },
    )
    assert r2.status_code == 200
    assert len(r2.json()["articulos_pedido"]) == cantidad_tras_r1 + 1
