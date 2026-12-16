import { EstadoArticuloPedido, EstadoPedido } from '@/constants/estados'

/**
 * Etapa de cocina de un pedido para efectos de UI (qué botón mostrar en el
 * KDS). `Pedido.estado` es una sola columna: al pedir la cuenta
 * (CUENTA_SOLICITADA) se pierde la etapa de cocina previa
 * (pendiente/preparando/listo). Mientras no se separe en su propio campo, la
 * inferimos de los artículos restantes (ya sin entregados/bebidas) para que
 * cocina pueda seguir avanzando el pedido con los botones de siempre
 * (VAL-292).
 */
export function etapaCocina(
  estadoPedido: string,
  articulos: Array<{ estado_item: string }>
): string {
  if (estadoPedido !== EstadoPedido.CUENTA_SOLICITADA) return estadoPedido
  if (articulos.length === 0) return estadoPedido
  if (articulos.every(a => a.estado_item === EstadoArticuloPedido.PENDIENTE)) return EstadoPedido.PENDIENTE
  if (articulos.every(a => a.estado_item === EstadoArticuloPedido.LISTO)) return EstadoPedido.LISTO
  return EstadoPedido.PREPARANDO
}
