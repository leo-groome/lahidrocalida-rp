from uuid import uuid4

from app.models import CategoriaArticulo, Sucursal, Usuario


def key():
    return str(uuid4())


def test_conteo_y_lista(client, db_session, seed):
    seed["usuario"].rol = "administrador"
    categoria = CategoriaArticulo(nombre="Fríos")
    db_session.add(categoria)
    db_session.commit()
    item = client.post(
        "/inventario/articulos",
        json={
            "nombre": "Crema",
            "categoria_id": categoria.id,
            "unidad": "pza",
            "minimo": 2,
            "objetivo": 5,
        },
    )
    assert item.status_code == 201, item.text
    item_id = item.json()["id"]
    request = {"client_request_id": key()}
    session = client.post("/inventario/conteos", json=request)
    assert session.status_code == 200
    conteo_id = session.json()["id"]
    assert client.post("/inventario/conteos", json=request).json()["id"] == conteo_id
    lectura = {"client_request_id": key(), "articulo_id": item_id, "cantidad": "2"}
    url = f"/inventario/conteos/{conteo_id}/lecturas"
    assert client.post(url, json=lectura).status_code == 200
    assert client.post(url, json=lectura).status_code == 200
    assert client.post(url, json={**lectura, "cantidad": "1"}).status_code == 409
    detail = client.get(f"/inventario/conteos/{conteo_id}").json()["articulos"][0]
    assert detail["situacion"] == "pedir"
    assert float(detail["cantidad_sugerida"]) == 3
    assert client.post(f"/inventario/conteos/{conteo_id}/cerrar").status_code == 200
    assert client.post(url, json={**lectura, "client_request_id": key()}).status_code == 409


def test_roles_y_aislamiento(client, db_session, seed):
    assert client.get("/inventario/articulos").status_code == 403
    seed["usuario"].rol = "administrador"
    categoria = CategoriaArticulo(nombre="Verduras")
    other = Sucursal(nombre="Otra")
    db_session.add_all([categoria, other])
    db_session.commit()
    response = client.post(
        "/inventario/articulos",
        json={"nombre": "Cebolla", "categoria_id": categoria.id, "unidad": "kg"},
    )
    assert response.status_code == 201
    other_user = Usuario(
        nombre="Otro", pin="x", rol="administrador", sucursal_id=other.id, activo=True
    )
    db_session.add(other_user)
    db_session.commit()
    from app.auth import get_current_active_user
    from app.main import app

    app.dependency_overrides[get_current_active_user] = lambda: other_user
    assert client.get("/inventario/articulos").json() == []
    assert (
        client.put(
            f"/inventario/articulos/{response.json()['id']}",
            json={"nombre": "X", "categoria_id": categoria.id, "unidad": "kg"},
        ).status_code
        == 404
    )
