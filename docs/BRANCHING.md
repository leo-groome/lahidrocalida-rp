# Ramas y promoción

Flujo acordado: `feature/*`, `fix/*`, `docs/*` o `chore/*` → PR a `develop` → PR de promoción a `main`. `main` representa producción; no hay una rama permanente de QA.

## Trabajo diario

Sigue el [workflow de entrega](entrega/CONTEXT.md) para planear el cambio en Linear, verificarlo en dev y dejar el PR a `develop` auditado. Usa una rama desde `origin/develop` actualizado en el worktree asignado a la tarea.

Integra a `develop` con los checks aplicables en verde. Valida allí la versión integrada en un entorno de desarrollo o preview. Promueve con PR `develop → main` tras la autorización explícita en Linear. Confirma el despliegue y la verificación aplicable antes de marcar el ticket `Done`.

Los arreglos urgentes siguen el mismo recorrido; se puede acortar la revisión según el riesgo. Registra incidencias y cómo revertir cuando el cambio lo requiera. No se hace push directo a ramas permanentes. Los workflows por sí solos no impiden pushes directos ni garantizan protección de ramas; comprobar los controles disponibles en GitHub.

## Verificación antes de producción

Revisar el diff de promoción completo, CI aplicable, migraciones y variables de entorno; probar los flujos afectados (pedidos, cocina, caja, turnos, nómina, asistencia o impresión). La imagen backend ejecuta `alembic upgrade head` al arrancar, por lo que una promoción puede cambiar el esquema. Preparar recuperación y validar con datos seguros cuando corresponda. No ejecutar migraciones o backfills en producción durante la preparación del PR.
