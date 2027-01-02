# Acordar el plan

**Entrada.** Ticket de Linear, criterios de aceptación y código afectado. Usa el CLI (comandos exactos y por qué nunca un MCP genérico: [docs/_reference/linear-cli.md](../../_reference/linear-cli.md)), busca duplicados en el proyecto de `.linear.yaml` antes de crear un ticket y marca `In Progress` al tomarlo.

**Trabajo.** Haz un micro-grill sobre las decisiones abiertas que cambian el comportamiento o el riesgo. Revisa primero el código para resolver lo que ya se puede comprobar. Escribe en el ticket cómo lo resolverás, qué partes pueden verse afectadas, cómo comprobarás el resultado y cómo se recuperaría el flujo si falla. Para un cambio pequeño, bastan unas líneas.

**Salida.** Plan breve en Linear con enfoque y alcance. Anota si el cambio es reversible y si toca un flujo crítico o datos existentes.

**Control.** Un bug definido y reproducible, acotado y reversible, cuenta como plan aprobado. Procede cuando el ticket ya autoriza el alcance y no quedan decisiones abiertas. Pide aprobación a Leo antes de ejecutar un cambio irreversible o que pueda afectar pedidos, cobros, permisos, datos existentes u otro flujo de uso frecuente. Un ajuste de color dentro del alcance avanza por su cuenta. Si el riesgo aparece después, vuelve a este control.
