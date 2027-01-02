# Mejoras pendientes al ERP

Tipo: proceso (backlog) · Misión #1 declarada por Leo: documentar todo para mejorar el ERP y que se vuelva la fuente única.

## Captura de gastos chicos (prioridad — causa real identificada 02-ene-2027)

No es mal gasto, es fricción de captura: compras chicas/mundanas a veces no se registran porque cuesta acordarse o da flojera abrir el flujo completo. Los gastos grandes sí se registran casi siempre.

- Propuesta (de `pozoleria_contexto_y_plan_operativo.md`, sigue vigente): captura rápida por foto de ticket o mensaje corto, que genere un borrador para validar después — no un formulario completo en el momento de la compra.
- **Pendiente de diseño**: quién captura (¿solo Leo o también cocina/compras?), canal (¿WhatsApp a un bot, formulario en el celular, foto directa al ERP?).

## Nómina: cerrar la brecha horas extra / retardos

El ERP ya tiene horas y tarifa por hora. Falta que capture automáticamente:
- Horas extra.
- Llegadas tarde y su descuento/ajuste.

Sin esto, el Sheet sigue siendo necesario — ver [07-finanzas/resumen-financiero.md](../07-finanzas/resumen-financiero.md).

## Catálogo de insumos — completar precios en $0.00

Cebolla, Limón, Chile poblano, Chile serrano, Jitomate, Zanahoria, Ajo, Cilantro, Frijol, Pollo, Cerdo, Queso rallado, Queso sierra, Crema, Manteca, Refresco, Cueritos, Pata, Tortilla para taco, Tortilla enchilada, Sopes. Precios reales ya confirmados fuera del sistema: [05-costeo/insumos-precios.md](../05-costeo/insumos-precios.md).

- Corregir Maíz Pozolero: $30/kg en ERP → $34/kg real.
- Resolver discrepancia Rábano: $15/paq en catálogo vs. $38.75–$40/manojo confirmado por compra real — ¿misma presentación o no?
- Agregar "Queso asadero" como artículo separado (hoy solo existen "Queso rallado" y "Queso sierra").

## Recursos Humanos — alinear con equipo real

Ver discrepancia en [02-equipo/Equipo.md](../02-equipo/Equipo.md): el ERP lista a Olivia en Caja y a Alejandro/Gustavo/Ricardo/Eli sin confirmar con Leo. Revisar y corregir directo en el ERP cuando haya acceso.

## A futuro — acceso de agente

Cuando el ERP tenga API/MCP, la meta es que un agente lea este Brain (reglas) + datos reales del ERP (transacciones) para diagnosticar y proponer. Ver ideas de herramientas candidatas (solo lectura primero, escritura controlada con aprobación humana) conservadas en [_archive/pozoleria_contexto_y_plan_operativo.md](../_archive/pozoleria_contexto_y_plan_operativo.md), sección 10.
