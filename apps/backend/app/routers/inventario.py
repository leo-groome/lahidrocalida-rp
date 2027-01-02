"""Conteos físicos y preparación de compras; no calcula stock automático."""

from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps import require_roles
from app.models import (
    Articulo,
    InventarioArticulo,
    InventarioCategoria,
    InventarioConteo,
    InventarioInicioSolicitud,
    InventarioLectura,
    InventarioListaCompra,
    Proveedor,
    Sucursal,
    Usuario,
)

router = APIRouter(prefix="/inventario", tags=["inventario"])
# Categorías/artículos y el flujo de conteo (iniciar, registrar, cerrar):
# módulo "inventario".
lector = require_roles("administrador", "inventario")
escritor = require_roles("administrador", "inventario")
# Ver los conteos ya hechos (lo que usa la lista de compra) no requiere poder
# contar: también lo puede leer quien solo tiene el módulo "lista_compras".
lector_conteos = require_roles("administrador", "inventario", "lista_compras")
admin = require_roles("administrador")


class Configuracion(BaseModel):
    nombre: str = Field(min_length=1, max_length=150)
    alias: str | None = Field(default=None, max_length=150)
    articulo_id: int | None = None
    categoria_id: int
    unidad: str = Field(min_length=1, max_length=20)
    minimo: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=3)
    objetivo: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=3)
    proveedor_id: int | None = None
    activo: bool = True

    @model_validator(mode="after")
    def validar(self):
        self.nombre = self.nombre.strip()
        self.unidad = self.unidad.strip()
        if not self.nombre or not self.unidad:
            raise ValueError("Nombre y unidad son obligatorios")
        if self.minimo is not None and self.objetivo is not None and self.objetivo < self.minimo:
            raise ValueError("El objetivo no puede ser menor al mínimo")
        return self


class NuevaSesion(BaseModel):
    client_request_id: UUID


class Lectura(BaseModel):
    client_request_id: UUID
    articulo_id: int
    cantidad: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=3)
    estado: Literal["suficiente", "pedir", "urgente"] | None = None

    @model_validator(mode="after")
    def validar(self):
        if (self.cantidad is None) == (self.estado is None):
            raise ValueError("Indica cantidad o estado visual")
        return self


DUPLICADO = "Ya existe un artículo con ese nombre o vinculado a ese artículo de compras"


def sucursal(user):
    if not user.sucursal_id:
        raise HTTPException(403, "Usuario sin sucursal")
    return user.sucursal_id


def registro(a):
    return {
        k: getattr(a, k)
        for k in (
            "id",
            "nombre",
            "alias",
            "articulo_id",
            "categoria_id",
            "unidad",
            "minimo",
            "objetivo",
            "proveedor_id",
            "activo",
        )
    }


def validar_referencias(data, db, sid):
    if not db.query(InventarioCategoria).filter_by(id=data.categoria_id, sucursal_id=sid).first():
        raise HTTPException(422, "Categoría inexistente")
    if data.articulo_id and not db.get(Articulo, data.articulo_id):
        raise HTTPException(422, "Artículo de compras inexistente")
    if (
        data.proveedor_id
        and not db.query(Proveedor).filter_by(id=data.proveedor_id, sucursal_id=sid).first()
    ):
        raise HTTPException(422, "Proveedor inexistente en esta sucursal")


class Categoria(BaseModel):
    nombre: str = Field(min_length=1, max_length=80)

    @model_validator(mode="after")
    def validar(self):
        self.nombre = self.nombre.strip()
        if not self.nombre:
            raise ValueError("El nombre es obligatorio")
        return self


def buscar_categoria(db, sid, categoria_id):
    c = db.query(InventarioCategoria).filter_by(id=categoria_id, sucursal_id=sid).first()
    if not c:
        raise HTTPException(404, "Categoría no encontrada")
    return c


def guardar_categoria(db, c):
    duplicada = db.query(InventarioCategoria.id).filter(
        InventarioCategoria.sucursal_id == c.sucursal_id,
        func.lower(InventarioCategoria.nombre) == c.nombre.lower(),
    )
    if c.id:
        duplicada = duplicada.filter(InventarioCategoria.id != c.id)
    with db.no_autoflush:
        if duplicada.first():
            raise HTTPException(409, "La categoría ya existe")
    db.add(c)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "La categoría ya existe") from None
    return {"id": c.id, "nombre": c.nombre}


