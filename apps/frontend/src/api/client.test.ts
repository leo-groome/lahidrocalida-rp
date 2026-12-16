import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { AxiosAdapter } from 'axios'

const mocks = vi.hoisted(() => ({ expireSession: vi.fn() }))
vi.mock('../stores/auth', () => ({ useAuthStore: () => ({ expireSession: mocks.expireSession }) }))
vi.mock('../utils/jwt', () => ({ isTokenExpired: () => false }))
vi.mock('../services/kdsDevice', () => ({ getKdsDeviceToken: () => null }))

const storage = new Map<string, string>()
vi.stubGlobal('localStorage', {
  getItem: (key: string) => storage.get(key) ?? null,
  setItem: (key: string, value: string) => storage.set(key, value),
})
const { api } = await import('./client')

beforeEach(() => {
  storage.clear()
  vi.clearAllMocks()
})

describe('401 y cambio de sesión', () => {
  it('no cierra una sesión nueva por la respuesta tardía de la sesión anterior', async () => {
    storage.set('token', 'anterior')
    let rechazar!: () => void
    let iniciada!: () => void
    const inicio = new Promise<void>(resolve => { iniciada = resolve })
    const adapter: AxiosAdapter = config => new Promise((_resolve, reject) => {
      rechazar = () => reject({ config, response: { status: 401 } })
      iniciada()
    })
    const solicitud = api.get('/pedidos', { adapter }).catch(() => undefined)
    await inicio
    storage.set('token', 'nueva')
    rechazar()
    await solicitud
    expect(mocks.expireSession).not.toHaveBeenCalled()
  })

  it('cierra la sesión vigente cuando su propia solicitud recibe 401', async () => {
    storage.set('token', 'vigente')
    const adapter: AxiosAdapter = config => Promise.reject({ config, response: { status: 401 } })
    await api.get('/pedidos', { adapter }).catch(() => undefined)
    expect(mocks.expireSession).toHaveBeenCalledOnce()
  })
})
