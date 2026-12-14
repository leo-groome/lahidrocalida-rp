"""Protocolo de auth del WebSocket: el JWT viaja como primer frame, no en la URL.

El handshake WS es un GET HTTP; un `?token=` deja el JWT de sesión en texto
plano en los access logs del proxy (Railway). El server ahora acepta el
handshake sin credenciales y exige `{"type": "auth", "token": "<jwt>"}` como
primer mensaje.
"""

import json

import pytest
from fastapi import WebSocketDisconnect

from app.core.config import settings


def _jwt_para(usuario_id: int) -> str:
    from jose import jwt

    # `sub` como string, igual que routers/auth.py al emitir el token real.
    return jwt.encode({"sub": str(usuario_id)}, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def test_ws_sin_frame_de_auth_no_recibe_nada(client):
    """Un primer mensaje que no es auth cierra la conexión (4001)."""
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/ws/mesero") as ws:
            ws.send_text(json.dumps({"type": "ping"}))
            ws.receive_text()

    assert exc.value.code == 4001


def test_ws_token_invalido_cierra_4001(client):
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/ws/mesero") as ws:
            ws.send_text(json.dumps({"type": "auth", "token": "no-es-un-jwt"}))
            ws.receive_text()

    assert exc.value.code == 4001


def test_ws_token_valido_conecta(client, seed):
    """Token válido en el primer frame → connection_established."""
    with client.websocket_connect("/ws/mesero") as ws:
        ws.send_text(json.dumps({"type": "auth", "token": _jwt_para(seed["usuario"].id)}))
        mensaje = json.loads(ws.receive_text())

    assert mensaje["type"] == "connection_established"
    assert mensaje["data"]["client_type"] == "mesero"


def test_ws_rol_sin_modulo_no_conecta(client, seed):
    """Un mesero (sin puede_caja) no puede abrir /ws/caja: 4003."""
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/ws/caja") as ws:
            ws.send_text(json.dumps({"type": "auth", "token": _jwt_para(seed["usuario"].id)}))
            ws.receive_text()

    assert exc.value.code == 4003


def test_ws_acceso_adicional_por_flag_conecta(client, db_session, seed):
    """VAL-289: cocina con puede_caja=True sí puede abrir /ws/caja."""
    from app.models import Usuario

    usuario = Usuario(
        nombre="Cocina Con Caja",
        pin="x",
        rol="cocina",
        sucursal_id=seed["sucursal"].id,
        puede_caja=True,
    )
    db_session.add(usuario)
    db_session.commit()
    db_session.refresh(usuario)

    with client.websocket_connect("/ws/caja") as ws:
        ws.send_text(json.dumps({"type": "auth", "token": _jwt_para(usuario.id)}))
        mensaje = json.loads(ws.receive_text())

    assert mensaje["type"] == "connection_established"
    assert mensaje["data"]["client_type"] == "caja"


def test_ws_revocado_no_recibe_eventos(client, db_session, seed):
    from app.websocket_manager import websocket_manager

    user = seed["usuario"]
    with client.websocket_connect("/ws/mesero") as ws:
        ws.send_text(json.dumps({"type": "auth", "token": _jwt_para(user.id)}))
        assert json.loads(ws.receive_text())["type"] == "connection_established"
        user.puede_meseros = False
        db_session.commit()
        client.portal.call(
            websocket_manager.notify_pedido_created,
            {"id": 777, "sucursal_id": user.sucursal_id},
        )
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_text()
        assert exc.value.code == 4003
