# Implementar en un worktree

**Entrada.** Plan en Linear, convenciones del repo ([apps/backend/CONTEXT.md](../../../apps/backend/CONTEXT.md), [apps/frontend/CONTEXT.md](../../../apps/frontend/CONTEXT.md)) y [guía de ramas](../../BRANCHING.md).

**Trabajo.** Parte de `origin/develop` actualizado y usa el worktree asignado a la tarea. Reutiliza los patrones vigentes. En frontend, conserva el comportamiento de los componentes y valida estados, errores y permisos visibles según el flujo. En backend, valida entrada, autorización y sucursal en la frontera, y conserva la consistencia ante errores parciales, reintentos y concurrencia cuando apliquen. Actualiza la documentación afectada.

**Salida.** Diff verificable y relevo en Linear con rama o worktree, commit cuando exista, avance comprobado, pendiente y siguiente acción. Actualízalo al terminar una etapa o al cambiar de agente.

**Control.** Comprueba que el diff cumple el alcance aprobado. Los hallazgos ajenos al alcance van a un ticket enlazado tras buscar duplicados. Si incorporarlos cambia el alcance, o el trabajo revela un impacto crítico sin aprobación, lleva la decisión a Leo antes de continuar con esa parte.
