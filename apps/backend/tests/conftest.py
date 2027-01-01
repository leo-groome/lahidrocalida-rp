# DATABASE_URL debe apuntar a una DB de test ANTES de cualquier import de
# app.*: app/db/session.py crea el engine al importar y app/main.py corre
# create_all(bind=engine) — sin esto los tests pegarían a Neon.
# TEST_DATABASE_URL permite correr la suite contra un Postgres local
# (docker run postgres) para validar dialecto; default: SQLite in-memory.
#
# Por qué TestClient (sync) y no httpx.AsyncClient, pese a que el estándar del
# proyecto es AsyncClient: los endpoints son `async def` pero hacen I/O de DB
# con SQLAlchemy **sync** (psycopg2). Starlette ya ejecuta ese código en el
# threadpool y TestClient lo ejerce por el mismo camino que producción.
# AsyncClient+ASGITransport no cambiaría lo que se ejerce; solo añadiría
# `await` a cada llamada y una capa de anyio. La migración se hace cuando la
# capa de datos pase a AsyncSession/asyncpg (deviation conocida, no aquí):
# en ese momento sí cambia el modelo de ejecución y el test client debe seguir.
import os

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL", "sqlite://")
os.environ["DATABASE_URL"] = TEST_DB_URL

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, event  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.auth import (  # noqa: E402
    KdsAuthContext,
    get_current_active_user,
    get_kds_auth_context,
    get_optional_current_user,
    get_password_hash,
)
from app.core import cache as cache_module  # noqa: E402
from app.core.rate_limit import login_limiter  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    ArticuloPedido,
    Base,
    Pedido,
    Platillo,
    Sucursal,
    Usuario,
    get_local_datetime,
)


@pytest.fixture(autouse=True)
async def reset_login_limiter():
    """El limiter de login es estado de proceso: sin resetear, los fallos de un
    test gastarían el presupuesto de los siguientes (todos comparten la IP
    `testclient`) y la suite fallaría según el orden de ejecución."""
    await login_limiter.reset()
    yield
    await login_limiter.reset()


