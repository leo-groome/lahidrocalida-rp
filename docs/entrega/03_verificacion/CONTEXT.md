# Verificar en desarrollo

**Entrada.** Diff actual, criterios del ticket y los comandos de check vigentes: [apps/backend/CONTEXT.md](../../../apps/backend/CONTEXT.md) y [apps/frontend/CONTEXT.md](../../../apps/frontend/CONTEXT.md). Para levantar dev, consulta el [arranque y datos para navegador](../../../README.md#datos-para-pruebas-en-navegador) y [Docker Compose](../../../docker-compose.yml).

**Trabajo.**

1. Levanta el entorno dev con datos de prueba. Si el cambio toca un recorrido de usuario, recórrelo de principio a fin en el navegador de agentes, desde el rol correspondiente, y verifica el resultado real. Para cambios exclusivamente de API, usa la entrada normal de la API para verificar el flujo afectado.
2. Cubre con pruebas unitarias las reglas tocadas y con pruebas de integración sus límites aplicables. Comprueba caso exitoso, rechazos y estado resultante. En un bug, reproduce la falla con la prueba de regresión sobre la versión anterior y verifica que pase con el arreglo. Añade estrés de concurrencia, límites o reintentos cuando corresponda al riesgo.
3. Si cambia el comportamiento, ejecuta mutaciones automatizadas focalizadas en la lógica tocada. Comprueba qué mutantes detectó la suite y revisa individualmente los supervivientes relevantes. Para cambios de presentación, conserva la verificación en navegador y registra la mutación como no aplicable. Si el área aún no tiene un ejecutor configurado, usa mutaciones dirigidas en un checkout descartable. Automatiza la aplicación de cada mutación y la ejecución de su prueba, y confirma que la misma prueba pasa en el SHA original. Registra el cambio aplicado y el resultado por mutante. Si no puedes ejecutarlas, deja el bloqueo en Linear.
4. Corre los checks del área modificada. En backend, usa PostgreSQL para las comprobaciones que dependan de su semántica o de migraciones. En la evidencia, identifica qué prueba cada caso relevante.

**Salida.** Evidencia reproducible asociada al SHA: comandos, entorno, escenarios, resultados, casos omitidos y motivos. Registra el avance en Linear y lleva el resumen al PR.

**Control.** Antes de declarar el cambio listo, deben pasar las pruebas aplicables y quedar resueltos los fallos y mutantes relevantes. Si hay un bloqueo, abre el PR como borrador e incluye la evidencia pendiente. Usa dev y la validación sobre `develop` para probar; usa producción para confirmar el despliegue autorizado.
