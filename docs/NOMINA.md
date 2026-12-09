# Nómina: reglas, pagos y casos de referencia

> Estado: implementación del PR #29 / VAL-274, en borrador. Describe el código de esa rama y las decisiones operativas documentadas; no confirma despliegue ni cumplimiento laboral. Los casos históricos son referencias, no autorizaciones para modificar datos reales.

## Periodo y configuración

La semana de nómina va de martes a lunes. Una jornada operativa va de 05:00 a 05:00, de modo que una salida después de medianoche pertenece a la jornada de la entrada. En **Usuarios → Configurar → Pago**, el administrador configura tarifa por hora normal, tarifa por hora extra y duración de jornada; en **Horario** configura los días y horas de entrada y salida previstos. Hay tres modalidades:

- **Por hora**, modalidad existente: calcula el importe según horas trabajadas y extras por duración de jornada.
- **Base semanal fija**, opcional: usa una cantidad semanal explícita, no reconstruida a partir de la tarifa por hora. Ejemplo: Empleado A, $2,200 por semana.
- **Base diaria**, opcional: usa una cantidad por jornada válida. El monto puede acumularse para pagar varias jornadas juntas o pagarse parcialmente durante la semana. La tarifa diaria y las tarifas por hora se configuran por separado; no se deduce la base diaria de la tarifa horaria.

Solo puede haber una base fija activa: semanal o diaria. Los empleados sin base fija conservan el cálculo por hora. Un empleado sin tarifas configuradas no aparece calculado en nómina. Las bases actuales son un único importe por empleado: **no se puede configurar un importe diario diferente para cada día**.

## Cálculo con base fija

Se conservan las checadas originales; el cálculo compara la entrada con el horario previsto. Se redondea la entrada a la media hora más cercana: minutos anteriores a `:15` bajan a `:00`; desde `:15` hasta antes de `:45` pasan a `:30`; después de `:45` pasan a la hora siguiente. La entrada exactamente en `:45:00` queda bloqueada para revisión: ese empate no está definido. El ejemplo `15:15 → 15:30` sí está confirmado. El ejemplo original del ticket que espera tres horas extra para `13:15` frente a `16:00` no coincide con la regla actual: esta redondea a `13:30` y produce 2.5 horas; queda pendiente conciliar ese criterio.

Las entradas anticipadas generan horas extra; las tardías, retrasos. Primero se compensan unas contra otros dentro del cálculo pendiente. Las horas extra netas se multiplican por la tarifa extra configurada; si el retraso supera las extras, el saldo se descuenta de la base a la tarifa normal configurada. A la base se suman las extras y bonos, y se restan los descuentos por retraso y ajustes. El resultado mínimo es $0. Las tarifas configuradas son datos independientes de la base y deben revisarse por empleado.

Para base semanal, el cálculo exige las checadas de los días previstos y se puede pagar a partir del último día programado. Para tarifa diaria, la base es **tarifa × jornadas válidas pendientes**; no marca automáticamente como falta un día programado sin asistencia, porque la persona puede acudir solo algunos días. En ambos casos el pago por base fija no proyecta una entrada abierta: requiere salida confirmada.

El acuerdo operativo comunicado es pagar el turno completo aunque una salida sea algo anterior al cierre y no sumar automáticamente una salida poco posterior. Si la salida supera en más de una hora la salida programada, el sistema la bloquea para revisión; no determina automáticamente cuánto pagar después del cierre. No hay horario de salida programado para un día fuera de horario, por lo que esa comparación tampoco se calcula automáticamente.

## Jornadas fuera del horario y excepciones

Con **tarifa diaria**, una jornada válida en un día no programado cuenta como un día con su tarifa diaria y se muestra como **Fuera de horario**. No hace falta cambiar el horario habitual. Como no hay hora prevista ese día, el sistema no infiere retraso ni extras por entrada y muestra un aviso para que el administrador revise y, si corresponde, capture un ajuste. Esto no significa que una eventual hora extra desaparezca: su revisión y tratamiento laboral siguen pendientes.

La implementación bloquea el pago de una línea con asistencia abierta, salida automática o pendiente de revisión, duración inferior a una hora o superior al máximo de jornada configurado, varias checadas en una jornada, otra checada en una jornada ya pagada, entrada exactamente en el empate `:45`, salida mayor a una hora después del horario previsto, o fecha futura. En base semanal, también bloquea una checada en día sin horario y los días programados sin checada. La resolución de estas excepciones desde el propio flujo de nómina todavía no está implementada. Una salida automática no es una salida real confirmada.

El formulario permite bonos, descuentos y motivo. La decisión operativa acordada es explicar los ajustes y conservar su trazabilidad; **el motivo aún no se valida como obligatorio**. Antes de pagar, el administrador debe revisar explícitamente el cálculo y el motivo de cualquier ajuste. El flujo actual no permite convertir desde nómina una jornada sin checada en asistencia confirmada.

## Pago y pagos parciales

En **Recursos Humanos → empleado → Pagar nómina** se muestran las fechas, entradas, salidas y horas. El administrador elige efectivo o tarjeta/transferencia; si el efectivo sale de caja, debe haber turno activo. Se solicita PIN de administrador y se genera un gasto de nómina.

