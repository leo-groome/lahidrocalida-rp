# VAL-287: punto de continuación del inventario

Estado al 30 de diciembre de 2026: **prototipo en desarrollo, no aprobado para integrar ni usar en operación**. Este corte conserva el trabajo entre sesiones; no satisface todavía VAL-287.

## Implementado

- Backend: catálogo por sucursal, sesiones de conteo y lecturas numéricas o visuales; historial de lecturas, cierre, mínimos y objetivos opcionales. Las lecturas y la creación de conteos usan identificadores de solicitud para reintentos. Administración configura artículos; administración y compras cuentan.
- Frontend: `/inventario` permite iniciar un conteo explícitamente o reanudar uno abierto, muestra categorías en un slider y artículos agrupados por atención, pendientes y contados. Cada pastilla abre el modal de captura y puede mostrar la lectura anterior. La barra inferior reúne progreso, filtro y cierre. `/inventario/compras` muestra la lista guardada al cerrar el último conteo, incluso si hay otro abierto; los conteos anteriores a esta funcionalidad se calculan con el catálogo actual y se identifican como históricos; el catálogo se configura en Administración.
- Datos: [INVENTARIO_DATOS_DEMO.csv](INVENTARIO_DATOS_DEMO.csv) conserva una instantánea del catálogo de prueba de la base local: 113 artículos distribuidos en 13 categorías. Es material para evaluar la interfaz, no una importación automática ni un catálogo validado. Las unidades y proveedores deben cotejarse con operación. El historial de conteos y la configuración local no forman parte del CSV.
- La documentación de operación, fuentes, supuestos y preguntas para cocina está en [INVENTARIO_OPERACION_Y_MVP.md](INVENTARIO_OPERACION_Y_MVP.md), [LEVANTAMIENTO_PROVEEDORES.md](LEVANTAMIENTO_PROVEEDORES.md) y [SPRINT_INVENTARIO_RECETAS.md](SPRINT_INVENTARIO_RECETAS.md).

## Pendiente antes de revisión o integración

1. Revisar la interfaz con el usuario y el personal en tablet; la organización, legibilidad y flujo todavía requieren iteración. Las categorías nuevas son categorías planas, no subcategorías jerárquicas.
2. Validar nombres, presentaciones, unidades, proveedores, mínimos y objetivos con cocina y compras; conciliar los PDF y catálogo de compras. Los datos demo no son hechos confirmados por defecto.
3. Corregir la semántica del piloto: 12 kg de maíz, 5 kg de hueso y 500 g de cal son requisitos para una tanda, no mínimos de compra confirmados. Un bowl de maíz cocido dispara preparación, no necesariamente compra; el prototipo los utiliza como mínimos genéricos y puede sugerir compras incorrectas. No usar estas alertas operativamente.
4. Definir cómo registrar y mostrar lo pedido anteriormente: la interfaz muestra la **lectura anterior**, no un historial de pedidos a proveedor. No hay registro de pedido ni confirmación de recepción.
5. Implementar compras recibidas y correcciones, producción por tandas, ventas sin doble descuento, merma y conciliación de saldos. No existe saldo en tiempo real ni ciclo completo del ticket. Confirmar con cocina rendimiento, responsables, unidades y tiempos antes de fijar reglas.
6. Revisar concurrencia e idempotencia en PostgreSQL, permisos y aislamiento, accesibilidad y pruebas frontend; ampliar cobertura backend. La migración requiere revisarse contra el head vigente y probarse en una base aislada antes de integrar.

## Entorno de demostración local

En la sesión anterior se usó el worktree `../lahidrocalida-inventario`, backend `localhost:8002`, frontend `localhost:5173`, PostgreSQL `5434` y Redis `6380`. La base y sus conteos son efímeros y locales. La migración de inventario fue reencadenada después de las migraciones nuevas de `develop`; una base local que ya la aplicó con el historial anterior debe recrearse o reconciliarse cuidadosamente antes de seguir migrando. Los cambios de puertos en `docker-compose.yml` y archivos `.env` son configuración local y no forman parte de este corte. No reutilizar credenciales de demostración fuera de desarrollo.

La sesión anterior reportó pruebas manuales de navegación y captura en tablet y ejecución de typecheck/build; consultar el PR para la verificación ejecutada en este corte. Ninguna de esas pruebas sustituye la validación de operación.
