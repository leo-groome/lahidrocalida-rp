"""Device token del KDS: emisión desde /admin, scope por sucursal, revocación."""

from app.models import Pedido, Sucursal


def test_crear_dispositivo_devuelve_token_una_vez(admin_client, seed):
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


def test_token_de_dispositivo_filtra_por_sucursal(admin_client, client, db_session, seed):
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
    assert (
        client.get(
            f"/pedidos/{pedido_otra.id}", headers={"Authorization": f"Bearer {device['token']}"}
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/pedidos/{data[0]['id']}", headers={"Authorization": f"Bearer {device['token']}"}
        ).status_code
        == 200
    )


def test_dispositivo_revocado_recibe_401_no_modo_legado_sin_filtro(
    admin_client, client, db_session, seed
):
    """Un token revocado debe perder acceso, no ganarlo. Si cayera al modo
    público legado (sin filtro de sucursal) vería MÁS datos que cuando era
    válido — justo lo contrario de revocar."""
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


def test_regenerar_invalida_el_token_anterior(admin_client, client, seed):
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


def test_crear_dispositivo_requiere_admin(como_rol, seed):
    c = como_rol("cocina")
    r = c.post(
        "/admin/kds-devices", json={"nombre": "TV Centro", "sucursal_id": seed["sucursal"].id}
    )
    assert r.status_code == 403