@router.get("/categorias")
def categorias(db: Session = Depends(get_db), user: Usuario = Depends(lector)):
    return [
        {"id": c.id, "nombre": c.nombre}
        for c in db.query(InventarioCategoria)
        .filter_by(sucursal_id=sucursal(user))
        .order_by(func.lower(InventarioCategoria.nombre))
    ]


@router.post("/categorias", status_code=201)
def crear_categoria(data: Categoria, db: Session = Depends(get_db), user: Usuario = Depends(admin)):
    return guardar_categoria(
        db, InventarioCategoria(sucursal_id=sucursal(user), nombre=data.nombre)
    )


@router.put("/categorias/{categoria_id}")
def editar_categoria(
    categoria_id: int,
    data: Categoria,
    db: Session = Depends(get_db),
    user: Usuario = Depends(admin),
):
    c = buscar_categoria(db, sucursal(user), categoria_id)
    c.nombre = data.nombre
    return guardar_categoria(db, c)


@router.delete("/categorias/{categoria_id}", status_code=204)
def borrar_categoria(
    categoria_id: int, db: Session = Depends(get_db), user: Usuario = Depends(admin)
):
    c = buscar_categoria(db, sucursal(user), categoria_id)
    if db.query(InventarioArticulo.id).filter_by(categoria_id=c.id).first():
        raise HTTPException(409, "La categoría tiene artículos; muévelos primero")
    db.delete(c)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "La categoría tiene artículos; muévelos primero") from None


@router.get("/articulos")
def articulos(db: Session = Depends(get_db), user: Usuario = Depends(lector)):
    return [
        registro(a)
        for a in db.query(InventarioArticulo)
        .filter_by(sucursal_id=sucursal(user))
        .order_by(InventarioArticulo.nombre)
        .all()
    ]


@router.post("/articulos", status_code=201)
def crear_articulo(
    data: Configuracion, db: Session = Depends(get_db), user: Usuario = Depends(admin)
):
    sid = sucursal(user)
    validar_referencias(data, db, sid)
    a = InventarioArticulo(sucursal_id=sid, **data.model_dump())
    db.add(a)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, DUPLICADO) from None
    db.refresh(a)
    return registro(a)


@router.put("/articulos/{item_id}")
def editar_articulo(
    item_id: int, data: Configuracion, db: Session = Depends(get_db), user: Usuario = Depends(admin)
):
    sid = sucursal(user)
    a = db.query(InventarioArticulo).filter_by(id=item_id, sucursal_id=sid).first()
    if not a:
        raise HTTPException(404, "Artículo no encontrado")
    validar_referencias(data, db, sid)
    if (
        a.unidad != data.unidad
        and db.query(InventarioLectura.id).filter_by(inventario_articulo_id=a.id).first()
    ):
        raise HTTPException(409, "No se puede cambiar la unidad de un artículo con conteos")
    for key, value in data.model_dump().items():
        setattr(a, key, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, DUPLICADO) from None
    return registro(a)


@router.post("/conteos")
def iniciar(data: NuevaSesion, db: Session = Depends(get_db), user: Usuario = Depends(escritor)):
    sid = sucursal(user)
    db.query(Sucursal).filter_by(id=sid).with_for_update().one()
    key = str(data.client_request_id)
    solicitud = (
        db.query(InventarioInicioSolicitud)
        .filter_by(sucursal_id=sid, client_request_id=key)
        .first()
    )
    if solicitud:
        if solicitud.usuario_id != user.id:
            raise HTTPException(409, "Identificador ya utilizado")
        c = buscar_conteo(db, sid, solicitud.conteo_id)
        return {"id": c.id, "cerrado": c.cerrado, "fecha": c.fecha}
    c = db.query(InventarioConteo).filter_by(sucursal_id=sid, client_request_id=key).first()
    if c and c.usuario_id != user.id:
        raise HTTPException(409, "Identificador ya utilizado")
    if not c:
        c = (
            db.query(InventarioConteo)
            .filter_by(sucursal_id=sid, cerrado=False)
            .order_by(InventarioConteo.id.desc())
            .first()
        )
        if not c:
            c = InventarioConteo(sucursal_id=sid, usuario_id=user.id, client_request_id=key)
            db.add(c)
            db.flush()
    db.add(
        InventarioInicioSolicitud(
            sucursal_id=sid, usuario_id=user.id, conteo_id=c.id, client_request_id=key
        )
    )
    db.commit()
    return {"id": c.id, "cerrado": c.cerrado, "fecha": c.fecha}


