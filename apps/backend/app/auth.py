import hashlib
import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional
from typing import Optional as _Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import (
    clear_pin_success,
    client_ip,
    enforce_pin_rate_limit,
    register_pin_failure,
)
from app.db.session import get_db
from app.models import KdsDevice, Usuario
from app.services.jornada import reconciliar_jornada
from app.utils.timezone import get_mexico_now, jornada_de, to_mexico_aware

logger = logging.getLogger(__name__)

# Configuración para hash de contraseñas
# Usamos argon2 como esquema principal (sin límite de 72 bytes),
# con compatibilidad para bcrypt_sha256/bcrypt ya almacenados
pwd_context = CryptContext(
    schemes=["argon2", "bcrypt_sha256", "bcrypt"],
    deprecated="auto",
)

# Configuración para JWT
SECRET_KEY = settings.SECRET_KEY
ALGORITHM = settings.ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES

# Esquema de autenticación
security = HTTPBearer()
security_optional = HTTPBearer(auto_error=False)  # Para endpoints públicos opcionales (KDS)


def verify_password(plain_password: str, stored_password: str) -> bool:
    """Verifica una contraseña contra un hash (argon2 / bcrypt_sha256 / bcrypt).

    Solo se acepta un hash reconocible por passlib (prefijo `$`). Cualquier otro
    valor almacenado — texto plano legado, cadena vacía, NULL — devuelve False:
    nunca se compara en claro. Verificado contra la DB de producción: 0 filas con
    PIN sin hashear, así que remover el fallback no bloquea a ningún usuario.
    """
    if not stored_password or not stored_password.startswith("$"):
        return False
    try:
        # Passlib detecta el esquema según el prefijo del hash
        return pwd_context.verify(plain_password, stored_password)
    except Exception:
        return False