Con base semanal o pago por hora, la línea pagada queda congelada. Con tarifa diaria se pueden pagar todas las jornadas pendientes juntas o hacer pagos parciales. Ejemplo: se liquida el miércoles por $300; si después la persona cubre el sábado, la pantalla muestra el miércoles como **Pagado** y deja el sábado pendiente por otros $300. El gasto queda vinculado a cada jornada liquidada para evitar volver a incluirla. Un reintento inmediato sin jornadas nuevas no genera otro gasto.

Para tarifa diaria, cada confirmación incluye una clave única, el importe, la lista de checadas pendientes y una huella de la información mostrada y sus reglas. El servidor bloquea las filas relevantes, vuelve a calcular y rechaza el pago si cambió la información; el gasto se vincula exactamente a las checadas confirmadas. Un reintento de la misma operación devuelve el resultado original incluso si después aparece otra jornada; una clave reutilizada con otros datos se rechaza. Una jornada ya pagada no admite la confirmación de salida desde asistencia: requiere un procedimiento de corrección auditado. La interfaz conserva temporalmente la operación sin el PIN para permitir reintentar ante un error de conexión. Esta protección específica se aplica a pagos con tarifa diaria; los pagos de otras modalidades conservan su flujo anterior. Cada pago parcial compensa retrasos y extras de las jornadas pendientes incluidas en ese pago; no vuelve a compensarlos contra jornadas ya liquidadas.

La semana con tarifa diaria permanece editable para permitir nuevos pagos. Si una semana ya contiene jornadas pagadas con tarifa diaria y se cambia al esquema semanal o por hora, se bloquea el cálculo de esa semana hasta restaurar la modalidad diaria. Los saldos y los ajustes no constituyen por sí solos un recibo de nómina ni una validación fiscal o laboral.

## Casos confirmados y límites de la implementación

Los casos están anonimizados y conservan los importes y horarios de referencia. La semana de referencia es **1–7 de diciembre de 2026**, salvo donde se indique una simulación; no se alteraron pagos históricos en producción.

| Caso | Referencia confirmada | Situación en el flujo |
|---|---|---|
| Empleado A | Base $2,200 + 15 h extra × $80 = **$3,400**. | Caso de base semanal comprobado en prueba local y backend con datos de prueba. La tarifa extra usada para el caso es $80, independiente de cualquier configuración previa de producción. |
| Empleado B | Base $2,200; 5.5 h extra menos 0.5 h de retraso = 5 h × $80; total **$2,600**. | La compensación evita descontar el mismo retraso dos veces. |
| Empleado C | 4 días × $315 = $1,260; retraso neto 1.5 h × $40 = $60; resultado corregido **$1,200**. Pago histórico declarado: $1,180. | La diferencia de $20 queda separada del cálculo corregido; no consta que se haya pagado. |
| Empleado D | 3 días × $315 + 3.5 h extra × $40 = **$1,085**. | El domingo tiene salida automática: la implementación bloquea el pago hasta confirmar o resolver la asistencia, aunque el cálculo por entradas aislado reproduzca el importe. |
| Empleado E | Sábado y domingo, $250 por día: **$500**. Entradas 15:06 y 14:51, horario 15:00. | Ambas entradas redondean a 15:00. El importe diario es fijo por empleado; revisar las tarifas configuradas y salidas reales. |
| Empleado F | Sábado: $300, entrada 15:16, horario 15:00. Se pagó completo. | La regla general calcula 0.5 h de retraso; el pago completo histórico requiere un ajuste explícito, no una tolerancia permanente. |
| Empleado G | Domingo: $300, entrada 15:33, horario 15:00; se pagó completo. | El pago completo histórico requiere revisar y, cuando corresponda, ajustar el cálculo; no implica exención automática de retrasos. |
| Empleado H | Mar–vie $200 por día y sábado $400: **$1,200** pagados completos. | No se pueden configurar importes distintos por día; además una salida automática requiere revisión. Las llegadas tardías históricas no definen una excepción permanente. |
| Empleado I | Tres días declarados × $300 = **$900** pagados; faltan entradas fiables. | No se deben inventar checadas: falta una forma de reconocer días declarados y autorizados con motivo y trazabilidad. |

También se probó una **simulación**, no una reproducción histórica: Empleado F con dos jornadas normales de $300 acumula $600; con una, $300 sin falta por el otro día. Otra prueba paga una jornada el miércoles y otra el sábado por separado. Empleado G tiene en la instancia local una jornada simulada fuera de horario de 15:00 a 23:59 con $300 pendientes.

## Pendientes antes de producción

1. Resolver asistencias faltantes, automáticas, múltiples y otras excepciones desde la revisión de nómina, con motivo y auditoría; sin inventar marcas.
2. Soportar tarifas que cambian por día o turno y permitir los ajustes por caso acordados con el usuario.
3. Mostrar el desglose diario de reglas de base fija, entradas redondeadas, retrasos y extras, y conservar el cálculo y los ajustes de cada pago parcial de forma verificable.
4. Revisar la concurrencia de edición de ajustes y los cambios de configuración o asistencia después de pagar; evaluar la protección de confirmación e idempotencia para las modalidades distintas a tarifa diaria.
5. Definir los empates `:45`, descansos, salidas excepcionales y demás reglas no resueltas; validar con asesoría laboral el tratamiento de jornada, horas extra y descuentos.
6. Revisar la migración y el comportamiento en PostgreSQL con datos representativos, pruebas completas y autorización antes de promover a producción.
