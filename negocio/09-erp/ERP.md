# ERP

Tipo: negocio (node card) · Fuente: sesión en vivo 01-ene-2027 + confirmación de Leo 02-ene-2027

ERP propio, desarrollado por Leo. `lahidrocalida.vercel.app/admin`. Punto de venta propio integrado. Leo lo usa para administración; es el único usuario de administración hoy.

**Repo/código**: mismo repo que este Brain (`../../apps/backend` — FastAPI + PostgreSQL/Neon async; `../../apps/frontend` — Vue 3 + TypeScript). Deploy: frontend en Vercel, backend en Railway, DB en Neon, CI/CD al hacer push a `main`. Convenciones de código, comandos de desarrollo y arquitectura completa en [AGENTS.md](../../AGENTS.md) y [README.md](../../README.md) de la raíz del repo.

## Qué tan funcional está cada módulo

| Módulo | Estado |
|---|---|
| POS / punto de venta | Funciona bien, según Leo |
| KDS | Funciona bien |
| Cortes de caja | Funciona bien |
| Asistencia/horas | Registra horas y tarifa por hora, pero no captura bien horas extra ni retardos — en desarrollo |
| Nómina | No es lo bastante simple ni preciso todavía — por eso el Sheet sigue siendo la fuente de verdad, ver [07-finanzas/resumen-financiero.md](../07-finanzas/resumen-financiero.md) |
| Gastos | Estructurado pero incompleto: catálogo de 117 artículos, muchos en $0.00. Captura de compras chicas se pierde a veces — ver [mejoras-pendientes.md](mejoras-pendientes.md) |
| Catálogo de insumos | Ver [05-costeo/insumos-precios.md](../05-costeo/insumos-precios.md) para qué precios reales difieren del ERP |
| Recursos Humanos | 10 empleados activos listados, pero desalineado con el equipo real confirmado — ver [02-equipo/Equipo.md](../02-equipo/Equipo.md) |

## Meta declarada por Leo

Convertir el ERP en fuente única de datos del negocio. Requiere: módulo de nómina preciso y simple, catálogo de insumos completo, y que la captura de gastos chicos no dependa de acordarse.
