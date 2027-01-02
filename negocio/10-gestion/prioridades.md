# Prioridades

Tipo: proceso (tablero) · Actualizado: 02-ene-2027

| Frente | Estado | Próximo paso |
|---|---|---|
| Second Brain (este repo) | Reconstruido en ICM, 02-ene-2027. ERP y landing ya viven en el mismo monorepo (`apps/backend`, `apps/frontend`, `apps/landing`) | Usar el acceso al código del ERP para enlazar datos reales (conectar este Brain con transacciones vivas, no solo exports manuales) |
| Costeo de platillos | Sope `estimado`, pozole `pendiente`, resto sin empezar | Medir con scoops/báscula; costear flautas/tostadas/tacos de papa |
| Equipo | Actualizado 02-ene-2027 | Resolver discrepancia equipo real vs. RH del ERP |
| ERP como fuente única | Meta declarada, en progreso | Cerrar nómina (horas extra/retardos) y captura de gastos chicos |
| Gastos chicos sin registrar | Causa identificada: fricción de captura | Diseñar flujo de captura rápida |
| Precios 2027 | Propuesta en Excel, errores de captura ya aclarados con Leo | Decidir zanahoria curtida y UberEats markup |

## Decisión de esta sesión (02-ene-2027)

Leo aprobó el árbol ICM como MVP y autorizó la migración del contenido de `Costeo-Platillos/`, `Informe de Compras — La Hidrocálida.md` y el Brain anterior (`lahidrocalida-brain/`, fuera de este repo) hacia esta estructura. Acceso al Brain: solo Leo por ahora, no es un sistema funcional para terceros todavía.

Con `apps/landing` y este Brain ya importados como subtree al monorepo del ERP (commits `680cdcf`, `15eaa7e`, `0bf5388`, `b12c321`), se corrigieron los pointers que quedaron obsoletos de cuando eran repos separados: [AGENTS.md de la raíz](../../AGENTS.md) ahora mapea las tres piezas (ERP, landing, Brain), [09-erp/ERP.md](../09-erp/ERP.md) ya no dice "repo pendiente" y el pendiente #17 de acceso al repo del ERP se marcó resuelto.
