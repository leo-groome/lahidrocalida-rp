import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

const state = vi.hoisted(() => ({ guard: null as null | ((to: any) => Promise<any>) }))
vi.mock('vue-router', () => ({
  createWebHistory: vi.fn(),
  createRouter: () => ({
    beforeEach: (guard: (to: any) => Promise<any>) => { state.guard = guard },
    currentRoute: { value: { meta: { public: true } } },
    replace: vi.fn(),
  }),
}))
vi.mock('../api/client', () => ({ api: { get: vi.fn() } }))
vi.mock('../utils/jwt', () => ({ isTokenExpired: () => false, getSessionExpiration: () => Date.now() + 60000 }))

const storage = new Map<string, string>()
vi.stubGlobal('localStorage', {
  getItem: (key: string) => storage.get(key) ?? null,
  setItem: (key: string, value: string) => storage.set(key, value),
  removeItem: (key: string) => storage.delete(key),
})
const { api } = await import('../api/client')
const { useAuthStore } = await import('../stores/auth')
await import('./index')

const to = { fullPath: '/kds-manager', meta: { requiresAuth: true, modulo: 'cocina' } }

beforeEach(() => {
  storage.clear()
  vi.clearAllMocks()
  setActivePinia(createPinia())
})

describe('navegación entre módulos', () => {
  it.each([{ code: 'ECONNABORTED' }, { response: { status: 503 } }])(
    'conserva sesión y permisos verificados ante error temporal', async (error) => {
      const auth = useAuthStore()
      auth.token = 'jwt'
      auth.user = { id: 1, nombre: 'Ana', rol: 'mesero', activo: true, sucursal_id: 1, puede_cocina: true, puede_meseros: true, puede_caja: false, puede_compras: false, puede_inventario: false, puede_lista_compras: false }
      vi.mocked(api.get).mockRejectedValueOnce(error)
      expect(await state.guard!(to)).toBe(true)
      expect(auth.token).toBe('jwt')
    },
  )

  it('deniega el módulo revocado por el servidor', async () => {
    const auth = useAuthStore()
    auth.token = 'jwt'
    auth.user = { id: 1, nombre: 'Ana', rol: 'mesero', activo: true, sucursal_id: 1, puede_cocina: true, puede_meseros: true, puede_caja: false, puede_compras: false, puede_inventario: false, puede_lista_compras: false }
    vi.mocked(api.get).mockResolvedValueOnce({ data: { ...auth.user, puede_cocina: false } })
    expect(await state.guard!(to)).toEqual({ name: 'personal-hub' })
  })

  it('sin permisos previamente validados detiene la navegación ante error temporal', async () => {
    const auth = useAuthStore()
    auth.token = 'jwt'
    vi.mocked(api.get).mockRejectedValueOnce({ response: { status: 503 } })
    expect(await state.guard!(to)).toBe(false)
    expect(auth.token).toBe('jwt')
  })

  it('redirige al login cuando la sesión fue invalidada', async () => {
    const auth = useAuthStore()
    auth.token = 'jwt'
    vi.mocked(api.get).mockRejectedValueOnce({ response: { status: 401 } })
    expect(await state.guard!(to)).toEqual({ name: 'login', query: { redirect: '/kds-manager' } })
  })
})
