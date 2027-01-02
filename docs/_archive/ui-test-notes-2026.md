# Notas sueltas de UI/pruebas — 2026

Apuntes de una tarea pasada, sin contrato vigente. Archivado, no son referencia activa.

- Pozole button: ensure desktop grid alignment; color green; increased padding and height adjustments as implemented.
- Ensure consistency across responsive breakpoints; mobile keeps the existing modal behavior.
- Print service includes comprehensive verification scripts (referencia al antiguo `apps/print-service`, ya eliminado — ver [apps/go-print-service](../../apps/go-print-service/README.md)).
- Nueva guía de pruebas para Caja (Edición de pedidos):
  - Edición de artículos en Pedido Actual mediante un modal accesible desde cada tarjeta en Pedidos Activos.
  - El modal permite eliminar artículos (con delete) y modificar cantidades; no se pueden añadir artículos nuevos.
  - El borrado de artículos se aplica al guardar enviando `PUT /pedidos/{id}/actualizar-articulos` con un payload que incluye artículos existentes con cantidad actualizada y artículos eliminados con cantidad 0.
  - Tras guardar, se recarga el pedido completo con `GET /pedidos/{id}` para reflejar los cambios, sin modificar el estado del pedido.
  - Se añadió la opción de imprimir adelantadamente el ticket desde la tarjeta (`POST /pedidos/{id}/imprimir`).
  - En la UI, la zona de edición de artículos es scrollable cuando hay más de 3 artículos para evitar desplazar el resto de la tarjeta.
