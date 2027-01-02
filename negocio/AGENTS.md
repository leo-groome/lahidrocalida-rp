# La Hidrocálida — Second Brain (ICM)

Pozolería familiar, Aguascalientes. Este workspace es el contexto y las reglas del negocio — los datos transaccionales (ventas, compras, nómina, inventario) viven en el ERP, no aquí. Ver [CONTEXT.md](CONTEXT.md) para la regla completa de propiedad de datos.

Este Brain vive en el mismo repo que el código del ERP (`../apps/backend`, `../apps/frontend`) y la landing pública (`../apps/landing`) — ver [AGENTS.md de la raíz](../AGENTS.md) para el mapa completo del monorepo.

## Dónde ir

| Necesito... | Voy a |
|---|---|
| Entender el negocio, historia, objetivo | [01-negocio/Negocio.md](01-negocio/Negocio.md) |
| Ver quién trabaja aquí y qué hace | [02-equipo/Equipo.md](02-equipo/Equipo.md) |
| Procesos de apertura/servicio/cierre, talachas | [03-operacion/](03-operacion/) |
| Menú y recetas | [04-productos/](04-productos/) |
| Costeo de un platillo (food cost, margen) | [05-costeo/platillos/](05-costeo/platillos/) — registro por platillo |
| Precio de un insumo | [05-costeo/insumos-precios.md](05-costeo/insumos-precios.md) |
| Proveedores y cadencia de compra | [06-compras/proveedores/](06-compras/proveedores/) |
| Ventas, nómina, gastos fijos | [07-finanzas/resumen-financiero.md](07-finanzas/resumen-financiero.md) |
| Precios de competencia | [08-mercado/competencia.md](08-mercado/competencia.md) |
| Estado del ERP y dónde está su código | [09-erp/ERP.md](09-erp/ERP.md) |
| Prioridades y pendientes activos | [10-gestion/pendientes.md](10-gestion/pendientes.md) |
| Convención de fuentes (reportado/verificado/estimado) | [_meta/fuentes-y-confianza.md](_meta/fuentes-y-confianza.md) |
| Sitio web público (landing) | [../apps/landing/README.md](../apps/landing/README.md) |

## Reglas

- Español. Fuente y fecha en cada dato nuevo. No inventar cifras.
- Un hecho, un lugar: enlazar, no copiar tablas entre archivos.
- Acceso hoy: solo el administrador (Leo). No es un sistema funcional para terceros todavía.
- Material superseded va a [_archive/](_archive/), nunca se borra.
