// @vitest-environment jsdom
import { flushPromises, shallowMount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import InventarioView from './InventarioView.vue'

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }))
vi.mock('@/api/client', () => ({ default: api }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ role: 'administrador' }) }))

describe('entrada a inventario', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.get.mockImplementation((url: string) => {
      if (url === '/inventario/categorias') return Promise.resolve({ data: [] })
      if (url === '/inventario/conteos') return Promise.resolve({ data: [] })
      throw new Error(`Petición inesperada: ${url}`)
    })
  })

  it('espera al botón para iniciar un conteo', async () => {
    api.post.mockResolvedValue({ data: { id: 42 } })
    api.get.mockImplementation((url: string) => {
      if (url === '/inventario/categorias' || url === '/inventario/conteos') return Promise.resolve({ data: [] })
      if (url === '/inventario/conteos/42') return Promise.resolve({ data: { id: 42, cerrado: false, articulos: [] } })
      throw new Error(`Petición inesperada: ${url}`)
    })
    const view = shallowMount(InventarioView, { global: { stubs: ['router-link'] } })
    await flushPromises()
    expect(api.post).not.toHaveBeenCalled()
    const button = view.findAll('button').find(b => b.text() === 'Iniciar conteo')
    expect(button).toBeDefined()
    await button!.trigger('click')
    await flushPromises()
    expect(api.post).toHaveBeenCalledOnce()
    expect(api.post).toHaveBeenCalledWith('/inventario/conteos', { client_request_id: expect.any(String) })
    expect(api.get).toHaveBeenCalledWith('/inventario/conteos/42')
    view.unmount()
  })
})
