"""PUT /pedidos/{id}/agregar-articulos: UniqueConstraint + IntegrityError (S2 2.7)."""

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import ArticuloPedido, Pedido


def _crear_pedido_pendiente(db_session, seed):
    pedido = Pedido(
        numero_display="920",
        total=0,
        estado="pendiente",
        tipo_orden="aqui",
        sucursal_id=seed["sucursal"].id,
        usuario_id=seed["usuario"].id,
    )
    db_session.add(pedido)
    db_session.commit()
    db_session.refresh(pedido)
    return pedido


def test_batch_de_varios_articulos_con_mismo_client_request_id_no_colisiona(
    como_rol, seed, db_session
):
    """El índice dentro del batch (":<i>") evita que 2+ artículos del MISMO
    request con el MISMO client_request_id violen la unicidad entre sí."""
    pedido = _crear_pedido_pendiente(db_session, seed)
    r = como_rol("mesero").put(
        f"/pedidos/{pedido.id}/agregar-articulos",
        json={
            "articulos": [
                {"platillo_id": seed["platillos"][0].id, "cantidad": 1},
                {"platillo_id": seed["platillos"][1].id, "cantidad": 1},
                {"platillo_id": seed["platillos"][2].id, "cantidad": 1},
            ],
            "client_request_id": "batch-1",
        },
    )
    assert r.status_code == 200
    articulos = db_session.query(ArticuloPedido).filter(ArticuloPedido.pedido_id == pedido.id).all()
    assert len(articulos) == 3
    assert {a.client_request_id for a in articulos} == {"batch-1:0", "batch-1:1", "batch-1:2"}


def test_replay_con_mismo_client_request_id_no_duplica(como_rol, seed, db_session):
    pedido = _crear_pedido_pendiente(db_session, seed)
    payload = {
        "articulos": [{"platillo_id": seed["platillos"][0].id, "cantidad": 2}],
        "client_request_id": "batch-2",
    }
    mesero = como_rol("mesero")
    r1 = mesero.put(f"/pedidos/{pedido.id}/agregar-articulos", json=payload)
    assert r1.status_code == 200

    r2 = mesero.put(f"/pedidos/{pedido.id}/agregar-articulos", json=payload)
    assert r2.status_code == 200

    articulos = db_session.query(ArticuloPedido).filter(ArticuloPedido.pedido_id == pedido.id).all()
    assert len(articulos) == 1  # no se duplicó


def test_replay_no_expone_pedido_final(como_rol, seed, db_session):
    pedido = _crear_pedido_pendiente(db_session, seed)
    payload = {
        "articulos": [{"platillo_id": seed["platillos"][0].id, "cantidad": 1}],
        "client_request_id": "replay-final",
    }
    cliente = como_rol("mesero")
    assert cliente.put(f"/pedidos/{pedido.id}/agregar-articulos", json=payload).status_code == 200
    pedido.estado = "pagado"
    db_session.commit()
    assert cliente.put(f"/pedidos/{pedido.id}/agregar-articulos", json=payload).status_code == 403


def test_agregar_a_listo_conserva_estados_y_permite_terminar(como_rol, seed, db_session):
    pedido = _crear_pedido_pendiente(db_session, seed)
    pedido.estado = "listo"
    anteriores = [
        ArticuloPedido(
            pedido_id=pedido.id,
            platillo_id=seed["platillos"][i].id,
            cantidad=1,
            precio_cobrado=100,
            estado_item=estado,
        )
        for i, estado in enumerate(("listo", "entregado"))
    ]
    db_session.add_all(anteriores)
    db_session.commit()
    response = como_rol("mesero").put(
        f"/pedidos/{pedido.id}/agregar-articulos",
        json={"articulos": [{"platillo_id": seed["platillos"][2].id, "cantidad": 1}]},
    )
    assert response.status_code == 200
    assert response.json()["estado"] == "pendiente"
    items = response.json()["articulos_pedido"]
    assert [item["estado_item"] for item in items] == ["listo", "entregado", "pendiente"]
    nuevo = items[-1]["id"]
    inicio = como_rol("cocina").put(f"/pedidos/{pedido.id}", json={"estado": "preparando"})
    assert inicio.status_code == 200
    result = como_rol("cocina").put(f"/pedidos/articulos/{nuevo}", json={"estado_item": "listo"})
    assert result.status_code == 200
    assert result.json()["pedido_estado"] == "listo"


def test_no_reactivar_pedido_listo_si_articulo_es_invalido(como_rol, seed, db_session):
    pedido = _crear_pedido_pendiente(db_session, seed)
    pedido.estado = "listo"
    db_session.commit()
    response = como_rol("mesero").put(
        f"/pedidos/{pedido.id}/agregar-articulos",
        json={"articulos": [{"platillo_id": 999999, "cantidad": 1}]},
    )
    assert response.status_code == 400
    db_session.refresh(pedido)
    assert pedido.estado == "listo"


def test_constraint_rechaza_fila_duplicada_a_nivel_db(db_session, seed):
    """La unicidad es real a nivel de DB, no solo un chequeo de aplicación:
    dos filas con el mismo (pedido_id, client_request_id) deben violarla."""
    pedido = _crear_pedido_pendiente(db_session, seed)
    db_session.add(
        ArticuloPedido(
            pedido_id=pedido.id,
            platillo_id=seed["platillos"][0].id,
            cantidad=1,
            precio_cobrado=100,
            client_request_id="dup:0",
        )
    )
    db_session.commit()

    db_session.add(
        ArticuloPedido(
            pedido_id=pedido.id,
            platillo_id=seed["platillos"][1].id,
            cantidad=1,
            precio_cobrado=100,
            client_request_id="dup:0",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