def buscar_conteo(db, sid, conteo_id, bloquear=False):
    q = db.query(InventarioConteo).filter_by(id=conteo_id, sucursal_id=sid)
    c = (q.with_for_update() if bloquear else q).first()
    if not c:
        raise HTTPException(404, "Conteo no encontrado")
    return c


@router.get("/conteos")
def conteos(db: Session = Depends(get_db), user: Usuario = Depends(lector_conteos)):
    return [
        {"id": c.id, "fecha": c.fecha, "cerrado": c.cerrado, "usuario_id": c.usuario_id}
        for c in db.query(InventarioConteo)
        .filter_by(sucursal_id=sucursal(user))
        .order_by(InventarioConteo.id.desc())
        .limit(100)
    ]


@router.get("/lista-compra")
def lista_compra(db: Session = Depends(get_db), user: Usuario = Depends(lector_conteos)):
    sid = sucursal(user)
    lista = (
        db.query(InventarioListaCompra)
        .filter_by(sucursal_id=sid)
        .order_by(InventarioListaCompra.id.desc())
        .first()
    )
    if lista:
        return {"fecha": lista.fecha, "articulos": lista.articulos, "historica": False}
    # Los conteos antiguos no tienen instantánea: conservar su consulta indicando la limitación.
    anterior = (
        db.query(InventarioConteo)
        .filter_by(sucursal_id=sid, cerrado=True)
        .order_by(InventarioConteo.id.desc())
        .first()
    )
    if not anterior:
        return None
    datos = detalle(anterior.id, db, user)
    return {
        "fecha": anterior.fecha,
        "articulos": preparar_lista(datos["articulos"], db, sid),
        "historica": True,
    }


def preparar_lista(articulos, db, sid):
    proveedores = {p.id: p.nombre for p in db.query(Proveedor).filter_by(sucursal_id=sid)}
    return [
        {
            "id": a["id"],
            "nombre": a["nombre"],
            "unidad": a["unidad"],
            "proveedor": proveedores.get(a["proveedor_id"], "Proveedor sin definir"),
            "lectura": {
                "cantidad": str(a["lectura"]["cantidad"])
                if a["lectura"]["cantidad"] is not None
                else None,
                "estado": a["lectura"]["estado"],
            },
            "situacion": a["situacion"],
            "cantidad_sugerida": str(a["cantidad_sugerida"])
            if a["cantidad_sugerida"] is not None
            else None,
        }
        for a in articulos
        if a["situacion"] in ("pedir", "urgente")
    ]


