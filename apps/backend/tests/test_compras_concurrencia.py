"""Regresiones con locks reales; SQLite no representa estas carreras."""

import asyncio
import io
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi import HTTPException, UploadFile
from PIL import Image
from sqlalchemy.orm import sessionmaker
from starlette.requests import Request

from app.models import ArticuloPedido, Gasto, GastoAdjunto, Pedido, Sucursal, Turno, Usuario
from app.routers.gasto_adjuntos import subir_adjunto
from app.routers.gastos import create_gasto
from app.routers.pedidos import actualizar_articulos_pedido, create_pedido, update_pedido
from app.routers.turnos import cerrar_turno
from app.schemas import (
    ActualizarArticulosPedidoRequest,
    GastoCreate,
    PedidoCreate,
    PedidoUpdate,
    TurnoCierreRequest,
)
from app.services.storage import LocalStorage


def postgres(db_engine):
    if db_engine.dialect.name != "postgresql":
        pytest.skip("Requiere TEST_DATABASE_URL PostgreSQL desechable")


def test_creacion_concurrente_no_duplica(db_engine, seed):
    postgres(db_engine)
    factory = sessionmaker(bind=db_engine)
    barrier = Barrier(2)
    payload = GastoCreate(
        client_request_id=uuid4(), tipo_gasto="directo", metodo_pago="efectivo", total_manual=100
    )

    def create():
        with factory() as db:
            user = db.get(Usuario, seed["usuario"].id)
            barrier.wait(timeout=10)
            return create_gasto(payload, db, user).id

    with ThreadPoolExecutor(max_workers=2) as pool:
        ids = list(pool.map(lambda _: create(), range(2)))
    assert ids[0] == ids[1]
    with factory() as db:
        assert db.query(Gasto).count() == 1


def test_cuota_adjuntos_es_atomica(db_engine, seed, tmp_path):
    postgres(db_engine)
    factory = sessionmaker(bind=db_engine)
    with factory() as db:
        gasto = Gasto(
            tipo_gasto="directo",
            metodo_pago="efectivo",
            subtotal=100,
            total=100,
            sucursal_id=seed["sucursal"].id,
        )
        db.add(gasto)
        db.commit()
        gasto_id = gasto.id
    output = io.BytesIO()
    Image.new("RGB", (20, 20), "red").save(output, "JPEG")
    barrier = Barrier(6)

    def upload():
        with factory() as db:
            user = db.get(Usuario, seed["usuario"].id)
            barrier.wait(timeout=10)
            try:
                asyncio.run(
                    subir_adjunto(
                        gasto_id,
                        UploadFile(io.BytesIO(output.getvalue())),
                        uuid4(),
                        db,
                        user,
                        LocalStorage(str(tmp_path)),
                    )
                )
                return 201
            except HTTPException as exc:
                db.rollback()
                return exc.status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        codes = list(pool.map(lambda _: upload(), range(6)))
    assert sorted(codes) == [201, 201, 201, 201, 201, 400]
    with factory() as db:
        assert db.query(GastoAdjunto).count() == 5


