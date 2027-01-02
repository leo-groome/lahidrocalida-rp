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

it('permite recuperar la carga después de un error transitorio', async () => {
  vi.clearAllMocks()
  api.get.mockRejectedValueOnce(new Error('sin conexión'))
  api.get.mockResolvedValue({ data: [] })
  const view = shallowMount(InventarioView, { global: { stubs: ['router-link'] } })
  await flushPromises()
  expect(view.get('[role="alert"]').text()).toContain('Reintentar')
  await view.findAll('button').find(b => b.text() === 'Reintentar')!.trigger('click')
  await flushPromises()
  expect(view.find('[role="alert"]').exists()).toBe(false)
  expect(view.findAll('button').find(b => b.text() === 'Iniciar conteo')!.attributes('disabled')).toBeUndefined()
  view.unmount()
})

it('conserva la clave de inicio tras una respuesta perdida', async () => {
  vi.clearAllMocks()
  api.get.mockImplementation((url: string) => Promise.resolve({ data: url === '/inventario/conteos/42' ? { id: 42, cerrado: false, articulos: [] } : [] }))
  api.post.mockRejectedValueOnce(new Error('respuesta perdida')).mockResolvedValueOnce({ data: { id: 42 } })
  const view = shallowMount(InventarioView, { global: { stubs: ['router-link'] } })
  await flushPromises()
  await view.findAll('button').find(b => b.text() === 'Iniciar conteo')!.trigger('click')
  await flushPromises()
  await view.findAll('button').find(b => b.text() === 'Reintentar')!.trigger('click')
  await flushPromises()
  await view.findAll('button').find(b => b.text() === 'Iniciar conteo')!.trigger('click')
  await flushPromises()
  expect(api.post.mock.calls[0][1].client_request_id).toBe(api.post.mock.calls[1][1].client_request_id)
  view.unmount()
})

it('tras recuperar un conteo abierto usa una clave nueva al comenzar otro', async () => {
  vi.clearAllMocks()
  let abierto = false
  api.get.mockImplementation((url: string) => Promise.resolve({ data: url === '/inventario/conteos' ? (abierto ? [{ id: 42, cerrado: false }] : []) : url.startsWith('/inventario/conteos/') ? { id: 42, cerrado: false, articulos: [] } : [] }))
  api.post.mockRejectedValueOnce(new Error('respuesta perdida')).mockResolvedValue({ data: { id: 43, cerrado: false } })
  const view = shallowMount(InventarioView, { global: { stubs: ['router-link'] } })
  await flushPromises()
  await view.findAll('button').find(b => b.text() === 'Iniciar conteo')!.trigger('click')
  await flushPromises()
  abierto = true
  await view.findAll('button').find(b => b.text() === 'Reintentar')!.trigger('click')
  await flushPromises()
  vi.spyOn(window, 'confirm').mockReturnValue(true)
  await view.findAll('button').find(b => b.text() === 'Cerrar conteo')!.trigger('click')
  await flushPromises()
  await view.findAll('button').find(b => b.text() === 'Iniciar conteo')!.trigger('click')
  await flushPromises()
  expect(api.post.mock.calls[0][1].client_request_id).not.toBe(api.post.mock.calls[2][1].client_request_id)
  view.unmount()
  vi.restoreAllMocks()
})

it('informa cuando el reintento devuelve un conteo ya cerrado', async () => {
  vi.clearAllMocks()
  api.get.mockResolvedValue({ data: [] })
  api.post.mockResolvedValue({ data: { id: 42, cerrado: true } })
  const view = shallowMount(InventarioView, { global: { stubs: ['router-link'] } })
  await flushPromises()
  await view.findAll('button').find(b => b.text() === 'Iniciar conteo')!.trigger('click')
  await flushPromises()
  expect(view.get('[role="alert"]').text()).toContain('ya se cerró')
  expect(api.get).not.toHaveBeenCalledWith('/inventario/conteos/42')
  view.unmount()
})

it('permite volver a iniciar si otro usuario cerró el conteo durante la carga', async () => {
  vi.clearAllMocks()
  api.get.mockImplementation((url: string) => Promise.resolve({ data: url === '/inventario/conteos' ? [{ id: 42, cerrado: false }] : url === '/inventario/conteos/42' ? { id: 42, cerrado: true, articulos: [] } : [] }))
  const view = shallowMount(InventarioView, { global: { stubs: ['router-link'] } })
  await flushPromises()
  expect(view.get('[role="alert"]').text()).toContain('ya se cerró')
  expect(view.findAll('button').some(b => b.text() === 'Reintentar')).toBe(true)
  view.unmount()
})