@router.get("/conteos/{conteo_id}")
def detalle(conteo_id: int, db: Session = Depends(get_db), user: Usuario = Depends(lector_conteos)):
    sid = sucursal(user)
    c = buscar_conteo(db, sid, conteo_id)
    lecturas = (
        db.query(InventarioLectura).filter_by(conteo_id=c.id).order_by(InventarioLectura.id).all()
    )
    ultimas = {lectura_actual.inventario_articulo_id: lectura_actual for lectura_actual in lecturas}
    items = (
        db.query(InventarioArticulo)
        .filter_by(sucursal_id=sid, activo=True)
        .order_by(InventarioArticulo.nombre)
        .all()
    )
    lista_actual = (
        db.query(InventarioListaCompra.id).filter_by(sucursal_id=sid, conteo_id=c.id).scalar()
    )
    consulta_anterior = db.query(InventarioListaCompra.conteo_id).filter(
        InventarioListaCompra.sucursal_id == sid, InventarioListaCompra.conteo_id != c.id
    )
    if lista_actual is not None:
        consulta_anterior = consulta_anterior.filter(InventarioListaCompra.id < lista_actual)
    elif c.cerrado:
        consulta_anterior = consulta_anterior.filter(InventarioListaCompra.id < 0)
    conteo_anterior = consulta_anterior.order_by(InventarioListaCompra.id.desc()).limit(1).scalar()
    if conteo_anterior is None:
        conteo_anterior = (
            db.query(InventarioConteo.id)
            .filter(
                InventarioConteo.sucursal_id == sid,
                InventarioConteo.cerrado.is_(True),
                InventarioConteo.id < c.id,
                ~InventarioConteo.id.in_(
                    db.query(InventarioListaCompra.conteo_id).filter_by(sucursal_id=sid)
                ),
            )
            .order_by(InventarioConteo.id.desc())
            .limit(1)
            .scalar()
        )
    anteriores_ids = (
        db.query(func.max(InventarioLectura.id))
        .filter(InventarioLectura.conteo_id == conteo_anterior)
        .group_by(InventarioLectura.inventario_articulo_id)
    )
    anteriores = {
        lectura.inventario_articulo_id: lectura
        for lectura in db.query(InventarioLectura).filter(InventarioLectura.id.in_(anteriores_ids))
    }
    resultado = []
    for a in items:
        lectura_actual = ultimas.get(a.id)
        estado = None if lectura_actual is None else lectura_actual.estado
        if lectura_actual and lectura_actual.cantidad is not None and a.minimo is not None:
            estado = "pedir" if lectura_actual.cantidad <= a.minimo else "suficiente"
        cantidad_sugerida = (
            max(Decimal(0), a.objetivo - lectura_actual.cantidad)
            if lectura_actual
            and lectura_actual.cantidad is not None
            and a.objetivo is not None
            and estado == "pedir"
            else None
        )
        resultado.append(
            {
                **registro(a),
                "lectura": None
                if not lectura_actual
                else {
                    "id": lectura_actual.id,
                    "cantidad": lectura_actual.cantidad,
                    "estado": lectura_actual.estado,
                    "fecha": lectura_actual.fecha,
                    "usuario_id": lectura_actual.usuario_id,
                },
                "lectura_anterior": None
                if a.id not in anteriores
                else {
                    "cantidad": anteriores[a.id].cantidad,
                    "estado": anteriores[a.id].estado,
                    "fecha": anteriores[a.id].fecha,
                    "unidad": anteriores[a.id].unidad,
                },
                "situacion": estado,
                "cantidad_sugerida": cantidad_sugerida,
            }
        )
    return {"id": c.id, "cerrado": c.cerrado, "fecha": c.fecha, "articulos": resultado}


@router.post("/conteos/{conteo_id}/lecturas")
def registrar(
    conteo_id: int, data: Lectura, db: Session = Depends(get_db), user: Usuario = Depends(escritor)
):
    sid = sucursal(user)
    c = buscar_conteo(db, sid, conteo_id, bloquear=True)
    key = str(data.client_request_id)
    anterior = db.query(InventarioLectura).filter_by(conteo_id=c.id, client_request_id=key).first()
    if anterior:
        if (
            anterior.inventario_articulo_id != data.articulo_id
            or anterior.cantidad != data.cantidad
            or anterior.estado != data.estado
            or anterior.usuario_id != user.id
        ):
            raise HTTPException(409, "Identificador ya utilizado con otra lectura")
        return {"id": anterior.id}
    if c.cerrado:
        raise HTTPException(409, "Conteo cerrado")
    a = (
        db.query(InventarioArticulo)
        .filter_by(id=data.articulo_id, sucursal_id=sid, activo=True)
        .first()
    )
    if not a:
        raise HTTPException(404, "Artículo no encontrado")
    lectura = InventarioLectura(
        conteo_id=c.id,
        inventario_articulo_id=a.id,
        usuario_id=user.id,
        client_request_id=key,
        cantidad=data.cantidad,
        estado=data.estado,
        unidad=a.unidad,
    )
    db.add(lectura)
    db.commit()
    return {"id": lectura.id}


@router.post("/conteos/{conteo_id}/cerrar")
def cerrar(conteo_id: int, db: Session = Depends(get_db), user: Usuario = Depends(escritor)):
    sid = sucursal(user)
    db.query(Sucursal).filter_by(id=sid).with_for_update().one()
    c = buscar_conteo(db, sid, conteo_id, bloquear=True)
    if c.cerrado:
        return {"id": c.id, "cerrado": True}
    datos = detalle(conteo_id, db, user)
    db.add(
        InventarioListaCompra(
            sucursal_id=sid, conteo_id=c.id, articulos=preparar_lista(datos["articulos"], db, sid)
        )
    )
    c.cerrado = True
    db.commit()
    return {"id": c.id, "cerrado": True}
