"""Autorización revocable para la lectura de analíticas financieras."""

import hashlib
import secrets
from datetime import timedelta

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.auth import get_current_active_user, security
from app.db.session import get_db
from app.deps import accesos_efectivos
from app.models import AccesoAnaliticas, Usuario
from app.utils.timezone import get_mexico_now, to_mexico_aware


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def crear_acceso(db: Session, user: Usuario, admin: Usuario, sesion: str) -> str:
    if not accesos_efectivos(user).intersection({"cajero", "administrador"}):
        raise HTTPException(status_code=403, detail="Se requiere acceso a Caja")
    raw = secrets.token_urlsafe(32)
    db.add(
        AccesoAnaliticas(
            token_hash=_hash(raw),
            sesion_hash=_hash(sesion),
            usuario_id=user.id,
            autorizador_id=admin.id,
            expira_en=get_mexico_now() + timedelta(minutes=10),
        )
    )
    return raw


def verificar_acceso(
    x_analytics_token: str | None = Header(default=None),
    credentials: HTTPAuthorizationCredentials = Depends(security),
    user: Usuario = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> AccesoAnaliticas:
    if not x_analytics_token or not accesos_efectivos(user).intersection(
        {"cajero", "administrador"}
    ):
        raise HTTPException(status_code=403, detail="Autorización de analíticas requerida")
    grant = db.query(AccesoAnaliticas).filter_by(token_hash=_hash(x_analytics_token)).first()
    if (
        not grant
        or grant.usuario_id != user.id
        or grant.sesion_hash != _hash(credentials.credentials)
    ):
        raise HTTPException(status_code=403, detail="Autorización de analíticas inválida")
    admin = db.get(Usuario, grant.autorizador_id)
    if (
        grant.revocado_en
        or to_mexico_aware(grant.expira_en) <= get_mexico_now()
        or not admin
        or not admin.activo
        or admin.rol != "administrador"
    ):
        raise HTTPException(
            status_code=403, detail="Autorización de analíticas expirada o revocada"
        )
    return grant
