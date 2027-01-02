# La Hidrocálida POS

Sistema de punto de venta para pozolería. Flujo mesero → cocina → caja, en tiempo real, con turnos
de caja, gastos, propinas e impresión térmica.

En producción: https://lahidrocalida.vercel.app

## Documentación

- **[docs/ESTADO_ACTUAL.md](docs/ESTADO_ACTUAL.md)** — cómo funciona el sistema hoy: arquitectura,
  modelo de datos, endpoints, roles, flujo operativo y deuda técnica conocida.
- **[docs/PLAN_V2.md](docs/PLAN_V2.md)** — plan histórico de la v2: inventario,
  aprobaciones con PIN de admin, métricas de cocina y propinas, IVA, sesiones por jornada.
- **[docs/SPRINTS.md](docs/SPRINTS.md)** — historial de sprints y decisiones. Linear es el tablero operativo.
- **[docs/LINEA_BASE.md](docs/LINEA_BASE.md)** — estado verificado y límites de la revisión.
- **[docs/BRANCHING.md](docs/BRANCHING.md)** — flujo de ramas y promoción.
- **[AGENTS.md](AGENTS.md)** — convenciones de código y flujo de contribución.

## Levantar el proyecto

Requisitos: Python 3.12, Node 20+, `uv`, `pnpm`, y una `DATABASE_URL` de PostgreSQL.

### Backend

```bash
cd apps/backend
cp .env.example .env          # editar DATABASE_URL y SECRET_KEY
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Docs de la API en http://localhost:8000/docs · health en `/health`.

> El arranque Docker ejecuta `alembic upgrade head`; revisa la base de destino antes de migrar.

### Frontend

```bash
cd apps/frontend
cp .env.example .env          # editar VITE_API_URL
pnpm install
pnpm dev                      # http://localhost:5173
```

### Datos para pruebas en navegador

En un checkout de desarrollo con una base local vacía, inicia Compose desde la raíz
después de preparar `apps/backend/.env` con un secreto local. Para esta variante
usa `VITE_API_URL=http://localhost:8001` y `VITE_WS_URL=ws://localhost:8001` al iniciar el frontend.

```bash
docker compose up -d --build --wait backend
docker compose exec -T backend python - <<'PYTHON'
from app.auth import get_password_hash
from app.db.session import SessionLocal, engine
from app.models import Platillo, Sucursal, Usuario

if (engine.url.host, engine.url.database) != ("db", "hidrocalida"):
    raise SystemExit("La semilla requiere la base local de Docker Compose.")

with SessionLocal.begin() as db:
    if any(db.query(model.id).first() for model in (Sucursal, Usuario, Platillo)):
        raise SystemExit("Usa una base local vacía o conserva tus datos de prueba actuales.")

    sucursal = Sucursal(nombre="Sucursal Demo")
    db.add(sucursal)
    users = [
        Usuario(nombre="admin@demo.test", rol="administrador", sucursal=sucursal,
                pin=get_password_hash("Demo-local-1111")),
        Usuario(nombre="Mesero Demo", rol="mesero", sucursal=sucursal,
                pin=get_password_hash("1111"), puede_meseros=True),
        Usuario(nombre="Cocina Demo", rol="cocina", sucursal=sucursal,
                pin=get_password_hash("1111"), puede_cocina=True),
        Usuario(nombre="Caja Demo", rol="cajero", sucursal=sucursal,
                pin=get_password_hash("1111"), puede_caja=True),
    ]
    db.add_all(users)
    db.add(Platillo(nombre="Tostada Demo", precio=30, categoria="Antojitos"))
    db.flush()
    for user in users:
        print(f"{user.rol}: {user.id} · {user.nombre}")
PYTHON
```

En `/login`, selecciona Mesero Demo, Cocina Demo o Caja Demo y usa el PIN
`1111`. En `/admin-login`, usa `admin@demo.test` y `Demo-local-1111`.
Registra la entrada del personal o abre un turno de Caja desde la interfaz cuando
el escenario lo requiera. Puedes crear un pedido de prueba en la mesa 11 con
Tostada Demo. Estas credenciales son sintéticas y exclusivas del entorno local.

### Dos entornos de desarrollo en paralelo

En cada worktree elige un proyecto Compose distinto y cuatro puertos libres. Por
ejemplo, en el segundo worktree ejecuta esto desde su raíz, después de preparar
`apps/backend/.env`:

```bash
export COMPOSE_PROJECT_NAME=hidro-dev-b
export DEV_POSTGRES_PORT=15434 DEV_REDIS_PORT=16380 DEV_API_PORT=18002
export DEV_FRONTEND_PORT=15174
```

Incluye `http://localhost:15174` en `CORS_ORIGINS` del archivo
`apps/backend/.env` de ese worktree. Levanta Compose y carga los datos sintéticos
con los comandos de arriba en la misma terminal. Luego inicia el frontend:

```bash
VITE_API_URL="http://localhost:${DEV_API_PORT}" \
VITE_WS_URL="ws://localhost:${DEV_API_PORT}" \
pnpm --filter frontend dev --host localhost --port "${DEV_FRONTEND_PORT}" --strictPort
```

Compose separa red y volumen por proyecto. Para detener un entorno, ejecuta
`docker compose -p hidro-dev-b down`. Al retomar el worktree, vuelve a exportar
sus valores antes de ejecutar comandos de Compose.

### Servicio de impresión (opcional, solo Windows)

```batch
cd apps/go-print-service
make build-windows            # genera go-print-service.exe
go-print-service.exe install
net start LaHidrocalidaPrint  # escucha en localhost:3001
```

Ver [apps/go-print-service/README.md](apps/go-print-service/README.md) para detalle.

## Variables de entorno

**`apps/backend/.env`**

```env
DATABASE_URL=postgresql://user:pass@host/db?sslmode=require
SECRET_KEY=<secreto-aleatorio>
ACCESS_TOKEN_EXPIRE_MINUTES=1440
TIMEZONE=America/Mexico_City
```

**`apps/frontend/.env`**

```env
VITE_API_URL=http://localhost:8000
```

Nunca commitear `.env`. Los secretos van solo por variables de entorno.

## Tests

```bash
cd apps/backend && uv run pytest
```

El frontend usa Vitest: `pnpm --filter frontend test`. El typecheck se ejecuta por separado con `pnpm --filter frontend exec vue-tsc -b`.

## Referencia rápida

**Numeración de mesas:** piso 1 → 11-15 · piso 2 → 21-25 · piso 3 → 31-35

**Colores corporativos:** `#00126D` (azul) · `#FDB700` (amarillo)

**Puertos:** backend `8000` · frontend `5173` · print service `3001`

## Deploy

Frontend en Vercel (push a `main`). Backend en Railway vía Docker. DB en Neon.


Test
