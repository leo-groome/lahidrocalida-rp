from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.auth import get_current_active_user, get_password_hash
from app.db.session import get_db
from app.deps import require_roles
from app.models import AccesoAnaliticas, Usuario
from app.schemas import UsuarioCreate, UsuarioResponse, UsuarioUpdate
from app.utils.timezone import get_mexico_now

router = APIRouter(prefix="/usuarios", tags=["usuarios"])


@router.post("/", response_model=UsuarioResponse, status_code=status.HTTP_201_CREATED)
def create_usuario(
    data: UsuarioCreate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    """Crear un usuario (requiere administrador)."""
    usuario = Usuario(
        nombre=data.nombre,
        rol=data.rol,
        pin=get_password_hash(data.pin),
        activo=data.activo,
        sucursal_id=data.sucursal_id,
        puede_cocina=data.puede_cocina,
        puede_meseros=data.puede_meseros,
        puede_caja=data.puede_caja,
        puede_compras=data.puede_compras,
        puede_inventario=data.puede_inventario,
        puede_lista_compras=data.puede_lista_compras,
    )
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    return usuario


@router.get("/", response_model=List[UsuarioResponse])
def list_usuarios(
    db: Session = Depends(get_db), current_user: Usuario = Depends(require_roles("administrador"))
):
    """Listar usuarios (requiere administrador)."""
    return db.query(Usuario).all()


@router.get("/me", response_model=UsuarioResponse)
def get_me(current_user: Usuario = Depends(get_current_active_user)):
    return current_user


@router.get("/{usuario_id}", response_model=UsuarioResponse)
def get_usuario(
    usuario_id: int,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    usuario = db.query(Usuario).filter(Usuario.id == usuario_id).first()
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    return usuario


@router.put("/{usuario_id}", response_model=UsuarioResponse)
def update_usuario(
    usuario_id: int,
    data: UsuarioUpdate,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    usuario = db.query(Usuario).filter(Usuario.id == usuario_id).first()
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    update_data = data.model_dump(exclude_unset=True)

    # Verificar conflicto de nombre (excluyendo el usuario actual)
    nombre = update_data.get("nombre", usuario.nombre)
    sucursal_id = update_data.get("sucursal_id", usuario.sucursal_id)
    if "nombre" in update_data or "sucursal_id" in update_data:
        existing_user = (
            db.query(Usuario)
            .filter(
                Usuario.nombre == nombre,
                Usuario.sucursal_id == sucursal_id,
                Usuario.id != usuario_id,
            )
            .first()
        )

        if existing_user:
            raise HTTPException(
                status_code=400, detail="Ya existe otro usuario con ese nombre en esta sucursal"
            )

    if "nombre" in update_data:
        usuario.nombre = update_data["nombre"]
    if "rol" in update_data:
        usuario.rol = update_data["rol"]
    if "activo" in update_data:
        usuario.activo = update_data["activo"]
    if "sucursal_id" in update_data:
        usuario.sucursal_id = update_data["sucursal_id"]
    if "puede_cocina" in update_data:
        usuario.puede_cocina = update_data["puede_cocina"]
    if "puede_meseros" in update_data:
        usuario.puede_meseros = update_data["puede_meseros"]
    if "puede_caja" in update_data:
        usuario.puede_caja = update_data["puede_caja"]
    if "puede_compras" in update_data:
        usuario.puede_compras = update_data["puede_compras"]
    if "puede_inventario" in update_data:
        usuario.puede_inventario = update_data["puede_inventario"]
    if "puede_lista_compras" in update_data:
        usuario.puede_lista_compras = update_data["puede_lista_compras"]
    if update_data.get("pin"):
        usuario.pin = get_password_hash(update_data["pin"])

    # Un permiso retirado o un autorizador modificado no debe recuperar
    # automáticamente permisos temporales si después se reactiva la cuenta.
    if {"rol", "activo", "puede_caja", "pin"}.intersection(update_data):
        db.query(AccesoAnaliticas).filter(
            or_(
                AccesoAnaliticas.usuario_id == usuario.id,
                AccesoAnaliticas.autorizador_id == usuario.id,
            ),
            AccesoAnaliticas.revocado_en.is_(None),
        ).update({AccesoAnaliticas.revocado_en: get_mexico_now()}, synchronize_session=False)
    db.commit()
    db.refresh(usuario)

    return usuario


@router.delete("/{usuario_id}")
def delete_usuario(
    usuario_id: int,
    db: Session = Depends(get_db),
    current_user: Usuario = Depends(require_roles("administrador")),
):
    # No permitir que se elimine a sí mismo
    if usuario_id == current_user.id:
        raise HTTPException(status_code=400, detail="No puedes eliminar tu propio usuario")

    usuario = db.query(Usuario).filter(Usuario.id == usuario_id).first()
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    # En lugar de eliminar, marcar como inactivo para preservar integridad
    usuario.activo = False
    db.query(AccesoAnaliticas).filter(
        or_(
            AccesoAnaliticas.usuario_id == usuario.id, AccesoAnaliticas.autorizador_id == usuario.id
        ),
        AccesoAnaliticas.revocado_en.is_(None),
    ).update({AccesoAnaliticas.revocado_en: get_mexico_now()}, synchronize_session=False)
    db.commit()

    return {"message": "Usuario desactivado correctamente"}
