from unittest.mock import AsyncMock

import pytest

from app.websocket_manager import WebSocketManager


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
        assert "nombre_cliente" not in mensajes[canal]
        assert "precio_cobrado" not in mensajes[canal]["articulos_pedido"][0]
        assert "precio" not in mensajes[canal]["articulos_pedido"][0]["platillo"]
    assert mensajes["caja"]["total"] == 100

    manager._broadcast_to_group.reset_mock()
    await manager.notify_pedido_estado_changed(1, "pagado", pedido)
    for call in manager._broadcast_to_group.await_args_list:
        assert call.args[1]["data"]["pedido"] == {"id": 1, "estado": "pagado"}
