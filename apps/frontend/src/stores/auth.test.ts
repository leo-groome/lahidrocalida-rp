import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('../api/client', () => ({ api: { get: vi.fn() } }))
vi.mock('../utils/jwt', () => ({ isTokenExpired: vi.fn(() => false), getSessionExpiration: vi.fn(() => Date.now() + 60000) }))
vi.mock('../router', () => ({ router: { currentRoute: { value: { meta: { public: true } } }, replace: vi.fn() } }))

const storage = new Map<string, string>()
vi.stubGlobal('localStorage', {
  getItem: (key: string) => storage.get(key) ?? null,
  setItem: (key: string, value: string) => storage.set(key, value),
  removeItem: (key: string) => storage.delete(key),
})

import { api } from '../api/client'
import type { Usuario } from './auth'
const { useAuthStore } = await import('./auth')

const usuario: Usuario = {
  id: 1, nombre: 'Ana', rol: 'mesero', activo: true, sucursal_id: 1,
  puede_meseros: true, puede_cocina: true, puede_caja: false, puede_compras: false, puede_inventario: false, puede_lista_compras: false,
}

beforeEach(() => {
  storage.clear()
  vi.clearAllMocks()
  setActivePinia(createPinia())
})

describe('revalidación de permisos', () => {
  it.each([{ code: 'ECONNABORTED' }, { response: { status: 503 } }])(
    'conserva sesión y permisos ante un error transitorio', async (error) => {
      const auth = useAuthStore()
      auth.token = 'jwt'
      auth.user = usuario
      storage.set('token', 'jwt')
      vi.mocked(api.get).mockRejectedValueOnce(error)
      await auth.fetchMe()
      expect(auth.token).toBe('jwt')
      expect(auth.tieneAcceso('cocina')).toBe(true)
      expect(storage.get('token')).toBe('jwt')
    },
  )

  it('aplica los permisos actualizados al consultar la cuenta', async () => {
    const auth = useAuthStore()
    auth.token = 'jwt'
    auth.user = usuario
    vi.mocked(api.get).mockResolvedValueOnce({ data: { ...usuario, puede_cocina: false } })
    await auth.fetchMe()
    expect(auth.tieneAcceso('cocina')).toBe(false)
    expect(auth.tieneAcceso('mesero')).toBe(true)
  })

  it.each([{ status: 401 }, { status: 400, data: { detail: 'Usuario inactivo' } }])(
    'elimina la sesión cuando la cuenta o credencial fue invalidada', async (response) => {
      const auth = useAuthStore()
      auth.token = 'jwt'
      auth.user = usuario
      storage.set('token', 'jwt')
      vi.mocked(api.get).mockRejectedValueOnce({ response })
      await auth.fetchMe()
      expect(auth.token).toBeNull()
      expect(auth.user).toBeNull()
      expect(storage.has('token')).toBe(false)
    },
  )
})
