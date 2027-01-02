# AGENTS.md - Development Guidelines for AI Agents like Gemini, ChatGPT, etc.

> **Vigencia:** las reglas operativas de esta sección y de [docs/BRANCHING.md](docs/BRANCHING.md) prevalecen sobre instrucciones históricas más abajo. Verifica rutas y comandos contra el código.
>
> **Entregas:** sigue el [workflow de desarrollo y auditoría](docs/entrega/CONTEXT.md) desde Linear hasta el PR revisado.
>
> **Contexto primero:** consulta Linear para alcance y estado, y verifica el comportamiento vigente
> contra código y pruebas. [ESTADO_ACTUAL.md](docs/ESTADO_ACTUAL.md) orienta sobre el sistema.
> [PLAN_V2.md](docs/PLAN_V2.md) y [SPRINTS.md](docs/SPRINTS.md) conservan contexto histórico.

## 🗺️ Qué hay en este repo

Monorepo `lahidrocalida`: tres piezas que antes vivían en repos separados (`lahidrocalida-brain`, `lahidrocalida-landing`) y ahora están juntas aquí.

| Pieza | Dónde | Qué es |
|---|---|---|
| ERP / POS | `apps/backend` + `apps/frontend` | Sistema de punto de venta. Este archivo documenta su setup. Producción: https://lahidrocalida.vercel.app |
| Landing pública | `apps/landing` | Sitio de marketing (Astro). Ver [apps/landing/README.md](apps/landing/README.md). |
| Second Brain de negocio | `negocio/` | Contexto y reglas del negocio — equipo, costeo, finanzas, proveedores. El ERP de arriba es su fuente de datos transaccionales. Entrada: [negocio/AGENTS.md](negocio/AGENTS.md). |

## Dónde vive cada cosa

| Necesito... | Voy a |
|---|---|
| Setup, comandos, convenciones de backend | [apps/backend/CONTEXT.md](apps/backend/CONTEXT.md) |
| Setup, comandos, convenciones de frontend | [apps/frontend/CONTEXT.md](apps/frontend/CONTEXT.md) |
| Servicio de impresión térmica (Go, en la caja) | [apps/go-print-service/README.md](apps/go-print-service/README.md) |
| Reglas de negocio del POS (propinas, split-bill, KDS, idempotencia) | [docs/_reference/reglas-negocio-pos.md](docs/_reference/reglas-negocio-pos.md) |
| Atajos de teclado / Numpad | [docs/_reference/keybinds.md](docs/_reference/keybinds.md) |
| Modelo de datos de Gastos | [docs/_reference/modelo-gastos.md](docs/_reference/modelo-gastos.md) |
| Turnos y cierre de caja | [docs/_reference/turnos-caja.md](docs/_reference/turnos-caja.md) |
| Flujo de entrega (Linear → PR auditado) | [docs/entrega/CONTEXT.md](docs/entrega/CONTEXT.md) |
| Flujo de ramas y promoción | [docs/BRANCHING.md](docs/BRANCHING.md) |
| Qué hay en `docs/` y qué tan vigente es cada archivo | [docs/CONTEXT.md](docs/CONTEXT.md) |

*No Cursor rules (`/.cursor/rules/`) or Copilot instructions (`/.github/copilot‑instructions.md`) are present in this repository.*
