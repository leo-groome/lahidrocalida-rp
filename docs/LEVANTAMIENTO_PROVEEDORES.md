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
