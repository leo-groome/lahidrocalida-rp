# Sprint: piloto de inventario y recetas

> Corte de desarrollo posterior: consulta [INVENTARIO_ESTADO_BORRADOR.md](INVENTARIO_ESTADO_BORRADOR.md). La interfaz y los datos de demostración han avanzado desde las notas históricas de este documento; aún no son una solución operativa validada.

Base de planificación: [VAL-287](https://linear.app/valtaoperative/issue/VAL-287/inventario-conectar-compras-produccion-y-ventas-para-medir-merma-y) y su [propuesta](https://linear.app/valtaoperative/document/propuesta-inventario-de-materias-primas-produccion-y-merma-092401e9c34c). La selección de piloto y la duración del sprint están pendientes de definir con operación.

## Resultado buscado

Para una preparación de alto volumen y pocos insumos críticos, explicar el saldo desde el conteo inicial hasta el conteo final, pasando por compra recibida, producción real, venta y merma. Administración ve saldo estimado, último conteo, diferencia por conciliar y mínimos; no se bloquea el cobro por falta de stock.

## Secuencia propuesta

1. **Definir piloto con cocina y compras.** Elegir preparación, insumos, unidades base y conversiones, receta estándar y rendimiento, responsables, frecuencia de conteo, mínimos y plazos. Acordar cuándo una compra se considera recibida y el tratamiento de correcciones y cancelaciones. Sin estos datos no se deben fijar reglas de operación como hechos.
2. **Fundaciones y conteo inicial.** Diseñar movimientos trazables por sucursal, cantidades decimales, referencias de origen e idempotencia; registrar conteo inicial y consultar saldo e historial. Definir cortes para no incorporar compras anteriores dos veces. Probar aislamiento, reintentos y concurrencia en PostgreSQL.
3. **Compras y recetas.** Conectar compras recibidas; una edición o eliminación genera la corrección trazable correspondiente, no otra entrada completa. Configurar receta y unidades del piloto, validando conversiones y cantidades.
4. **Tandas y ventas.** Registrar insumos realmente consumidos y rendimiento real de cada tanda en una transacción; descontar la preparación vendida, o el producto directo correspondiente, sin volver a descontar los insumos de la tanda. Resolver explícitamente divisiones, reintentos, cancelaciones y correcciones antes de activar el enganche de venta.
5. **Merma, conciliación y reposición.** Registrar merma conocida con etapa y motivo; comparar conteo y saldo sin atribuir automáticamente la diferencia a merma. Mostrar mínimo configurable y alertas; reservar sugerencias basadas en historial para cuando exista información suficiente.
6. **Validación del piloto.** Ejecutar el ciclo completo con datos de prueba y un ejercicio con responsables de operación; comprobar movimientos, saldos, permisos, unidades y ausencia de duplicados. Documentar despliegue, migración, reversión y criterios de activación antes de promover.

## Dependencias y límites

- [VAL-290](https://linear.app/valtaoperative/issue/VAL-290/inventario-registrar-temperaturas-para-control-de-calidad): temperaturas; fuera del piloto inicial propuesto.
- [VAL-291](https://linear.app/valtaoperative/issue/VAL-291/pedidos-registrar-y-consultar-la-comida-del-personal): consumo del personal; su futura integración debe registrar una salida de consumo interno, no venta ni merma, una sola vez.
- `Articulo` y `GastoDetalle` existen; el catálogo de artículos no tiene sucursal propia, mientras `Gasto` sí. Los saldos y movimientos deben aislarse por sucursal. El registro actual de gasto no define una recepción independiente; hay que acordar su significado antes de engancharlo.
- El Bloque 3 de `PLAN_V2.md` es histórico: propone descontar ingredientes al pagar. Para tandas prevalece VAL-287: descontar materia prima en producción y preparación en venta. No implementar ambos descuentos sobre el mismo insumo.
- Pedidos automáticos, pronóstico avanzado y sensores no forman parte del piloto. La sugerencia por historial de VAL-287 queda condicionada a disponer de datos suficientes; el ticket completo no se cierra hasta cumplir sus criterios.

## Decisiones pendientes para arrancar implementación

- ¿Qué preparación y qué insumos entran al piloto? ¿Cuál es la receta y rendimiento real esperado?
- ¿En qué unidades se compra, almacena, produce y vende? ¿Qué conversiones son confiables?
- ¿Quién registra recepción, tandas y merma, y cuándo? ¿Cada cuánto se cuenta?
- ¿Cuáles son mínimos y plazos de proveedor? ¿Qué sucede con compras editadas, devoluciones y pedidos cancelados o divididos?
- ¿Cuál es la sucursal piloto y fecha de corte para el conteo inicial? ¿Qué capacidad y fechas tendrá el sprint?

## Ajuste del MVP: conteo y reposición primero

La operación actual usa listas de faltantes y revisión visual al cierre. El MVP debe permitir delegar ese recorrido antes de automatizar compras, recetas o producción. Las listas PDF son insumos para conciliar nombres, no un catálogo definitivo. No se ha contrastado aún con datos reales de compras.

### Infraestructura válida para construir

- Catálogo de inventario vinculado cuando corresponda al artículo de compras existente, con nombre para proveedor, alias de búsqueda, categoría, unidad de conteo y estado activo. Revisar duplicados y presentaciones antes de vincular; no renombrar automáticamente.
- Configuración por sucursal y artículo: mínimo y objetivo opcionales, agrupación/proveedor preferido configurable. Mínimo desconocido no equivale a cero. Proveedor preferido no impide comprar a otros.
- Sesiones de conteo por sucursal, con responsable, fecha, estado y observaciones; líneas pendientes o revisadas con cantidad decimal o valoración visual (suficiente, pedir, urgente), sin convertir una estimación visual en una cantidad exacta. Conservar historial y corregir con trazabilidad.
- Vista táctil por categorías con captura rápida, filtros de pendientes y navegación sencilla; resumen de compra por proveedor o grupo con cantidades sugeridas solo si existen cantidad y objetivo comparables. Señalar mínimos, proveedores y objetivos pendientes.
- API con permisos, aislamiento por sucursal, validación de unidades e idempotencia para reintentos; migraciones Alembic y pruebas de permisos, sesiones, errores y concurrencia. No activar movimientos automáticos de compras o ventas en esta fase.
- Diseñar extensión posterior mediante movimientos trazables y referencias a compras, tandas y ventas; no presentar el último conteo como saldo en tiempo real. Resolver unidades y conversiones explícitamente antes de automatizar.

### Recopilación de datos reales

Para cada artículo: nombre de la lista, nombre del catálogo de compras y nombre de proveedor verificado; categoría; presentación de compra; unidad y forma de revisión; mínimo; objetivo; proveedor preferido; frecuencia y plazo de compra; responsable y observaciones. Marcar cada campo como pendiente cuando no se conozca. Revisar artículos duplicados, herramientas sin consumo recurrente y productos con distintas presentaciones. No inferir mínimos de compras históricas sin validar con operación.

Fuentes: ambas listas de faltantes aportadas por el usuario; catálogo e historial de compras de la sucursal cuando estén disponibles; revisión directa con quien realiza el conteo y con proveedores. La comparación con compras sigue pendiente: no se consultaron datos reales en esta planificación.

### Decisiones a validar

Sucursal piloto; reglas para corrección y cierre de conteo; si un artículo puede aparecer en varios grupos de compra; qué roles capturan y configuran; frecuencia y plazo por proveedor; equivalencias de presentación; niveles mínimos y objetivos. Priorizar una categoría o proveedor para calibrar el proceso antes de cargar el resto.

## Implementación inicial y límites

Se añadió `/inventario` para administración y compras: configuración manual por sucursal, sesiones de conteo, lecturas numéricas o visuales, y lista de compra agrupada por proveedor preferido. El proveedor se selecciona manualmente; la frecuencia de compra no implica preferencia y las tiendas de emergencia no se clasifican automáticamente. Los mínimos y objetivos no conocidos permanecen vacíos. Se puede cerrar un conteo con pendientes tras confirmación; las lecturas son aditivas y una corrección durante el conteo conserva la anterior. Tras cerrar, se inicia otro conteo para corregir.

Los artículos y umbrales mostrados en un conteo se consultan desde la configuración vigente, no son una fotografía histórica de configuración. Las lecturas guardan su unidad original; cambiar la unidad queda bloqueado cuando existen lecturas. No hay movimientos automáticos, carga masiva, integración con compras ni recetas. La autorización del personal distinto de administración/compras, los estándares operativos y la validación en tablet siguen pendientes. No se han importado listas ni datos de producción. VAL-287 conserva pendientes sus criterios de producción, ventas y conciliación.
