# Esquema de nodos

Tipos de nodo usados en este Brain. Cada archivo de nodo declara su tipo en la primera línea bajo el título (`Tipo: <tipo>`).

| Tipo | Dónde vive | Qué describe |
|---|---|---|
| `negocio` | 01-negocio/ | Identidad, historia, objetivo |
| `persona` | 02-equipo/personas/ | Una persona del equipo: rol, horario, estado |
| `proceso` | 03-operacion/procesos/ | Un procedimiento repetible (apertura, cierre, talacha) |
| `receta` | 04-productos/recetas/ | Ingredientes, cantidades, rendimiento de una preparación |
| `platillo-costeo` | 05-costeo/platillos/ | Registro de costeo de un platillo — tiene `status` |
| `insumo` | 05-costeo/insumos-precios.md | Precio de referencia de un insumo (shelf, una tabla) |
| `proveedor` | 06-compras/proveedores/ | Un proveedor: qué surte, cadencia, rango de precio |
| `dato-financiero` | 07-finanzas/ | Ventas, nómina, gastos fijos |

## Estados (`status`) de un registro de costeo

Igual que el método original (`05-costeo/CONTEXT.md`):

- `pendiente`: faltan datos esenciales, no se muestra margen.
- `estimado`: usa supuestos identificados y declarados.
- `respaldado`: receta, porción, rendimiento y precios con fuente y fecha.

## Confianza de la cantidad (mientras dure la migración a medición real)

- `medido`: pesado/medido con herramienta (báscula, scoop).
- `estimado-al-ojo`: cantidad a criterio del cocinero, sin medir. **Es el estado de la mayoría de las recetas hoy.**
