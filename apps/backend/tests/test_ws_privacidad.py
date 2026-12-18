from unittest.mock import AsyncMock

import pytest

from app.websocket_manager import ConnectionInfo, WebSocketManager


@pytest.mark.asyncio
async def test_eventos_filtran_datos_financieros_por_canal():
    manager = WebSocketManager()
    manager._broadcast_to_group = AsyncMock()
    pedido = {
        "id": 1,
        "sucursal_id": 2,
        "estado": "pendiente",
        "total": 100,
        "nombre_cliente": "privado",
        "metodo_pago": "tarjeta",
        "articulos_pedido": [
            {
                "id": 3,
                "cantidad": 1,
                "precio_cobrado": 100,
                "platillo": {"nombre": "Pozole", "precio": 100},
            }
        ],
    }
    await manager.notify_pedido_created(pedido)
    mensajes = {
        call.args[0]: call.args[1]["data"]["pedido"]
        for call in manager._broadcast_to_group.await_args_list
    }
    for canal in ("kds", "mesero"):
        assert "total" not in mensajes[canal]
        # nombre_cliente SÍ viaja a kds/mesero (VAL-298): necesario para
        # anunciar pedidos para llevar sin mesa; no es dato financiero.
        assert mensajes[canal]["nombre_cliente"] == "privado"
        assert "precio_cobrado" not in mensajes[canal]["articulos_pedido"][0]
        assert "precio" not in mensajes[canal]["articulos_pedido"][0]["platillo"]
    assert mensajes["caja"]["total"] == 100

    manager._broadcast_to_group.reset_mock()
    await manager.notify_pedido_estado_changed(1, "pagado", pedido)
    for call in manager._broadcast_to_group.await_args_list:
        assert call.args[1]["data"]["pedido"] == {"id": 1, "estado": "pagado"}


@pytest.mark.asyncio
async def test_impresion_se_limita_a_sucursal_y_omite_sin_sucursal():
    manager = WebSocketManager()
    primera = ConnectionInfo(AsyncMock(), 1, "cajero", 1, lambda: True)
    segunda = ConnectionInfo(AsyncMock(), 2, "cajero", 2, lambda: True)
    manager.connections["caja"].extend([primera, segunda])
    await manager.notify_print_ticket({"id": 1, "total": 50})
    primera.websocket.send_text.assert_not_awaited()
    segunda.websocket.send_text.assert_not_awaited()
    await manager.notify_print_ticket({"id": 1, "sucursal_id": 1, "total": 50})
    primera.websocket.send_text.assert_awaited_once()
    segunda.websocket.send_text.assert_not_awaited()


@pytest.mark.asyncio
async def test_cambio_articulo_no_expone_finanzas_a_kds_o_mesero():
    manager = WebSocketManager()
    manager._broadcast_to_group = AsyncMock()
    pedido = {
        "id": 1,
        "sucursal_id": 1,
        "estado": "pendiente",
        "total": 50,
        "articulos_pedido": [{"id": 3, "precio_cobrado": 50}],
    }
    await manager.notify_articulo_estado_changed(1, 3, "listo", pedido)
    for call in manager._broadcast_to_group.await_args_list:
        if call.args[0] in {"kds", "mesero"}:
            recibido = call.args[1]["data"]["pedido"]
            assert "total" not in recibido
            assert "precio_cobrado" not in recibido["articulos_pedido"][0]


def test_creacion_real_de_pedido_lleva_nombre_cliente_y_mesero_al_canal_kds(
    monkeypatch, como_rol, client, db_session, seed
):
    """Regresión VAL-298, de punta a punta: el payload que construye el
    endpoint real de creación (no un dict sintético) debe traer
    nombre_cliente/usuario_nombre con su valor real, y _pedido_operativo
    (lo que de verdad reciben los canales kds/mesero) debe conservarlos
    mientras sigue ocultando lo financiero."""
    from decimal import Decimal

    from app.models import Turno
    from app.routers import pedidos
    from app.websocket_manager import WebSocketManager

    turno = Turno(
        sucursal_id=seed["sucursal"].id,
        usuario_id=seed["usuario"].id,
        total_inicial=Decimal("500"),
        estado="abierto",
    )
    db_session.add(turno)
    db_session.commit()

    eventos = []
    monkeypatch.setattr(pedidos, "enqueue_event", lambda evento: eventos.append(evento))

    mesero_client = como_rol("mesero", id=seed["usuario"].id, nombre="Leo")
    r = mesero_client.post(
        "/pedidos/",
        json={
            "nombre_cliente": "Carla Ruiz",
            "mesa": None,
            "tipo_orden": "llevar",
            "articulos": [{"platillo_id": seed["platillos"][0].id, "cantidad": 1}],
        },
    )
    assert r.status_code == 201

    creados = [e for e in eventos if e.type == "pedido_created"]
    assert len(creados) == 1
    pedido_data = creados[0].payload["pedido_data"]
    assert pedido_data["nombre_cliente"] == "Carla Ruiz"
    assert pedido_data["usuario_nombre"] == "Leo"

    operativo = WebSocketManager._pedido_operativo(pedido_data)
    assert operativo["nombre_cliente"] == "Carla Ruiz"
    assert operativo["usuario_nombre"] == "Leo"
    assert "total" not in operativo
    assert "precio_cobrado" not in operativo["articulos_pedido"][0]


@pytest.mark.asyncio
async def test_impresion_de_final_no_difunde_datos(monkeypatch):
    from unittest.mock import Mock

    from app.routers import pedidos

    encolar = Mock()
    monkeypatch.setattr(pedidos, "enqueue_event", encolar)
    monkeypatch.setattr(
        pedidos.requests, "post", Mock(return_value=Mock(status_code=200, json=lambda: {}))
    )
    base = {"id": 1, "numero_display": "001", "sucursal_id": 2, "articulos_pedido": [], "total": 50}
    await pedidos.print_ticket_automatic({**base, "estado": "pagado"})
    encolar.assert_not_called()
    await pedidos.print_ticket_automatic({**base, "estado": "cuenta_solicitada"})
    assert encolar.call_args.args[0].payload["pedido_data"]["sucursal_id"] == 2
