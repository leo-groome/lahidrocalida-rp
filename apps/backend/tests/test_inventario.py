from uuid import uuid4

from app.models import CategoriaArticulo, InventarioCategoria, Sucursal, Usuario


def key():
    return str(uuid4())


def test_conteo_y_lista(client, db_session, seed):
    seed["usuario"].rol = "administrador"
    categoria = InventarioCategoria(sucursal_id=seed["sucursal"].id, nombre="Fríos")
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
    categoria = InventarioCategoria(sucursal_id=seed["sucursal"].id, nombre="Verduras")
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


def test_categorias_separadas_de_compras(client, db_session, seed):
    seed["usuario"].rol = "administrador"
    db_session.commit()
    creada = client.post("/inventario/categorias", json={"nombre": " Limpieza "})
    assert creada.status_code == 201, creada.text
    categoria_id = creada.json()["id"]
    assert client.post("/inventario/categorias", json={"nombre": "limpieza"}).status_code == 409
    assert db_session.query(CategoriaArticulo).count() == 0
    url = f"/inventario/categorias/{categoria_id}"
    assert client.put(url, json={"nombre": "Aseo"}).json()["nombre"] == "Aseo"
    item = {"nombre": "Cloro", "categoria_id": categoria_id, "unidad": "litro"}
    assert client.post("/inventario/articulos", json=item).status_code == 201
    assert client.delete(url).status_code == 409

    otra = Sucursal(nombre="Otra")
    db_session.add(otra)
    db_session.commit()
    ajena = InventarioCategoria(sucursal_id=otra.id, nombre="Ajena")
    db_session.add(ajena)
    db_session.commit()
    assert [c["nombre"] for c in client.get("/inventario/categorias").json()] == ["Aseo"]
    assert client.delete(f"/inventario/categorias/{ajena.id}").status_code == 404
    response = client.post("/inventario/articulos", json={**item, "categoria_id": ajena.id})
    assert response.status_code == 422


def test_nombre_de_articulo_no_se_duplica(client, db_session, seed):
    seed["usuario"].rol = "administrador"
    db_session.commit()
    categoria = client.post("/inventario/categorias", json={"nombre": "Verdura"}).json()
    item = {"nombre": "Cebolla", "categoria_id": categoria["id"], "unidad": "kg"}
    assert client.post("/inventario/articulos", json=item).status_code == 201
    repetido = client.post("/inventario/articulos", json={**item, "nombre": "CEBOLLA"})
    assert repetido.status_code == 409


def test_lista_publicada_estable_y_permiso_independiente(client, db_session, seed):
    usuario = seed["usuario"]
    usuario.rol = "administrador"
    db_session.commit()
    categoria = client.post("/inventario/categorias", json={"nombre": "Prueba"}).json()
    config = {
        "nombre": "Leche",
        "categoria_id": categoria["id"],
        "unidad": "lt",
        "minimo": 2,
        "objetivo": 5,
    }
    item = client.post("/inventario/articulos", json=config).json()
    assert client.get("/inventario/lista-compra").json() is None
    conteo = client.post("/inventario/conteos", json={"client_request_id": key()}).json()["id"]
    assert (
        client.post("/inventario/conteos", json={"client_request_id": key()}).json()["id"] == conteo
    )
    assert (
        client.post(
            f"/inventario/conteos/{conteo}/lecturas",
            json={"client_request_id": key(), "articulo_id": item["id"], "cantidad": 1},
        ).status_code
        == 200
    )
    assert client.post(f"/inventario/conteos/{conteo}/cerrar").status_code == 200
    lista = client.get("/inventario/lista-compra").json()
    assert float(lista["articulos"][0]["cantidad_sugerida"]) == 4
    assert client.post(f"/inventario/conteos/{conteo}/cerrar").status_code == 200
    assert (
        client.put(
            f"/inventario/articulos/{item['id']}",
            json={**config, "nombre": "Otro", "activo": False},
        ).status_code
        == 200
    )
    siguiente = client.post("/inventario/conteos", json={"client_request_id": key()}).json()["id"]
    assert siguiente != conteo
    usuario.rol = "mesero"
    usuario.puede_lista_compras = True
    db_session.commit()
    assert client.get("/inventario/lista-compra").json() == lista
    usuario.puede_lista_compras = False
    db_session.commit()
    assert client.get("/inventario/lista-compra").status_code == 403


def test_lista_no_cruza_sucursales(client, db_session, seed):
    seed["usuario"].rol = "administrador"
    db_session.commit()
    conteo = client.post("/inventario/conteos", json={"client_request_id": key()}).json()["id"]
    assert client.post(f"/inventario/conteos/{conteo}/cerrar").status_code == 200
    otra = Sucursal(nombre="Otra sucursal")
    db_session.add(otra)
    db_session.commit()
    seed["usuario"].sucursal_id = otra.id
    db_session.commit()
    assert client.get("/inventario/lista-compra").json() is None
    assert client.post(f"/inventario/conteos/{conteo}/cerrar").status_code == 404


