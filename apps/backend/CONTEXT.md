# apps/backend — FastAPI

Contrato de esta carpeta: setup, comandos de desarrollo y convenciones del backend. Referencias de negocio vigentes (no changelog) en `docs/_reference/` — este archivo enlaza, no copia.

## Setup

Siempre `uv` — nunca `pip`, `venv` manual ni `poetry`.

```bash
cd apps/backend
uv sync
cp .env.example .env   # editar DATABASE_URL y SECRET_KEY
```

**`.env`:**
```env
DATABASE_URL=postgresql://user:pass@host:port/db
SECRET_KEY=your-super-secret-jwt-key
ACCESS_TOKEN_EXPIRE_MINUTES=30
TIMEZONE=America/Mexico_City
```

## Desarrollo

```bash
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Docs de API: `http://localhost:8000/docs` (Swagger) y `/redoc`. Health check: `curl http://localhost:8000/health/database`.

## Migraciones

Solo Alembic, nunca `create_all` en producción:
```bash
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "descripcion"
```

## Check (antes de dar por hecho un cambio)

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

Tests en `apps/backend/tests/`; endpoints se prueban con `httpx.AsyncClient`. Mínimo por cambio: happy path + un caso de error. CI usa SQLite para la suite general y PostgreSQL para migraciones y la prueba de concurrencia de compras.

## Convenciones

- Imports: librería estándar primero, terceros después, locales agrupados por módulo.
- Type hints y docstrings en funciones públicas.
- `try/except` con excepciones específicas; mensajes de error orientados al usuario.
- Naming: funciones/variables `snake_case`, clases `PascalCase`, constantes `UPPER_SNAKE_CASE`.
- Queries: métodos ORM de SQLAlchemy; para queries complejas usar `func` y joins explícitos.
- Validar permisos de usuario en todos los endpoints protegidos.
- Documentar cambios de API en los docs automáticos de FastAPI.

## Referencias de dominio (factory, no vive aquí)

- [docs/_reference/modelo-gastos.md](../../docs/_reference/modelo-gastos.md) — modelo `Gasto`/`GastoDetalle`, catálogos, enums, API `/gastos`.
- [docs/_reference/turnos-caja.md](../../docs/_reference/turnos-caja.md) — endpoints y modelos de `/turnos`.
- [docs/_reference/reglas-negocio-pos.md](../../docs/_reference/reglas-negocio-pos.md) — reglas de negocio del POS e idempotencia.
- [docs/NOMINA.md](../../docs/NOMINA.md) — reglas de cálculo de nómina (borrador).

## Archivos clave

- `app/main.py` — setup de FastAPI y CORS.
- `app/models.py` — modelos SQLAlchemy (incluye `Turno`, `TurnoDenominacion`).
- `app/schemas.py` — modelos Pydantic request/response.
- `app/routers/` — endpoints (`turnos.py`, `pedidos.py` con integración de impresión automática — ver [apps/go-print-service/README.md](../go-print-service/README.md)).
