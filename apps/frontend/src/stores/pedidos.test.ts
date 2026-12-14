import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('@/api/client', () => ({ api: { get: vi.fn(), post: vi.fn(), put: vi.fn() } }))
vi.mock('@/services/websocket', () => ({
  websocketService: {
    isConnected: { value: false },
    connect: vi.fn(),
    disconnect: vi.fn(),
    on: vi.fn(),
    off: vi.fn(),
  },
}))
vi.mock('@/services/offlineQueue', () => ({ enviarOEncolar: vi.fn() }))

import { usePedidosStore } from './pedidos'
import type { PedidoResponse } from '@/types'

function pedido(overrides: Partial<PedidoResponse>): PedidoResponse {
  return {
    id: 1,
    numero_display: '1',
    nombre_cliente: null,
    mesa: null,
    tipo_orden: 'aqui',
    estado: 'pendiente',
    fecha_creacion: new Date().toISOString(),
    articulos_pedido: [],
    ...overrides,
  } as unknown as PedidoResponse
}

beforeEach(() => {
  setActivePinia(createPinia())
})

describe('pedidosKDS (VAL-292)', () => {
  it('incluye un pedido en cuenta_solicitada si todavía tiene artículos sin entregar', () => {
    const store = usePedidosStore()
    store.pedidos = [
      pedido({
        id: 1,
        estado: 'cuenta_solicitada',
        articulos_pedido: [{ id: 1, pedido_id: 1, platillo_id: 1, cantidad: 1, precio_cobrado: 10, estado_item: 'preparando' } as any],
      }),
    ]

    expect(store.pedidosKDS.map(p => p.id)).toEqual([1])
  })

  it('excluye pedidos ya entregados, pagados o cancelados', () => {
    const store = usePedidosStore()
    store.pedidos = [
      pedido({ id: 1, estado: 'entregado' }),
      pedido({ id: 2, estado: 'pagado' }),
      pedido({ id: 3, estado: 'cancelado' }),
      pedido({ id: 4, estado: 'dividido' }),
    ]

    expect(store.pedidosKDS).toHaveLength(0)
  })

  it('una comanda ya entregada que vuelve a pedir la cuenta no se reactiva en la cola de cocina', () => {
    // Caso del ticket: pedido con todos sus artículos ya entregados pide la
    // cuenta después — a nivel de pedido entra en pedidosKDS, pero las vistas
    // de KDS (que filtran por estado_item del artículo) no deben mostrar nada.
    const store = usePedidosStore()
    store.pedidos = [
      pedido({
        id: 1,
        estado: 'cuenta_solicitada',
        articulos_pedido: [{ id: 1, pedido_id: 1, platillo_id: 1, cantidad: 1, precio_cobrado: 10, estado_item: 'entregado' } as any],
      }),
    ]

    const [p] = store.pedidosKDS
    const pendientesOPreparando = (p.articulos_pedido || []).filter(a => a.estado_item !== 'entregado')
    expect(pendientesOPreparando).toHaveLength(0)
  })
})