def test_referencia_es_del_conteo_cerrado_anterior(client, db_session, seed):
    seed["usuario"].rol = "administrador"
    db_session.commit()
    categoria = client.post("/inventario/categorias", json={"nombre": "Referencia"}).json()
    articulo = client.post(
        "/inventario/articulos",
        json={"nombre": "Leche", "categoria_id": categoria["id"], "unidad": "lt"},
    ).json()
    primero = client.post("/inventario/conteos", json={"client_request_id": key()}).json()["id"]
    client.post(
        f"/inventario/conteos/{primero}/lecturas",
        json={"client_request_id": key(), "articulo_id": articulo["id"], "cantidad": 0},
    )
    client.post(f"/inventario/conteos/{primero}/cerrar")
    segundo = client.post("/inventario/conteos", json={"client_request_id": key()}).json()["id"]
    detalle = client.get(f"/inventario/conteos/{segundo}").json()["articulos"][0]
    assert detalle["lectura"] is None
    assert float(detalle["lectura_anterior"]["cantidad"]) == 0
    client.post(f"/inventario/conteos/{segundo}/cerrar")
    tercero = client.post("/inventario/conteos", json={"client_request_id": key()}).json()["id"]
    assert (
        client.get(f"/inventario/conteos/{tercero}").json()["articulos"][0]["lectura_anterior"]
        is None
    )


def test_conteos_concurrentes_postgresql(db_engine, seed):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    import pytest
    from sqlalchemy.orm import Session

    from app.models import InventarioConteo, InventarioListaCompra
    from app.routers.inventario import NuevaSesion, cerrar, iniciar

    if db_engine.dialect.name != "postgresql":
        pytest.skip("Requiere bloqueos de PostgreSQL")
    user_id = seed["usuario"].id
    sid = seed["sucursal"].id
    barrier = Barrier(2)

    def iniciar_concurrente(_):
        with Session(db_engine) as db:
            user = db.get(Usuario, user_id)
            barrier.wait(timeout=10)
            return iniciar(NuevaSesion(client_request_id=uuid4()), db, user)["id"]

    with ThreadPoolExecutor(max_workers=2) as executor:
        ids = list(executor.map(iniciar_concurrente, range(2)))
    assert ids[0] == ids[1]
    with Session(db_engine) as db:
        assert db.query(InventarioConteo).filter_by(sucursal_id=sid, cerrado=False).count() == 1
    barrier = Barrier(2)

    def cerrar_concurrente(_):
        with Session(db_engine) as db:
            user = db.get(Usuario, user_id)
            barrier.wait(timeout=10)
            return cerrar(ids[0], db, user)

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert all(result["cerrado"] for result in executor.map(cerrar_concurrente, range(2)))
    with Session(db_engine) as db:
        assert (
            db.query(InventarioListaCompra).filter_by(sucursal_id=sid, conteo_id=ids[0]).count()
            == 1
        )


def test_reintento_de_inicio_reutilizado_despues_del_cierre(client, db_session, seed):
    seed["usuario"].rol = "administrador"
    db_session.commit()
    primero = client.post("/inventario/conteos", json={"client_request_id": key()}).json()["id"]
    segundo_request = {"client_request_id": key()}
    assert client.post("/inventario/conteos", json=segundo_request).json()["id"] == primero
    assert client.post(f"/inventario/conteos/{primero}/cerrar").status_code == 200
    repetido = client.post("/inventario/conteos", json=segundo_request).json()
    assert repetido["id"] == primero and repetido["cerrado"] is True
    assert len(client.get("/inventario/conteos").json()) == 1


def test_referencia_usa_ultimo_cierre_no_ultima_creacion(client, db_session, seed):
    from app.models import InventarioConteo

    seed["usuario"].rol = "administrador"
    db_session.commit()
    categoria = client.post("/inventario/categorias", json={"nombre": "Leche"}).json()
    item = client.post(
        "/inventario/articulos",
        json={"nombre": "Leche", "categoria_id": categoria["id"], "unidad": "lt"},
    ).json()
    primero = client.post("/inventario/conteos", json={"client_request_id": key()}).json()["id"]
    anterior = InventarioConteo(
        sucursal_id=seed["sucursal"].id, usuario_id=seed["usuario"].id, client_request_id=key()
    )
    db_session.add(anterior)
    db_session.commit()
    segundo = anterior.id
    for conteo, cantidad in ((primero, 1), (segundo, 2)):
        assert (
            client.post(
                f"/inventario/conteos/{conteo}/lecturas",
                json={"client_request_id": key(), "articulo_id": item["id"], "cantidad": cantidad},
            ).status_code
            == 200
        )
    assert client.post(f"/inventario/conteos/{segundo}/cerrar").status_code == 200
    assert client.post(f"/inventario/conteos/{primero}/cerrar").status_code == 200
    nuevo = client.post("/inventario/conteos", json={"client_request_id": key()}).json()["id"]
    lectura = client.get(f"/inventario/conteos/{nuevo}").json()["articulos"][0]["lectura_anterior"]
    assert float(lectura["cantidad"]) == 1
    historico = client.get(f"/inventario/conteos/{segundo}").json()["articulos"][0][
        "lectura_anterior"
    ]
    assert historico is None
