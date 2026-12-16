import asyncio
import json
import logging
from dataclasses import dataclass

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.auth import KDS_DEVICE_TOKEN_PREFIX, _resolve_kds_device, _resolve_user_from_token
from app.db.session import get_db
from app.deps import accesos_efectivos, require_roles
from app.models import Usuario
from app.utils.timezone import get_mexico_now
from app.websocket_manager import websocket_manager

# Módulo de acceso (VAL-289, ver app/deps.py:accesos_efectivos) -> grupo de
# WebSocket al que ese módulo da derecho de conexión.
_MODULO_A_GRUPO_WS = {"cocina": "kds", "mesero": "mesero", "cajero": "caja"}


def _grupos_ws_permitidos(usuario: Usuario) -> list[str]:
    if usuario.rol == "administrador":
        return ["kds", "caja", "mesero", "admin"]
    accesos = accesos_efectivos(usuario)
    return [grupo for modulo, grupo in _MODULO_A_GRUPO_WS.items() if modulo in accesos]


logger = logging.getLogger(__name__)

router = APIRouter()

# Segundos que el server espera el mensaje `{"type": "auth", ...}` tras aceptar
# el handshake. Corto: una conexión sin autenticar consume un slot del server.
AUTH_TIMEOUT_SECONDS = 10


@dataclass
class WsIdentity:
    user_id: int
    user_role: str
    sucursal_id: int
    # Grupos (kds/caja/mesero/admin) a los que esta identidad puede
    # conectarse — ya incluye accesos adicionales por módulo (VAL-289).
    grupos_permitidos: list[str]


async def get_user_from_token(token: str, db: Session) -> Usuario:
    """Validar token JWT y obtener usuario para WebSocket"""
    user = _resolve_user_from_token(token, db)
    if not user or not user.activo:
        raise HTTPException(status_code=401, detail="Invalid authentication")
    return user


async def get_identity_from_token(token: str, client_type: str, db: Session) -> WsIdentity:
    """Resuelve JWT de usuario o token de dispositivo KDS según el prefijo.

    Un token de dispositivo solo es válido para `client_type == "kds"` — no
    tiene permisos de escritura, así que no aplica a `/ws/caja` ni `/ws/mesero`.
    user_id negativo (-device.id) evita colisión con ids reales de usuario en
    los logs/stats del manager; no se usa como FK en ningún lado.
    """
    if token.startswith(KDS_DEVICE_TOKEN_PREFIX):
        if client_type != "kds":
            raise HTTPException(status_code=401, detail="Device token no válido para este canal")
        device = _resolve_kds_device(token, db)
        if device is None:
            raise HTTPException(status_code=401, detail="Device token inválido o revocado")
        return WsIdentity(
            user_id=-device.id,
            user_role="kds_device",
            sucursal_id=device.sucursal_id,
            grupos_permitidos=["kds"],
        )

    user = await get_user_from_token(token, db)
    return WsIdentity(
        user_id=user.id,
        user_role=user.rol,
        sucursal_id=user.sucursal_id,
        grupos_permitidos=_grupos_ws_permitidos(user),
    )


async def _safe_close(websocket: WebSocket, code: int, reason: str) -> None:
    """Cerrar sin propagar: el peer puede haberse ido ya (cierre durante auth)."""
    try:
        await websocket.close(code=code, reason=reason)
    except Exception:  # noqa: BLE001 - cerrar es best-effort
        pass


async def _receive_auth_token(websocket: WebSocket) -> str:
    """Esperar el primer mensaje de la conexión y extraer el JWT.

    Protocolo: el cliente NO manda el token en la URL (el query string del
    handshake queda en texto plano en los access logs del proxy). Conecta sin
    credenciales y manda como primer frame:

        {"type": "auth", "token": "<jwt>"}

    Errores → HTTPException 401, que el caller traduce a close(4001).
    """
    try:
        raw = await asyncio.wait_for(websocket.receive_text(), timeout=AUTH_TIMEOUT_SECONDS)
    except asyncio.TimeoutError:
        raise HTTPException(status_code=401, detail="Auth timeout")
    except WebSocketDisconnect:
        raise HTTPException(status_code=401, detail="Disconnected before auth")

    try:
        message = json.loads(raw)
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid auth message")

    if not isinstance(message, dict) or message.get("type") != "auth":
        raise HTTPException(status_code=401, detail="Expected auth message")

    token = message.get("token")
    if not token or not isinstance(token, str):
        raise HTTPException(status_code=401, detail="Missing token")

    return token


