"""Regresiones de permisos y migración del portal del personal."""

import importlib.util
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text

from app.models import Pedido, Sucursal


def test_migracion_preserva_accesos_existentes(monkeypatch):
    path = Path(__file__).parents[1] / "alembic/versions/d6e7f8a91930_portal_personal_accesos.py"
    spec = importlib.util.spec_from_file_location("portal_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(
            text("CREATE TABLE usuarios (id INTEGER PRIMARY KEY, rol TEXT NOT NULL)")
        )
        for rol in ("cocina", "mesero", "cajero", "compras"):
            connection.execute(text("INSERT INTO usuarios (rol) VALUES (:rol)"), {"rol": rol})
        monkeypatch.setattr(migration, "op", Operations(MigrationContext.configure(connection)))
        migration.upgrade()
        rows = connection.execute(
            text("SELECT rol, puede_cocina, puede_meseros, puede_caja FROM usuarios ORDER BY id")
        ).all()
        assert [tuple(row) for row in rows] == [
            ("cocina", 1, 0, 0),
            ("mesero", 0, 1, 0),
            ("cajero", 0, 0, 1),
            ("compras", 0, 0, 0),
        ]
    engine.dispose()


def test_acceso_extra_caja_no_expone_pedidos_otra_sucursal(como_rol, db_session, seed):
    otra = Sucursal(nombre="Otra")
    db_session.add(otra)
    db_session.flush()
    propios = Pedido(
        numero_display="local",
        total=10,
        estado="cuenta_solicitada",
        tipo_orden="aqui",
        sucursal_id=seed["sucursal"].id,
        usuario_id=seed["usuario"].id,
    )
    ajeno = Pedido(
        numero_display="ajeno",
        total=20,
        estado="cuenta_solicitada",
        tipo_orden="aqui",
        sucursal_id=otra.id,
        usuario_id=seed["usuario"].id,
    )
    db_session.add_all([propios, ajeno])
    db_session.commit()
    client = como_rol("mesero", puede_caja=True)
    from app.auth import KdsAuthContext, get_current_active_user, get_kds_auth_context
    from app.main import app

    app.dependency_overrides[get_kds_auth_context] = lambda: KdsAuthContext(
        usuario=app.dependency_overrides[get_current_active_user]()
    )
    response = client.get("/pedidos/pendientes-pago/lista")
    assert response.status_code == 200
    ids = {p["id"] for p in response.json()}
    assert propios.id in ids and ajeno.id not in ids
    assert client.get(f"/pedidos/{ajeno.id}").status_code == 403
