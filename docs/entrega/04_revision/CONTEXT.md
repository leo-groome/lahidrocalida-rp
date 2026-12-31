# Abrir y auditar el PR

**Entrada.** Diff, criterios del ticket y evidencia de verificación.

**Trabajo.** Abre el PR a `develop`, enlázalo en Linear y pasa el ticket a `In Review`. Deja en el cuerpo o en un comentario del PR lo necesario para un auditor sin acceso a Linear: objetivo, conducta esperada, áreas de riesgo, escenarios a revisar y evidencia. Solicita auditoría independiente y dale el SHA del PR. Ajusta las perspectivas al cambio, por ejemplo comportamiento y pruebas, permisos y datos, o interfaz.

**Salida.** PR auditado con evidencia, hallazgos y resolución. Corrige dentro del alcance, repite las verificaciones afectadas y verifica que la revisión cubra el diff final. En Linear deja el enlace al PR, el resultado de la auditoría y las decisiones o pendientes para otro agente.

**Control.** Mantén en borrador un PR con pruebas pendientes o hallazgos bloqueantes abiertos. Lleva a Leo cualquier excepción que cambie el alcance o implique aceptar riesgo crítico. Una excepción aceptada explícitamente en Linear resuelve sólo el hallazgo indicado. Conserva visible la evidencia pendiente y cualquier limitación. La aprobación explícita para promover a `main` queda en Linear junto al PR de promoción y cualquier excepción aceptada. Tras integrar y verificar el despliegue, actualiza el ticket a `Done`.
