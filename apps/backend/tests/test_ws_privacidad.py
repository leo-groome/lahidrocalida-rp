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
