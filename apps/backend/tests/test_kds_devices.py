"""Device token del KDS: emisión desde /admin, scope por sucursal, revocación."""

from decimal import Decimal

from app.models import Pedido, Sucursal, Turno


def test_crear_dispositivo_devuelve_token_una_vez(como_rol, seed, admin_pin):
    admin_client = como_rol("administrador", id=admin_pin["usuario"].id)
    r = admin_client.post(
        "/admin/kds-devices", json={"nombre": "TV Centro", "sucursal_id": seed["sucursal"].id}
    )
    assert r.status_code == 200
    data = r.json()
    assert data["token"].startswith("kdsdev_")
    assert data["nombre"] == "TV Centro"
    assert data["sucursal_id"] == seed["sucursal"].id

    # Listar no vuelve a exponer el token en claro
    r_list = admin_client.get("/admin/kds-devices")
    assert r_list.status_code == 200
    assert "token" not in r_list.json()[0]


def test_token_de_dispositivo_filtra_por_sucursal(como_rol, client, db_session, seed, admin_pin):
    admin_client = como_rol("administrador", id=admin_pin["usuario"].id)
    otra_sucursal = Sucursal(nombre="Sur")
    db_session.add(otra_sucursal)
    db_session.commit()

    pedido_otra = Pedido(
        numero_display="B1",
        total=50,
        estado="pendiente",
        tipo_orden="aqui",
        sucursal_id=otra_sucursal.id,
        usuario_id=seed["usuario"].id,
    )
    db_session.add(pedido_otra)
    db_session.commit()

    device = admin_client.post(
        "/admin/kds-devices", json={"nombre": "TV Centro", "sucursal_id": seed["sucursal"].id}
    ).json()

    r = client.get("/pedidos", headers={"Authorization": f"Bearer {device['token']}"})
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 20  # los 20 pedidos del seed (sucursal Centro); el de "Sur" queda fuera
    assert all(p["sucursal_id"] == seed["sucursal"].id for p in data)
    # nombre_cliente SÍ viaja al KDS (VAL-298): cocina lo necesita para
    # anunciar pedidos para llevar sin mesa. Lo que se sigue ocultando es
    # información financiera.
    assert "total" not in data[0]
    assert "precio_cobrado" not in data[0]["articulos_pedido"][0]
    assert "precio" not in data[0]["articulos_pedido"][0]["platillo"]
    assert (
        client.get(
            f"/pedidos/{pedido_otra.id}", headers={"Authorization": f"Bearer {device['token']}"}
        ).status_code
        == 404
    )
    detalle = client.get(
        f"/pedidos/{data[0]['id']}", headers={"Authorization": f"Bearer {device['token']}"}
    )
    assert detalle.status_code == 200
    assert "total" not in detalle.json()
    assert "precio_cobrado" not in detalle.json()["articulos_pedido"][0]
    pedido_propio = db_session.get(Pedido, data[0]["id"])
    pedido_propio.estado = "pagado"
    db_session.commit()
    assert (
        client.get(
            f"/pedidos/{pedido_propio.id}", headers={"Authorization": f"Bearer {device['token']}"}
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/pedidos?estado=pagado", headers={"Authorization": f"Bearer {device['token']}"}
        ).status_code
        == 403
    )