@router.websocket("/ws/{client_type}")
async def websocket_endpoint(websocket: WebSocket, client_type: str, db: Session = Depends(get_db)):
    """
    Endpoint principal de WebSocket para diferentes tipos de clientes

    Args:
        client_type: Tipo de cliente (kds, caja, mesero)

    Autenticación: primer mensaje `{"type": "auth", "token": "<jwt>"}` dentro de
    AUTH_TIMEOUT_SECONDS. Token inválido/ausente/tardío → close(4001).
    """

    # Validar que el client_type es válido
    valid_client_types = ["kds", "caja", "mesero"]
    if client_type not in valid_client_types:
        await websocket.close(code=4000, reason="Invalid client type")
        return

    try:
        # Aceptar el handshake para poder recibir el frame de auth. La conexión
        # no queda registrada en el manager hasta que el token valida.
        await websocket.accept()

        token = await _receive_auth_token(websocket)

        # Autenticar usuario o dispositivo KDS
        identity = await get_identity_from_token(token, client_type, db)

        # Se consulta nuevamente la BD antes de cada evento, incluso si la
        # revocación ocurrió en otro proceso del servidor.
        def authorized() -> bool:
            with Session(bind=db.get_bind()) as check_db:
                if identity.user_role == "kds_device":
                    device = _resolve_kds_device(token, check_db)
                    return bool(
                        device
                        and -device.id == identity.user_id
                        and device.sucursal_id == identity.sucursal_id
                    )
                user = _resolve_user_from_token(token, check_db)
                return bool(
                    user
                    and user.activo
                    and user.sucursal_id == identity.sucursal_id
                    and client_type in _grupos_ws_permitidos(user)
                )

        # Intentar conectar al WebSocket
        connection_success = await websocket_manager.connect(
            websocket=websocket,
            client_type=client_type,
            user_id=identity.user_id,
            user_role=identity.user_role,
            sucursal_id=identity.sucursal_id,
            allowed_groups=identity.grupos_permitidos,
            authorized=authorized,
        )

        if not connection_success:
            return

        try:
            # Mantener la conexión abierta y manejar mensajes entrantes
            while True:
                # Recibir mensajes del cliente (principalmente para heartbeat)
                data = await websocket.receive_text()

                # Revalidar también conexiones silenciosas que solo envían ping.
                try:
                    permitted = await run_in_threadpool(authorized)
                except Exception:
                    logger.exception("No se pudo verificar el acceso WebSocket")
                    await websocket.close(code=1011, reason="Error temporal de verificación")
                    break
                if not permitted:
                    await websocket.close(code=4003, reason="Acceso revocado")
                    break

                # Procesar mensajes especiales
                try:
                    message = json.loads(data) if data else {}

                    if message.get("type") == "ping":
                        # Responder a ping con pong
                        pong_response = {"type": "pong", "timestamp": get_mexico_now().isoformat()}
                        await websocket.send_text(json.dumps(pong_response))

                        # Actualizar último ping en el manager (zombie cleanup)
                        websocket_manager.update_last_ping(websocket)

                    elif message.get("type") == "ack":
                        message_id = message.get("message_id")
                        if isinstance(message_id, str):
                            websocket_manager.ack_message(websocket, message_id)

                except Exception as e:
                    logger.warning(f"Error processing message from client: {e}")
                    # No cerrar la conexión por errores de mensajes no críticos
                    continue

        except WebSocketDisconnect:
            logger.info(f"Client disconnected: user={identity.user_id}, type={client_type}")

        except Exception as e:
            logger.error(f"Unexpected error in WebSocket connection: {e}")

    except HTTPException as e:
        # Error de autenticación
        await _safe_close(websocket, code=4001, reason=e.detail)

    except Exception as e:
        # Error inesperado
        logger.error(f"Unexpected error in websocket endpoint: {e}")
        await _safe_close(websocket, code=4002, reason="Internal server error")

    finally:
        # Limpiar la conexión del manager
        await websocket_manager.disconnect(websocket)


@router.get("/ws/stats", dependencies=[Depends(require_roles("administrador"))])
async def get_websocket_stats():
    """
    Endpoint para obtener estadísticas de conexiones WebSocket activas
    Útil para monitoreo y debugging. Solo administrador: expone conteo de
    sesiones activas por sucursal/rol.
    """
    return {
        "status": "active",
        "connections": websocket_manager.get_connection_stats(),
        "timestamp": get_mexico_now().isoformat(),
    }
