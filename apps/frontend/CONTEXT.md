# apps/frontend — Vue 3 + TypeScript

Contrato de esta carpeta: setup, comandos de desarrollo y convenciones del frontend. `README.md` en esta misma carpeta es el scaffold genérico de Vite — este archivo es la referencia real. Referencias de negocio vigentes en `docs/_reference/` — enlaza, no copia.

## Setup

```bash
cd apps/frontend
pnpm install   # siempre pnpm, nunca npm
cp .env.example .env
# Editar VITE_API_URL
```

**`.env`:**
```env
VITE_API_URL=http://localhost:8000
```

Si `pnpm` no está disponible: `corepack enable && corepack prepare pnpm@latest --activate`.

## Desarrollo

```bash
pnpm run dev   # puerto 5173
```

## Build

```bash
pnpm run build              # build de producción
pnpm run build:analyze      # análisis de bundle
pnpm run bundle-size        # tamaños de bundle
pnpm run preview            # preview del build
```

## Check (antes de dar por hecho un cambio)

```bash
pnpm exec vue-tsc -b   # typecheck — separado del build, el build solo no lo hace
pnpm run build
pnpm --filter frontend test   # Vitest
```

## Convenciones

- `<script setup>` composition API.
- Estado reactivo (`ref`, `reactive`), computed, lifecycle hooks.
- Interfaces TypeScript con union types para enums; campos nullable opcionales.
- Cliente Axios centralizado con interceptores request/response.
- Pinia con Composition API.
- Naming: componentes `PascalCase`, archivos de componente `PascalCase` / resto `kebab-case`, variables/funciones `camelCase`, tipos `PascalCase`, constantes `camelCase` o `UPPER_SNAKE_CASE`.
- `try/catch` en operaciones async; mensajes de error orientados al usuario.
- Probar funcionalidad de WebSocket al modificar features en tiempo real.

## Referencias de dominio (factory, no vive aquí)

- [docs/_reference/keybinds.md](../../docs/_reference/keybinds.md) — atajos de teclado y Numpad.
- [docs/_reference/reglas-negocio-pos.md](../../docs/_reference/reglas-negocio-pos.md) — reglas de negocio del POS (propinas, split-bill, KDS, etc.) e idempotencia/resiliencia.
- [docs/_reference/turnos-caja.md](../../docs/_reference/turnos-caja.md) — flujo y componentes de turnos de caja.

## Archivos clave

- `src/types.ts` — tipos TypeScript (incluye `Turno`, `Denominacion`).
- `src/api/client.ts` — configuración de Axios.
- `src/stores/` — stores Pinia.
- `src/views/` — vistas principales.
- `src/components/TurnoModal.vue` — modal de inicio/cierre de turno.