def test_cierre_concurrente_con_entrega_no_pierde_uber(db_engine, seed):
    postgres(db_engine)
    factory = sessionmaker(bind=db_engine)
    with factory() as db:
        turno = Turno(
            sucursal_id=seed["sucursal"].id,
            usuario_id=seed["usuario"].id,
            estado="abierto",
            total_inicial=Decimal("500"),
        )
        db.add(turno)
        db.flush()
        pedido = Pedido(
            numero_display="UC1",
            tipo_orden="uber_eats",
            estado="listo",
            total=250,
            sucursal_id=seed["sucursal"].id,
            usuario_id=seed["usuario"].id,
            turno_id=turno.id,
        )
        db.add(pedido)
        db.commit()
        tid, pid = turno.id, pedido.id
    barrier = Barrier(2)

    def deliver():
        with factory() as db:
            user = db.get(Usuario, seed["usuario"].id)
            user.rol = "administrador"
            barrier.wait(timeout=10)
            try:
                asyncio.run(
                    update_pedido(
                        pid,
                        PedidoUpdate(estado="entregado_repartidor"),
                        Request({"type": "http"}),
                        db,
                        user,
                    )
                )
                return 200
            except HTTPException as exc:
                db.rollback()
                return exc.status_code

    def close():
        with factory() as db:
            user = db.get(Usuario, seed["usuario"].id)
            user.rol = "administrador"
            barrier.wait(timeout=10)
            return cerrar_turno(
                tid,
                TurnoCierreRequest(
                    conteo_final={"denominaciones": [{"denominacion": 100, "cantidad": 5}]}
                ),
                db,
                user,
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(deliver)
        b = pool.submit(close)
        code = a.result(timeout=15)
        b.result(timeout=15)
    with factory() as db:
        turno = db.get(Turno, tid)
        pedido = db.get(Pedido, pid)
        assert turno.estado == "cerrado"
        if code == 200:
            assert pedido.estado == "entregado_repartidor"
            assert turno.pedidos_uber == 1 and turno.ventas_uber == 250
        else:
            assert code == 409
            assert pedido.estado == "listo"
            assert turno.pedidos_uber == 0 and turno.ventas_uber == 0


def test_actualizar_articulos_concurrente_mantiene_total_consistente(db_engine, seed):
    postgres(db_engine)
    factory = sessionmaker(bind=db_engine)
    with factory() as db:
        pedido = Pedido(
            numero_display="ED1",
            tipo_orden="aqui",
            estado="pendiente",
            total=Decimal("400"),
            sucursal_id=seed["sucursal"].id,
            usuario_id=seed["usuario"].id,
        )
        db.add(pedido)
        db.flush()
        a1 = ArticuloPedido(
            pedido_id=pedido.id,
            platillo_id=seed["platillos"][0].id,
            cantidad=2,
            precio_cobrado=Decimal("200"),
            estado_item="pendiente",
        )
        a2 = ArticuloPedido(
            pedido_id=pedido.id,
            platillo_id=seed["platillos"][1].id,
            cantidad=2,
            precio_cobrado=Decimal("200"),
            estado_item="pendiente",
        )
        db.add_all([a1, a2])
        db.commit()
        pid, a1_id, a2_id = pedido.id, a1.id, a2.id

    barrier = Barrier(2)

    def editar(articulo_id: int, nueva_cantidad: int):
        with factory() as db:
            user = db.get(Usuario, seed["usuario"].id)
            barrier.wait(timeout=10)
            asyncio.run(
                actualizar_articulos_pedido(
                    pid,
                    ActualizarArticulosPedidoRequest(
                        articulos=[{"id": articulo_id, "cantidad": nueva_cantidad}]
                    ),
                    Request({"type": "http"}),
                    db,
                    user,
                )
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(editar, a1_id, 3)
        f2 = pool.submit(editar, a2_id, 1)
        f1.result(timeout=15)
        f2.result(timeout=15)

    with factory() as db:
        pedido = db.get(Pedido, pid)
        cantidades = {a.id: (a.cantidad, a.precio_cobrado) for a in pedido.articulos_pedido}
        assert cantidades[a1_id] == (3, Decimal("300.00"))
        assert cantidades[a2_id] == (1, Decimal("100.00"))
        assert pedido.total == Decimal("400.00")


def test_creacion_pedido_concurrente_idempotente_y_aislada(db_engine, seed):
    postgres(db_engine)
    factory = sessionmaker(bind=db_engine)
    req_id = str(uuid4())
    with factory() as db:
        suc = Sucursal(nombre="Sucursal Concurrencia")
        db.add(suc)
        db.flush()
        mesero_1 = Usuario(
            nombre="Mesero Uno",
            pin="x",
            rol="mesero",
            sucursal_id=suc.id,
            activo=True,
            puede_meseros=True,
        )
        otro = Usuario(
            nombre="Otro Mesero",
            pin="y",
            rol="mesero",
            sucursal_id=suc.id,
            activo=True,
            puede_meseros=True,
        )
        db.add_all([mesero_1, otro])
        db.flush()
        turno = Turno(
            sucursal_id=suc.id,
            usuario_id=mesero_1.id,
            estado="abierto",
            total_inicial=Decimal("100"),
        )
        db.add(turno)
        db.commit()
        mesero_1_id, otro_id = mesero_1.id, otro.id

    payload = PedidoCreate(
        tipo_orden="aqui",
        mesa="5",
        client_request_id=req_id,
        articulos=[{"platillo_id": seed["platillos"][0].id, "cantidad": 1}],
    )
    barrier = Barrier(2)

    def crear_mismo_usuario():
        with factory() as db:
            user = db.get(Usuario, mesero_1_id)
            barrier.wait(timeout=10)
            return asyncio.run(create_pedido(payload, db, user)).id

    with ThreadPoolExecutor(max_workers=2) as pool:
        ids = list(pool.map(lambda _: crear_mismo_usuario(), range(2)))

    assert ids[0] == ids[1]
    with factory() as db:
        assert db.query(Pedido).filter(Pedido.client_request_id == req_id).count() == 1
        otro_user = db.get(Usuario, otro_id)
        with pytest.raises(HTTPException) as exc:
            asyncio.run(create_pedido(payload, db, otro_user))
        assert exc.value.status_code == 403