def test_nombre_cliente_y_mesero_llegan_con_valor_real_al_dispositivo_kds(
    como_rol, client, db_session, seed, admin_pin
):
    """Regresión VAL-298: no basta con que falten las claves financieras —
    hay que verificar que nombre_cliente/usuario_nombre lleguen con el valor
    correcto, en listado y en detalle, para un pedido para llevar sin mesa."""
    admin_client = como_rol("administrador", id=admin_pin["usuario"].id)
    device = admin_client.post(
        "/admin/kds-devices", json={"nombre": "TV Centro", "sucursal_id": seed["sucursal"].id}
    ).json()

    turno = Turno(
        sucursal_id=seed["sucursal"].id,
        usuario_id=seed["usuario"].id,
        total_inicial=Decimal("500"),
        estado="abierto",
    )
    db_session.add(turno)
    db_session.commit()

    mesero_client = como_rol("mesero", id=seed["usuario"].id, nombre="Leo")
    r_crear = mesero_client.post(
        "/pedidos/",
        json={
            "nombre_cliente": "Ana Pérez",
            "mesa": None,
            "tipo_orden": "llevar",
            "articulos": [{"platillo_id": seed["platillos"][0].id, "cantidad": 1}],
        },
    )
    assert r_crear.status_code == 201
    pedido_id = r_crear.json()["id"]

    headers_kds = {"Authorization": f"Bearer {device['token']}"}
    listado = client.get("/pedidos", headers=headers_kds).json()
    en_lista = next(p for p in listado if p["id"] == pedido_id)
    assert en_lista["nombre_cliente"] == "Ana Pérez"
    assert en_lista["usuario_nombre"] == "Leo"
    assert "total" not in en_lista

    detalle = client.get(f"/pedidos/{pedido_id}", headers=headers_kds).json()
    assert detalle["nombre_cliente"] == "Ana Pérez"
    assert detalle["usuario_nombre"] == "Leo"
    assert "total" not in detalle
    assert "precio_cobrado" not in detalle["articulos_pedido"][0]


def test_dispositivo_revocado_recibe_401_no_modo_legado_sin_filtro(
    como_rol, client, db_session, seed, admin_pin
):
    """Un token revocado debe perder acceso, no ganarlo. Si cayera al modo
    público legado (sin filtro de sucursal) vería MÁS datos que cuando era
    válido — justo lo contrario de revocar."""
    admin_client = como_rol("administrador", id=admin_pin["usuario"].id)
    device = admin_client.post(
        "/admin/kds-devices", json={"nombre": "TV Centro", "sucursal_id": seed["sucursal"].id}
    ).json()
    admin_client.post(f"/admin/kds-devices/{device['id']}/revocar")

    r = client.get("/pedidos", headers={"Authorization": f"Bearer {device['token']}"})
    assert r.status_code == 401
    assert (
        client.get("/pedidos/1", headers={"Authorization": f"Bearer {device['token']}"}).status_code
        == 401
    )


def test_regenerar_invalida_el_token_anterior(como_rol, client, seed, admin_pin):
    admin_client = como_rol("administrador", id=admin_pin["usuario"].id)
    device = admin_client.post(
        "/admin/kds-devices", json={"nombre": "TV Centro", "sucursal_id": seed["sucursal"].id}
    ).json()
    viejo_token = device["token"]

    nuevo = admin_client.post(f"/admin/kds-devices/{device['id']}/regenerar").json()
    assert nuevo["token"] != viejo_token

    r_viejo = client.get("/pedidos", headers={"Authorization": f"Bearer {viejo_token}"})
    assert r_viejo.status_code == 401
    r_nuevo = client.get("/pedidos", headers={"Authorization": f"Bearer {nuevo['token']}"})
    assert r_nuevo.status_code == 200


def test_jwt_de_usuario_invalido_recibe_401_no_modo_legado(client):
    r = client.get("/pedidos", headers={"Authorization": "Bearer esto-no-es-un-jwt-valido"})
    assert r.status_code == 401


def test_sin_credenciales_rechaza_listado_y_detalle(client):
    assert client.get("/pedidos").status_code == 401
    assert client.get("/pedidos/1").status_code == 401


def test_usuario_solo_cocina_recibe_dto_operativo(client, seed, db_session):
    from app.auth import create_access_token

    user = seed["usuario"]
    user.puede_meseros = False
    user.puede_cocina = True
    db_session.commit()
    headers = {"Authorization": "Bearer " + create_access_token({"sub": str(user.id)})}
    pedido = client.get("/pedidos", headers=headers).json()[0]
    assert "total" not in pedido
    detalle = client.get(f"/pedidos/{pedido['id']}", headers=headers)
    assert detalle.status_code == 200 and "total" not in detalle.json()


def test_crear_dispositivo_requiere_admin(como_rol, seed):
    c = como_rol("cocina")
    r = c.post(
        "/admin/kds-devices", json={"nombre": "TV Centro", "sucursal_id": seed["sucursal"].id}
    )
    assert r.status_code == 403