@pytest.fixture()
def db_engine():
    if TEST_DB_URL.startswith("sqlite"):
        engine = create_engine(
            TEST_DB_URL,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    else:
        engine = create_engine(TEST_DB_URL)
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    if not TEST_DB_URL.startswith("sqlite"):
        Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture()
def db_session(db_engine):
    Session = sessionmaker(bind=db_engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture()
def query_counter(db_engine):
    """Cuenta queries ejecutadas contra el engine de test."""
    count = {"n": 0}

    def _count(conn, cursor, statement, parameters, context, executemany):
        count["n"] += 1

    event.listen(db_engine, "before_cursor_execute", _count)
    yield count
    event.remove(db_engine, "before_cursor_execute", _count)


@pytest.fixture()
def seed(db_session):
    """Sucursal + usuario + 5 platillos + 20 pedidos con 3 artículos c/u."""
    sucursal = Sucursal(nombre="Centro")
    db_session.add(sucursal)
    db_session.flush()

    usuario = Usuario(
        nombre="Leo",
        pin="x",
        rol="mesero",
        sucursal_id=sucursal.id,
        activo=True,
        puede_meseros=True,
    )
    db_session.add(usuario)
    db_session.flush()

    platillos = [
        Platillo(nombre=f"P{i}", precio=100, categoria="c", estado="disponible", kds_name=f"P{i}")
        for i in range(5)
    ]
    db_session.add_all(platillos)
    db_session.flush()

    for n in range(20):
        pedido = Pedido(
            numero_display=f"A{n}",
            total=100,
            estado="pendiente",
            tipo_orden="aqui",
            sucursal_id=sucursal.id,
            usuario_id=usuario.id,
            # get_local_datetime() (hora de México), NO datetime.now(utc):
            # los endpoints filtran por "el día de hoy" en MEXICO_TZ. Con UTC
            # la suite pasaba en la mañana y fallaba después de las ~18:00
            # local, cuando el "ahora" en UTC ya cae en el día siguiente.
            fecha_creacion=get_local_datetime(),
        )
        db_session.add(pedido)
        db_session.flush()
        for a in range(3):
            db_session.add(
                ArticuloPedido(
                    pedido_id=pedido.id,
                    platillo_id=platillos[a].id,
                    cantidad=1,
                    precio_cobrado=100,
                )
            )
    db_session.commit()
    return {"sucursal": sucursal, "usuario": usuario, "platillos": platillos}


@pytest.fixture()
def client(db_engine, db_session, seed, monkeypatch):
    Session = sessionmaker(bind=db_engine)

    async def no_cleanup(stop):
        await stop.wait()

    monkeypatch.setattr("app.main.cleanup_consumer", no_cleanup)

    def override_db():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_active_user] = lambda: seed["usuario"]

    # Caché limpia por test para que un test no vea datos cacheados de otro
    cache_module.platillos_cache._data.clear()
    cache_module.catalogos_cache._data.clear()

    # `with` (no un TestClient suelto): dispara el lifespan de app.main, que
    # arranca el consumidor de la cola de eventos WS y el cleanup de zombies.
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def auth_client(client, seed):
    """Cliente donde get_optional_current_user y get_kds_auth_context también
    resuelven al usuario seed — ejercita el path autenticado de GET /pedidos
    (no el KDS público ni el de device token)."""
    app.dependency_overrides[get_optional_current_user] = lambda: seed["usuario"]
    app.dependency_overrides[get_kds_auth_context] = lambda: KdsAuthContext(usuario=seed["usuario"])
    yield client
    app.dependency_overrides.pop(get_optional_current_user, None)
    app.dependency_overrides.pop(get_kds_auth_context, None)


@pytest.fixture()
def como_rol(client, seed):
    """Reautentica el `client` como un usuario del rol pedido.

        def test_x(como_rol):
            r = como_rol("cajero").get("/propinas/detalle")

    El usuario es transitorio (no se persiste), igual que el admin que este
    fixture reemplaza: los endpoints solo leen .id / .rol / .sucursal_id del
    objeto que devuelve la dependencia de auth. Si un test futuro necesita la
    fila real en `usuarios` (join), que la cree con `db_session`.
    """

    def _como(rol: str, **campos) -> TestClient:
        flag = {
            "cajero": "puede_caja",
            "cocina": "puede_cocina",
            "mesero": "puede_meseros",
            "compras": "puede_compras",
        }.get(rol)
        if flag:
            campos.setdefault(flag, True)
        usuario = Usuario(
            id=campos.pop("id", 999),
            nombre=campos.pop("nombre", rol.capitalize()),
            pin="x",
            rol=rol,
            sucursal_id=campos.pop("sucursal_id", seed["sucursal"].id),
            activo=True,
            **campos,
        )
        app.dependency_overrides[get_current_active_user] = lambda: usuario
        return client

    yield _como
    # No .clear(): el fixture `client` es dueño de los overrides de get_db y
    # los limpia él mismo. Restaurar solo lo que este fixture pisó.
    app.dependency_overrides[get_current_active_user] = lambda: seed["usuario"]


@pytest.fixture()
def admin_client(como_rol):
    return como_rol("administrador")


@pytest.fixture()
def admin_pin(db_session, seed):
    """Administrador real persistido en DB, con PIN conocido en claro.

    `verificar_pin_admin` consulta `usuarios` directo (no la dependency de
    auth), así que el admin de `como_rol` (transitorio, nunca se guarda) no
    sirve para probar el gate de PIN: se necesita una fila real con hash.
    Devuelve el PIN en claro para pasarlo en el body de la request.
    """
    pin_plano = "4242"
    admin = Usuario(
        nombre="Admin Real",
        pin=get_password_hash(pin_plano),
        rol="administrador",
        sucursal_id=seed["sucursal"].id,
        activo=True,
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)
    return {"usuario": admin, "pin": pin_plano}


@pytest.fixture()
def analytics_autorizada(client):
    """Aísla pruebas de cálculo; el gate tiene sus propias pruebas de integración."""
    from app.analytics_access import verificar_acceso

    app.dependency_overrides[verificar_acceso] = lambda: None
    yield
    app.dependency_overrides.pop(verificar_acceso, None)
