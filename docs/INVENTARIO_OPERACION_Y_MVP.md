# Inventario: operación actual, MVP y evolución

Actualizado el 30 de diciembre de 2026. Documento de trabajo de [VAL-287](https://linear.app/valtaoperative/issue/VAL-287/inventario-conectar-compras-produccion-y-ventas-para-medir-merma-y); [VAL-290](https://linear.app/valtaoperative/issue/VAL-290/inventario-registrar-temperaturas-para-control-de-calidad) y [VAL-291](https://linear.app/valtaoperative/issue/VAL-291/pedidos-registrar-y-consultar-la-comida-del-personal) son iniciativas relacionadas.

## Estado real y objetivo

Hoy el responsable revisa visualmente las existencias al cierre con dos listas de faltantes y decide compras según su experiencia; no hay control sistemático de stock. El sistema de producción ya registra proveedores, artículos y gastos de compra, pero no descuenta inventario por compras o ventas. Se consultaron 244 gastos directos entre enero y diciembre de 2026: hay inconsistencias de cantidades y unidades; la frecuencia no determina el proveedor preferido. Los PDF son listas de revisión, no catálogo definitivo.

La primera fase de inventario está implementada únicamente en un worktree local, sin commit, despliegue ni datos reales cargados. Permite configurar artículos y mínimos por sucursal, sesiones y lecturas numéricas o visuales, historial y lista por proveedor seleccionado. El agente implementador reportó 352 pruebas backend aprobadas, 10 omitidas, 120 pruebas frontend, typecheck, build y migración en PostgreSQL vacío; falta revisión independiente y validación en tablet. El acceso implementado es para administración y compras; ampliar permisos requiere definirlos.

Objetivo: delegar un conteo intuitivo por categorías en tablet, identificar mínimos y agrupar pedidos por proveedor. El último conteo es una observación, no stock en tiempo real. Después conectar compras recibidas, producción por tandas, recetas, ventas y merma con trazabilidad y sin doble descuento. La regla del maíz con un bowl es una necesidad operativa documentada, no una alerta implementada.

## Datos operativos confirmados y pendientes

# Levantamiento de proveedores de inventario

Información confirmada por el usuario; pendiente conciliar con catálogo y validar unidades y mínimos. No modifica producción.

- **Delencur Curtidos:** proveedor de productos curtidos.
- **Tortillería La Fe en Dios:** proveedor de tortilla.
- **Jaguar del Centro:** proveedor de desechables.
- **Mario's Fruits:** proveedor de verdura; no apareció asociado a gastos directos en la consulta realizada.
- **Alpura:** crema. **Sopes Mercado Bonanza:** sopes. **Tostadas Montoya:** tostadas. **Distribuidora Roca:** pollo.
- **Jerezana:** tienda de emergencia sin entrega; se busca dejar de depender de ella. **Especias San José:** sin entrega; probablemente será reemplazado. No inferir proveedor preferido por frecuencia histórica.

## Cafira

Proveedor principal de carne; entrega lunes a domingo y se prefiere pedir con un día de anticipación. Nombres del catálogo actual usados como alias:

| Alias actual | Nombre para pedir | Observación |
|---|---|---|
| Cerdo | Pierna combo | Pedido habitual: tres piernas fileteadas; el proveedor conoce la preparación. |
| Hueso Tuetanero | Hueso tuetanero de cerdo | Requisito de 5 kg por tanda de maíz confirmado; presentación pendiente. |
| Manteca | Manteca | Cubeta de 15 kg; pedir al quedar 1/4. |
| Prensado | Chicharrón prensado en cubos | Pendiente confirmar presentación y mínimo. |

Tres piernas es una cantidad habitual de pedido, no un mínimo ni una equivalencia conocida en kg. Pendiente definir cómo se cuenta la pierna al cierre, cuándo se pide y cuántas unidades quedan hasta la entrega.

### Operación de pierna combo

Se piden tres piernas y el proveedor cobra según peso. Llegan fileteadas en chuletas grandes, se guardan en bolsas congeladas y normalmente se prepara una bolsa diaria; en fin de semana a veces dos. Una bolsa contiene una chuleta o, según tamaño, dos. El usuario estima una tanda en unos 3 kg y también mencionó unos 2 kg por unidad; falta aclarar a qué unidad se refiere cada peso antes de establecer equivalencias. No convertir piernas, chuletas, bolsas o kg automáticamente. Pendientes: número habitual de bolsas por pedido y mínimo de bolsas al cierre que activa reposición.

**Hipótesis del usuario, pendiente de confirmar con cocina:** se usa aproximadamente una bolsa al día y un pedido de tres piernas produce unas 8–9 bolsas. El usuario no cocina y no dispone del dato exacto. Investigar con cocina: contar bolsas obtenidas en el próximo pedido, peso aproximado por bolsa, consumo diario y de fin de semana, y definir mínimo de seguridad considerando un día de anticipación. No usar esta hipótesis como mínimo configurado hasta validarla.

### Pedido habitual semanal confirmado

El usuario suele hacer un pedido casi semanal, con variación según la semana; generalmente dura una semana completa:

| Producto | Pedido habitual | Presentación / unidad |
|---|---:|---|
| Pierna combo | 3 | piernas fileteadas, cobradas por peso |
| Manteca | 1 | cubeta de 15 kg |
| Hueso tuetanero de cerdo | 10 kg | presentación por confirmar |
| Chicharrón prensado en cubos | 1 kg | presentación por confirmar |

Estas cantidades son referencia de compra, no mínimos. Confirmar con cocina consumo y existencias que disparan el pedido; no asumir que el pedido y el mínimo son iguales.

**Momento del pedido:** normalmente a inicios de semana, sin día fijo; se ajusta según existencias observadas. Si se agota antes, puede hacerse un segundo pedido el viernes o sábado. La interfaz no debe imponer un día fijo ni impedir pedidos adicionales.

**Mínimo confirmado — manteca:** al quedar 1/4 de cubeta se debe pedir otra. La cubeta completa contiene 15 kg; 1/4 equivale aproximadamente a 3.75 kg solo como referencia matemática: la revisión real es visual. Pedido habitual: una cubeta de 15 kg. Pendiente verificar si se manejan varias cubetas abiertas o cerradas a la vez.

**Hueso y maíz:** se cuecen juntos; la proporción habitual indicada es 5 kg de hueso tuetanero de cerdo por 12 kg de maíz pozolero. La necesidad depende de si se va a preparar una tanda de maíz y si hay hueso suficiente. Pedido habitual 10 kg, equivalente aritméticamente a dos tandas bajo esa proporción; la frecuencia de producción varía; se requieren al menos 5 kg para una tanda. No activar descuento automático de receta en el MVP.

**Proceso actual de maíz:** se cuece cuando se observa que hace falta, sin frecuencia fija. La decisión depende de revisión visual y conocimiento del personal. Mejora pendiente: documentar quién revisa, cómo identifica la necesidad, cuánto maíz preparado queda, tiempo de preparación y margen necesario para planear la siguiente tanda; validar con cocina antes de establecer mínimos o horarios. Relacionar la disponibilidad de hueso con las tandas previstas. No asumir frecuencia ni automatizar consumos sin datos reales.

**Maíz cocido:** una tanda suele durar aproximadamente 4–5 días; puede utilizarse el mismo día y el sobrante se refrigera. Es estimación operativa, no garantía de conservación. Investigar con cocina rendimiento real, cantidad restante que dispara una nueva cocción, tiempo para preparar y práctica de fechado y conservación antes de definir estándares.

**Unidad operativa del maíz cocido:** se almacena en recipientes grandes y se revisa contando bowls de maíz cocido. Los tamaños son parecidos; falta confirmar cuántos bowls rinde una tanda. Un bowl restante dispara la siguiente preparación. No asumir equivalencia en kg.

**Bowls:** son casi del mismo tamaño, aunque algunos son un poco más grandes; el conteo por bowl es aproximado y no representa un volumen exacto estandarizado.

**Punto de acción confirmado — maíz cocido:** cuando queda aproximadamente un bowl, hay que iniciar la nixtamalización. Se comienza la noche anterior; al día siguiente se limpia el maíz y se pone a cocer. El proceso completo tarda aproximadamente 16 horas. Es un insumo crítico que requiere vigilancia estrecha. Este umbral dispara producción/preparación, no una compra automática; verificar también disponibilidad de maíz crudo y hueso. Pendiente validar con cocina horas exactas, rendimiento y cobertura de un bowl en días de alta demanda.

**Requisitos mínimos confirmados para una tanda de maíz:** mantener disponibles 12 kg de maíz crudo, 5 kg de hueso tuetanero de cerdo y 500 g de cal. Revisar los tres antes de la preparación nocturna. Estos son requisitos para una tanda, no cantidades de pedido ni garantía de cobertura durante el plazo de entrega. Al quedar un bowl de maíz cocido, iniciar nixtamalización y verificar insumos; destacar cualquier insumo insuficiente. Pendiente validar presentación de la cal y cómo se registra su unidad.

## Tortillería La Fe en Dios — tortillas

Proveedor habitual; se pide aproximadamente dos veces por semana. Cada pedido habitual contiene:

| Producto para pedir | Cantidad habitual | Uso |
|---|---:|---|
| Tortilla amarilla número 14 | 2 kg | Exclusivamente tacos de papa. |
| Tortilla amarilla número 16 | 8 kg | Enchiladas y flautas de pollo o cerdo. |

Mantener ambos productos separados en inventario y lista de compra. Pendientes: mínimos y forma de conteo de cada una y días de entrega. La correspondencia de nombres y la anticipación se confirmaron más abajo. Cantidades habituales no son mínimos.

**Correspondencia confirmada con catálogo:** tortilla para taco = amarilla núm. 14; tortilla enchilada = amarilla núm. 16. Mantener nombres de pedido y alias.

**Consumo aproximado indicado:** para una preparación de tacos de papa se usa 1 kg de núm. 14, aproximadamente cada dos días. Para flautas de cerdo y pollo se usan en conjunto unos 3 kg de núm. 16, también aproximadamente cada dos días; se dejan 3 kg de núm. 16 para enchiladas. Los 3 kg son lo que suele quedar tras preparar flautas; las cifras son aproximadas y no autorizan descuentos automáticos.

**Aclaración confirmada:** los 3 kg de tortilla núm. 16 para enchiladas son la cantidad que normalmente queda después de preparar flautas; no se han definido como reserva mínima permanente. El mínimo que activa compra sigue pendiente.

**Entrega y anticipación — Tortillería La Fe en Dios:** para emergencias se puede pedir por la mañana y recibir el mismo día; se prefiere pedir con al menos un día de anticipación. La entrega el mismo día es respaldo, no la regla normal de planificación. Mínimos de cada tortilla pendientes de definir.


---

# Sprint: piloto de inventario y recetas

Base de planificación: [VAL-287](https://linear.app/valtaoperative/issue/VAL-287/inventario-conectar-compras-produccion-y-ventas-para-medir-merma-y) y su [propuesta](https://linear.app/valtaoperative/document/propuesta-inventario-de-materias-primas-produccion-y-merma-092401e9c34c). Piloto propuesto: maíz pozolero, por ser el insumo crítico con umbral de reposición ya identificado (un bowl de maíz cocido restante). Pendiente de confirmar con cocina y compras antes de iniciar implementación de los pasos 2–6; la duración del sprint sigue sin definir.

## Piloto maíz — guía de entrevista con cocina

Preguntas a resolver con quien cuece el maíz antes de fijar receta, unidades o mínimos. No convertir ninguna cifra de aquí en regla hasta confirmarla.

**Receta y rendimiento**
- ¿Cuántos bowls de maíz cocido rinde una tanda completa (12 kg maíz crudo + 5 kg hueso tuetanero + 500 g cal)? ¿Varía por tamaño de bowl?
- ¿El rendimiento cambia si se agrega menos hueso del habitual o si el maíz crudo disponible es menor a 12 kg?
- Confirmar las 16 horas del proceso (remojo nocturno + cocción al día siguiente): ¿tiempo real de inicio a bowl listo?
- ¿Cómo se fecha y conserva el sobrante refrigerado? ¿Cuántos días dura en la práctica, no en estimación?

**Unidad de conteo**
- ¿El bowl es la unidad real de conteo o hay una más chica/grande que use cocina (ej. medio bowl)?
- ¿Los bowls son intercambiables entre sí para efectos de conteo, o hay que estandarizar a uno solo antes de confiar en el número?
- Maíz crudo, hueso tuetanero y cal: ¿en qué presentación y unidad se cuentan hoy (costal, kg, bolsa)? La cal en particular no tiene presentación confirmada.

**Disparador de producción**
- ¿Quién decide "queda un bowl, hay que nixtamalizar" — es siempre la misma persona? ¿Lo anota en algún lado hoy?
- ¿Un bowl de margen alcanza en días de alta demanda (fin de semana) o se necesita más colchón esos días?
- ¿Se ha quedado alguna vez sin maíz cocido antes de que la tanda nueva estuviera lista? ¿Qué pasó?

**Insumos dependientes**
- Antes de nixtamalizar, ¿se revisa que haya 12 kg de maíz crudo, 5 kg de hueso y 500 g de cal disponibles, o se descubre a medio proceso que falta algo?
- Hueso tuetanero viene de Cafira (pedido semanal, 10 kg): ¿ese pedido siempre alcanza para las tandas de la semana o a veces se pide maíz sin tener hueso confirmado?

**Responsable y frecuencia de conteo**
- ¿Quién va a contar bowls de maíz cocido y materia prima cruda para el piloto, y con qué frecuencia (diario, por turno)?
- ¿Esa persona ya cuenta algo hoy de forma informal que se pueda reusar como punto de partida?

**Sucursal y corte**
- ¿Cuál sucursal corre el piloto?
- ¿Fecha y hora de corte para el conteo inicial (maíz crudo, hueso, cal y bowls de maíz cocido en existencia en ese momento)?

Respuestas de esta guía alimentan directamente el paso 1 de la secuencia propuesta abajo; sin ellas no se debe fijar receta, unidad ni mínimo del piloto.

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

- ¿Qué preparación y qué insumos entran al piloto? Propuesta: maíz pozolero (maíz crudo, hueso tuetanero, cal → maíz cocido). Confirmar con cocina usando la guía de entrevista de arriba antes de fijar receta y rendimiento.
- ¿En qué unidades se compra, almacena, produce y vende? ¿Qué conversiones son confiables?
- ¿Quién registra recepción, tandas y merma, y cuándo? ¿Cada cuánto se cuenta?
- ¿Cuáles son mínimos y plazos de proveedor? ¿Qué sucede con compras editadas, devoluciones y pedidos cancelados o divididos?
- ¿Cuál es la sucursal piloto y fecha de corte para el conteo inicial? ¿Qué capacidad y fechas tendrá el sprint?

## Ajuste del MVP: conteo y reposición primero

La operación actual usa listas de faltantes y revisión visual al cierre. El MVP debe permitir delegar ese recorrido antes de automatizar compras, recetas o producción. Las listas PDF son insumos para conciliar nombres, no un catálogo definitivo. Se consultó el historial de gastos directos; la conciliación artículo por artículo sigue pendiente.

### Infraestructura válida para construir

- Catálogo de inventario vinculado cuando corresponda al artículo de compras existente, con nombre para proveedor, alias de búsqueda, categoría, unidad de conteo y estado activo. Revisar duplicados y presentaciones antes de vincular; no renombrar automáticamente.
- Configuración por sucursal y artículo: mínimo y objetivo opcionales, agrupación/proveedor preferido configurable. Mínimo desconocido no equivale a cero. Proveedor preferido no impide comprar a otros.
- Sesiones de conteo por sucursal, con responsable, fecha, estado y observaciones; líneas pendientes o revisadas con cantidad decimal o valoración visual (suficiente, pedir, urgente), sin convertir una estimación visual en una cantidad exacta. Conservar historial y corregir con trazabilidad.
- Vista táctil por categorías con captura rápida, filtros de pendientes y navegación sencilla; resumen de compra por proveedor o grupo con cantidades sugeridas solo si existen cantidad y objetivo comparables. Señalar mínimos, proveedores y objetivos pendientes.
- API con permisos, aislamiento por sucursal, validación de unidades e idempotencia para reintentos; migraciones Alembic y pruebas de permisos, sesiones, errores y concurrencia. No activar movimientos automáticos de compras o ventas en esta fase.
- Diseñar extensión posterior mediante movimientos trazables y referencias a compras, tandas y ventas; no presentar el último conteo como saldo en tiempo real. Resolver unidades y conversiones explícitamente antes de automatizar.

### Recopilación de datos reales

Para cada artículo: nombre de la lista, nombre del catálogo de compras y nombre de proveedor verificado; categoría; presentación de compra; unidad y forma de revisión; mínimo; objetivo; proveedor preferido; frecuencia y plazo de compra; responsable y observaciones. Marcar cada campo como pendiente cuando no se conozca. Revisar artículos duplicados, herramientas sin consumo recurrente y productos con distintas presentaciones. No inferir mínimos de compras históricas sin validar con operación.

Fuentes: ambas listas de faltantes aportadas por el usuario; catálogo e historial de compras de la sucursal cuando estén disponibles; revisión directa con quien realiza el conteo y con proveedores. Se consultaron 244 gastos directos; falta conciliar y validar artículos, unidades y proveedores.

### Decisiones a validar

Sucursal piloto; reglas para corrección y cierre de conteo; si un artículo puede aparecer en varios grupos de compra; qué roles capturan y configuran; frecuencia y plazo por proveedor; equivalencias de presentación; niveles mínimos y objetivos. Priorizar una categoría o proveedor para calibrar el proceso antes de cargar el resto.

## Implementación inicial y límites

Se añadió `/inventario` para administración y compras: configuración manual por sucursal, sesiones de conteo, lecturas numéricas o visuales, y lista de compra agrupada por proveedor preferido. El proveedor se selecciona manualmente; la frecuencia de compra no implica preferencia y las tiendas de emergencia no se clasifican automáticamente. Los mínimos y objetivos no conocidos permanecen vacíos. Se puede cerrar un conteo con pendientes tras confirmación; las lecturas son aditivas y una corrección durante el conteo conserva la anterior. Tras cerrar, se inicia otro conteo para corregir.

Los artículos y umbrales mostrados en un conteo se consultan desde la configuración vigente, no son una fotografía histórica de configuración. Las lecturas guardan su unidad original; cambiar la unidad queda bloqueado cuando existen lecturas. No hay movimientos automáticos, carga masiva, integración con compras ni recetas. La autorización del personal distinto de administración/compras, los estándares operativos y la validación en tablet siguen pendientes. No se han importado listas ni datos de producción. VAL-287 conserva pendientes sus criterios de producción, ventas y conciliación.
