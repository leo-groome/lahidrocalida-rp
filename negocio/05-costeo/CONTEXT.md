# Costeo de platillos — forma del registro

Tipo: Record library. Un archivo por platillo en `platillos/`, copiado de `_templates/platillo.md`. El catálogo (`_index.md`) se genera, no se edita a mano.

## Ciclo de vida (`status`)

`pendiente` → `estimado` → `respaldado`. Ver definiciones en [_meta/schema.md](../_meta/schema.md).

## Qué entra en cada registro

1. Link a la receta en [04-productos/recetas/](../04-productos/recetas/) (no duplicar cantidades aquí).
2. Costo por componente usando precios de [insumos-precios.md](insumos-precios.md).
3. Costo total, precio de venta, food cost %.
4. Lista de supuestos activos y qué los resolvería.

## Mission en curso — de "al ojo" a medido

La secuencia para medir recetas, conciliar consumo y proponer precios está en el [plan de auditoría 2027](plan-auditoria-precios-2027.md).

Leo va a introducir scoops/báscula para medir porciones reales (hoy todo es al criterio del cocinero). Mientras eso pasa:

- Toda cantidad sin medir se marca `estimado-al-ojo` en la receta fuente.
- Un costeo puede ser `estimado` (status) aunque su lectura direccional ya sea confiable — ej. sope y pozole: Leo confirmó que "se ven bien" pese a que los gramos exactos de guarnición siguen sin pesarse. `estimado` no significa "no sirve", significa "no cambiar el precio de venta solo con esto sin re-confirmar cuando haya medición real".
- Cuando una receta pase a `medido`, su registro de costeo puede subir de `estimado` a `respaldado`.

## No confundir

- Margen sobre venta ≠ recargo sobre costo.
- Contribución (después de todos los variables) ≠ utilidad neta — no cubre nómina/fijos del periodo.
- Un costo desconocido queda `pendiente`, nunca se muestra como cero.
