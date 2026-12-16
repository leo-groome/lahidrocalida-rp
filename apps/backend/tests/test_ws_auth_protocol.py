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


def test_ws_rechaza_jornada_anterior_al_conectar(client, seed):
    from jose import jwt

    token = jwt.encode(
        {"sub": str(seed["usuario"].id), "jornada": "2000-01-01"},
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/ws/mesero") as ws:
            ws.send_text(json.dumps({"type": "auth", "token": token}))
            ws.receive_text()
    assert exc.value.code == 4001


def test_ws_cierra_sesion_revocada_ya_conectada(client, db_session, seed):
    from datetime import timedelta

    from app.auth import create_access_token
    from app.utils.timezone import get_mexico_now

    user = seed["usuario"]
    token = create_access_token({"sub": str(user.id)})
    with client.websocket_connect("/ws/mesero") as ws:
        ws.send_text(json.dumps({"type": "auth", "token": token}))
        assert json.loads(ws.receive_text())["type"] == "connection_established"
        user.sesiones_validas_desde = get_mexico_now() + timedelta(seconds=5)
        db_session.commit()
        ws.send_text(json.dumps({"type": "ping"}))
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_text()
        assert exc.value.code == 4003


def test_ws_cierra_dispositivo_kds_revocado(client, db_session, seed):
    from app.auth import KDS_DEVICE_TOKEN_PREFIX, hash_kds_device_token
    from app.models import KdsDevice
    from app.utils.timezone import get_mexico_now

    token = KDS_DEVICE_TOKEN_PREFIX + "test-token"
    device = KdsDevice(
        nombre="Pantalla", sucursal_id=seed["sucursal"].id, token_hash=hash_kds_device_token(token)
    )
    db_session.add(device)
    db_session.commit()
    with client.websocket_connect("/ws/kds") as ws:
        ws.send_text(json.dumps({"type": "auth", "token": token}))
        assert json.loads(ws.receive_text())["type"] == "connection_established"
        device.revocado_en = get_mexico_now()
        db_session.commit()
        ws.send_text(json.dumps({"type": "ping"}))
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_text()
        assert exc.value.code == 4003


def test_ws_cierra_cuando_expira_token_ya_conectado(client, seed):
    import time

    from jose import jwt

    token = jwt.encode(
        {"sub": str(seed["usuario"].id), "exp": int(time.time()) + 2},
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    with client.websocket_connect("/ws/mesero") as ws:
        ws.send_text(json.dumps({"type": "auth", "token": token}))
        assert json.loads(ws.receive_text())["type"] == "connection_established"
        time.sleep(3.2)
        ws.send_text(json.dumps({"type": "ping"}))
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_text()
        assert exc.value.code == 4003


def test_ws_error_temporal_ping_reconecta_sin_revocar(client, seed, monkeypatch):
    from app import websocket_routes

    original = websocket_routes._resolve_user_from_token
    fallar = False

    def resolver(token, db):
        if fallar:
            raise RuntimeError("BD temporalmente inaccesible")
        return original(token, db)

    monkeypatch.setattr(websocket_routes, "_resolve_user_from_token", resolver)
    token = _jwt_para(seed["usuario"].id)
    with client.websocket_connect("/ws/mesero") as ws:
        ws.send_json({"type": "auth", "token": token})
        assert ws.receive_json()["type"] == "connection_established"
        fallar = True
        ws.send_json({"type": "ping"})
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_text()
        assert exc.value.code == 1011
    fallar = False
    with client.websocket_connect("/ws/mesero") as ws:
        ws.send_json({"type": "auth", "token": token})
        assert ws.receive_json()["type"] == "connection_established"


def test_ws_error_temporal_broadcast_cierra_socket(client, seed, monkeypatch):
    from app import websocket_routes
    from app.websocket_manager import websocket_manager

    original = websocket_routes._resolve_user_from_token
    fallar = False

    def resolver(token, db):
        if fallar:
            raise RuntimeError("BD temporalmente inaccesible")
        return original(token, db)

    monkeypatch.setattr(websocket_routes, "_resolve_user_from_token", resolver)
    with client.websocket_connect("/ws/mesero") as ws:
        ws.send_json({"type": "auth", "token": _jwt_para(seed["usuario"].id)})
        assert ws.receive_json()["type"] == "connection_established"
        fallar = True
        client.portal.call(
            websocket_manager.notify_pedido_created,
            {"id": 1, "sucursal_id": seed["usuario"].sucursal_id},
        )
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_text()
        assert exc.value.code == 1011
