import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

const identity = vi.hoisted(() => ({ token: 'usuario-1' }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => identity }))
vi.mock('@/services/kdsDevice', () => ({ getKdsDeviceToken: () => null }))
vi.mock('@/api/client', () => ({ api: { get: vi.fn(), post: vi.fn(), put: vi.fn() } }))
vi.mock('@/services/offlineQueue', () => ({ enviarOEncolar: vi.fn() }))

class SocketFalso {
  static CONNECTING = 0
  static OPEN = 1
  static instances: SocketFalso[] = []
  readyState = SocketFalso.CONNECTING
  onopen: ((event: Event) => void) | null = null
  onclose: ((event: CloseEvent) => void) | null = null
  onmessage: ((event: MessageEvent) => void) | null = null
  onerror: (() => void) | null = null
  url: string
  send = vi.fn()
  close = vi.fn(() => { this.readyState = 3 })
  constructor(url: string) { this.url = url; SocketFalso.instances.push(this) }
  abrir() { this.readyState = SocketFalso.OPEN; this.onopen?.({} as Event) }
}

vi.stubGlobal('WebSocket', SocketFalso)
vi.stubGlobal('window', { setInterval, clearInterval, setTimeout, clearTimeout, addEventListener: vi.fn(), removeEventListener: vi.fn() })
vi.stubGlobal('document', { addEventListener: vi.fn(), removeEventListener: vi.fn() })
vi.stubGlobal('localStorage', { getItem: (key: string) => key === 'token' ? identity.token : null })

const { websocketService } = await import('./websocket')
const { usePedidosStore } = await import('@/stores/pedidos')

beforeEach(() => {
  setActivePinia(createPinia())
  SocketFalso.instances = []
  identity.token = 'usuario-1'
})
afterEach(() => websocketService.disconnect())

describe('cambio de canal WebSocket', () => {
  it('sustituye Cocina por Caja e ignora cierre y mensajes tardíos de Cocina', async () => {
    const store = usePedidosStore()
    const cocina = store.initWebSocket('kds')
    const socketCocina = SocketFalso.instances[0]
    socketCocina.abrir()
    expect(await cocina).toBe(true)
    const cierreTardio = socketCocina.onclose!
    const mensajeTardio = socketCocina.onmessage!

    const caja = store.initWebSocket('caja')
    const socketCaja = SocketFalso.instances[1]
    expect(socketCocina.close).toHaveBeenCalledOnce()
    expect(socketCaja.url).toContain('/ws/caja')
    socketCaja.abrir()
    expect(await caja).toBe(true)
    cierreTardio({ code: 4003, reason: 'revocado' } as CloseEvent)
    mensajeTardio({ data: JSON.stringify({ type: 'pedido_created', data: { pedido: { id: 99 } } }) } as MessageEvent)
    expect(store.authBlocked).toBe(false)
    expect(store.pedidos).toEqual([])
    expect(websocketService.isConnected.value).toBe(true)
  })

  it('cambia la conexión cuando cambia la identidad del mismo canal', async () => {
    const primero = websocketService.connect('caja')
    SocketFalso.instances[0].abrir()
    await primero
    const cierreAnterior = SocketFalso.instances[0].onclose!
    const revocado = vi.fn()
    websocketService.on('auth_revoked', revocado)
    identity.token = 'usuario-2'
    cierreAnterior({ code: 4003, reason: 'revocado' } as CloseEvent)
    expect(revocado).not.toHaveBeenCalled()
    const segundo = websocketService.connect('caja')
    expect(SocketFalso.instances[0].close).toHaveBeenCalledOnce()
    SocketFalso.instances[1].abrir()
    expect(await segundo).toBe(true)
    expect(SocketFalso.instances[1].send).toHaveBeenCalledWith(JSON.stringify({ type: 'auth', token: 'usuario-2' }))
    websocketService.off('auth_revoked', revocado)
  })
})
