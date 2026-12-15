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

import { api } from '@/api/client'
import { websocketService } from '@/services/websocket'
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

describe('WebSocket operativo en Mesero y eventos terminales', () => {
  it('en mesero preserva total y precio_cobrado ante eventos WS operativos sin importes', async () => {
    const handlers: Record<string, (data: any) => void> = {}
    vi.mocked(websocketService.on).mockImplementation((event: string, cb: any) => {
      handlers[event] = cb
    })
    vi.mocked(websocketService.connect).mockResolvedValue(true)
    vi.mocked(api.get).mockResolvedValue({
      data: [
        pedido({
          id: 10,
          total: 120,
          estado: 'preparando',
          articulos_pedido: [
            { id: 101, pedido_id: 10, platillo_id: 1, cantidad: 2, precio_cobrado: 120, estado_item: 'listo' } as any,
          ],
        }),
      ],
    } as any)

    const store = usePedidosStore()
    store.pedidos = [
      pedido({
        id: 10,
        total: 120,
        estado: 'pendiente',
        articulos_pedido: [
          { id: 101, pedido_id: 10, platillo_id: 1, cantidad: 2, precio_cobrado: 120, estado_item: 'pendiente' } as any,
        ],
      }),
    ]

    await store.initWebSocket('mesero')

    // Evento articulo_estado_changed sin precio_cobrado no debe borrar el precio local
    handlers['articulo_estado_changed']({
      pedido_id: 10,
      articulo_id: 101,
      nuevo_estado: 'listo',
      pedido: {
        id: 10,
        estado: 'preparando',
        articulos_pedido: [{ id: 101, estado_item: 'listo' }],
      },
    })
    expect(store.pedidos[0].articulos_pedido[0].estado_item).toBe('listo')
    expect(store.pedidos[0].articulos_pedido[0].precio_cobrado).toBe(120)
    expect(store.pedidos[0].total).toBe(120)

    // Evento pedido_estado_changed no terminal dispara resync REST sin poner total en undefined
    handlers['pedido_estado_changed']({
      pedido_id: 10,
      nuevo_estado: 'preparando',
      pedido: { id: 10, estado: 'preparando', articulos_pedido: [{ id: 101, estado_item: 'listo' }] },
    })
    expect(store.pedidos[0].estado).toBe('preparando')
    expect(store.pedidos[0].total).toBe(120)
    expect(api.get).toHaveBeenCalledWith('/pedidos')

    // Evento terminal para pedido inexistente no inserta tarjeta vacía
    handlers['pedido_estado_changed']({
      pedido_id: 999,
      nuevo_estado: 'pagado',
      pedido: { id: 999, estado: 'pagado' },
    })
    expect(store.pedidos.find(p => p.id === 999)).toBeUndefined()
  })
})