def get_password_hash(password: str) -> str:
    """Genera el hash de una contraseña usando argon2 por defecto"""
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Crea un token JWT.

    Lleva `jornada` (día de jornada operativa al momento del login, ISO date)
    e `iat` — ambos usados en `_decode_token` para cortar la sesión en el
    corte de jornada (S3.2) y para revocación selectiva (S3.3), sin cron ni
    blacklist: se comparan contra el estado actual en cada request.
    """
    to_encode = data.copy()
    now = datetime.utcnow()
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update(
        {
            "exp": expire,
            "iat": now,
            "jti": secrets.token_hex(16),
            "jornada": jornada_de(get_mexico_now()).isoformat(),
        }
    )
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def authenticate_user(db: Session, user_id: str, password: str) -> Optional[Usuario]:
    """Autentica un usuario verificando ID y contraseña"""
    try:
        # Convertir el ID de string a int
        user_id_int = int(user_id)
    except ValueError:
        return None

    user = db.query(Usuario).filter(Usuario.id == user_id_int).first()
    if not user:
        return None
    if not verify_password(password, user.pin):
        return None
    return user


def _resolve_user_from_token(token: str, db: Session) -> Optional[Usuario]:
    """Decodifica el JWT y resuelve el `Usuario`, o `None` si el token no es
    válido por cualquier motivo: firma/formato, usuario inexistente, jornada
    del token distinta de la jornada actual (S3.2 — sin cron ni blacklist,
    solo comparación en vivo), o sesión revocada selectivamente vía
    `sesiones_validas_desde` (S3.3).

    Un token SIN claim `jornada` (emitido antes de S3) se trata como válido
    en cuanto a jornada — no se fuerza re-login masivo al desplegar.
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None

    usuario_id = payload.get("sub")
    if usuario_id is None:
        return None

    user = db.query(Usuario).filter(Usuario.id == usuario_id).first()
    if user is None:
        return None

    jornada_token = payload.get("jornada")
    if jornada_token is not None and jornada_token != jornada_de(get_mexico_now()).isoformat():
        return None

    iat = payload.get("iat")
    if user.sesiones_validas_desde is not None:
        if iat is None or iat < to_mexico_aware(user.sesiones_validas_desde).timestamp():
            return None

    return user


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)
) -> Usuario:
    """Obtiene el usuario actual basado en el token JWT"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="No se pudieron validar las credenciales",
        headers={"WWW-Authenticate": "Bearer"},
    )

    user = _resolve_user_from_token(credentials.credentials, db)
    if user is None:
        raise credentials_exception

    if user.sucursal_id is not None:
        reconciliar_jornada(db, user.sucursal_id)

    return user


def get_optional_current_user(
    credentials: _Optional[HTTPAuthorizationCredentials] = Depends(security_optional),
    db: Session = Depends(get_db),
) -> _Optional[Usuario]:
    """Retorna el usuario autenticado o None si no hay token (para endpoints públicos como KDS)."""
    if credentials is None:
        return None
    user = _resolve_user_from_token(credentials.credentials, db)
    return user if user and user.activo else None


# Prefijo que distingue un token de dispositivo KDS de un JWT de usuario en el
# mismo header Authorization — evita un segundo header solo para esto.
KDS_DEVICE_TOKEN_PREFIX = "kdsdev_"

# Margen para no escribir ultimo_uso_en en cada poll de 5s del KDS: una TV
# genera decenas de requests por minuto y no hace falta esa resolución.
_KDS_DEVICE_LAST_SEEN_THROTTLE = timedelta(seconds=60)


def generate_kds_device_token() -> tuple[str, str]:
    """Genera (token_en_claro, hash) para un nuevo dispositivo KDS.

    El token en claro se devuelve una sola vez al crear el dispositivo; solo
    el hash se persiste (mismo patrón que una API key, no un JWT: no expira
    por sí mismo, vive hasta que se revoca manualmente).
    """
    raw = KDS_DEVICE_TOKEN_PREFIX + secrets.token_urlsafe(32)
    return raw, hash_kds_device_token(raw)


def hash_kds_device_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _resolve_kds_device(token: str, db: Session) -> _Optional[KdsDevice]:
    """Resuelve un token de dispositivo KDS vigente, o None si es inválido/revocado."""
    device = (
        db.query(KdsDevice).filter(KdsDevice.token_hash == hash_kds_device_token(token)).first()
    )
    if device is None or device.revocado_en is not None:
        return None

    now = get_mexico_now()
    last_seen = device.ultimo_uso_en
    if last_seen is None or (now - to_mexico_aware(last_seen)) > _KDS_DEVICE_LAST_SEEN_THROTTLE:
        device.ultimo_uso_en = now
        db.commit()

    return device


@dataclass
class KdsAuthContext:
    """Identidad resuelta para un cliente del KDS: usuario humano o dispositivo.

    Ninguno de los dos, sin `credenciales_invalidas`, significa modo público
    legado (sin filtro de sucursal) — se mantiene por compatibilidad mientras
    no todas las pantallas migran a device token. Pero si SÍ se mandó un
    Authorization header y no resolvió a nada (token revocado/inválido), eso
    nunca debe degradar a "como si no hubiera credenciales": un token muerto
    terminaría viendo MÁS datos (todas las sucursales) que uno válido
    (una sola). `credenciales_invalidas` distingue ambos casos para que el
    endpoint rechace con 401 en vez de caer al modo público.
    """

    usuario: _Optional[Usuario] = None
    device: _Optional[KdsDevice] = None
    credenciales_invalidas: bool = False

    @property
    def sucursal_id(self) -> _Optional[int]:
        if self.usuario is not None:
            return self.usuario.sucursal_id
        if self.device is not None:
            return self.device.sucursal_id
        return None


def get_kds_auth_context(
    credentials: _Optional[HTTPAuthorizationCredentials] = Depends(security_optional),
    db: Session = Depends(get_db),
) -> KdsAuthContext:
    """Identidad del KDS: JWT de usuario, token de dispositivo, o ninguno."""
    if credentials is None:
        return KdsAuthContext()

    token = credentials.credentials
    if token.startswith(KDS_DEVICE_TOKEN_PREFIX):
        device = _resolve_kds_device(token, db)
        if device is None:
            return KdsAuthContext(credenciales_invalidas=True)
        return KdsAuthContext(device=device)

    user = _resolve_user_from_token(token, db)
    if user is None or not user.activo:
        return KdsAuthContext(credenciales_invalidas=True)
    return KdsAuthContext(usuario=user)


def get_current_active_user(current_user: Usuario = Depends(get_current_user)) -> Usuario:
    """Obtiene el usuario actual activo"""
    if not current_user.activo:
        raise HTTPException(status_code=400, detail="Usuario inactivo")
    return current_user


async def verificar_pin_admin(
    db: Session, pin: Optional[str], request: Request, current_user: Usuario
) -> Usuario:
    """Verifica `pin` contra el NIP de cualquier administrador activo.

    Usado para autorizar puntualmente acciones sensibles (cancelar cuenta,
    editar propina de un ticket pagado, borrar artículo, ver analíticas del
    turno) cuando no hay un cajero fijo: la sesión de caja la comparte
    cualquier mesero, así que el control real vive en este PIN, no en el rol
    de la sesión activa. Devuelve el `Usuario` admin cuyo hash hizo match
    (para auditoría de quién autorizó), o lanza 400/403/429. El PIN inválido es
    403 y NO 401: el interceptor del frontend trata todo 401 fuera de las rutas
    de credenciales como sesión expirada y cerraría la sesión del cajero.

    Rate-limitado igual que los logins: un PIN de 4 dígitos sin límite de
    intentos es fuerza-bruta trivial (10 000 combinaciones) para cualquiera
    con un JWT de mesero/cajero válido — se limita por IP y por la cuenta que
    intenta, no por el admin objetivo (ni se conoce hasta hacer match).
    """
    rl_keys = await enforce_pin_rate_limit(request, str(current_user.id))
    if not pin:
        raise HTTPException(status_code=400, detail="PIN de administrador requerido")
    admins = db.query(Usuario).filter(Usuario.rol == "administrador", Usuario.activo == True).all()
    for admin in admins:
        if verify_password(pin, admin.pin):
            await clear_pin_success(rl_keys)
            return admin
    await register_pin_failure(rl_keys)
    # Sin esto, un intento fallido de PIN no deja rastro: el rate limit lo
    # frena pero nadie se entera de que alguien lo estuvo intentando hasta
    # que el presupuesto se agota. No se loguea el PIN en sí (nunca datos de
    # autenticación en logs), solo quién lo intentó y desde dónde.
    logger.warning(
        "PIN de administrador inválido: usuario_id=%s rol=%s ip=%s",
        current_user.id,
        current_user.rol,
        client_ip(request),
    )
    raise HTTPException(status_code=403, detail="PIN de administrador inválido")
