from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import generate_kds_device_token
from app.db.session import get_db
from app.deps import require_roles
from app.models import KdsDevice, Usuario
from app.schemas import KdsDeviceCreate, KdsDeviceCreateResponse, KdsDeviceResponse
from app.utils.timezone import get_mexico_now

router = APIRouter(prefix="/admin/kds-devices", tags=["kds-devices"])


@router.get("", response_model=list[KdsDeviceResponse])
def list_kds_devices(
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    return db.query(KdsDevice).order_by(KdsDevice.sucursal_id, KdsDevice.creado_en).all()


@router.post("", response_model=KdsDeviceCreateResponse)
def create_kds_device(
    data: KdsDeviceCreate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    """Crea un dispositivo KDS y devuelve el token en claro — única vez que se muestra."""
    raw_token, token_hash = generate_kds_device_token()
    device = KdsDevice(
        nombre=data.nombre,
        sucursal_id=data.sucursal_id,
        token_hash=token_hash,
        creado_por_id=current_user.id,
    )
    db.add(device)
    db.commit()
    db.refresh(device)
    return KdsDeviceCreateResponse(
        **KdsDeviceResponse.model_validate(device).model_dump(), token=raw_token
    )


@router.post("/{device_id}/revocar", response_model=KdsDeviceResponse)
def revocar_kds_device(
    device_id: int,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    device = db.query(KdsDevice).filter(KdsDevice.id == device_id).first()
    if device is None:
        raise HTTPException(status_code=404, detail="Dispositivo no encontrado")
    if device.revocado_en is None:
        device.revocado_en = get_mexico_now()
        db.commit()
        db.refresh(device)
    return device


@router.post("/{device_id}/regenerar", response_model=KdsDeviceCreateResponse)
def regenerar_kds_device_token(
    device_id: int,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    """Invalida el token actual del dispositivo y emite uno nuevo (misma fila, sin recrear el dispositivo)."""
    device = db.query(KdsDevice).filter(KdsDevice.id == device_id).first()
    if device is None:
        raise HTTPException(status_code=404, detail="Dispositivo no encontrado")

    raw_token, token_hash = generate_kds_device_token()
    device.token_hash = token_hash
    device.revocado_en = None
    db.commit()
    db.refresh(device)
    return KdsDeviceCreateResponse(
        **KdsDeviceResponse.model_validate(device).model_dump(), token=raw_token
    )
