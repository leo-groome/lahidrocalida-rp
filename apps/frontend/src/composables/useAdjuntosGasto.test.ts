import { afterEach, describe, expect, it, vi } from 'vitest'
import { rotarFoto } from './useAdjuntosGasto'

afterEach(() => vi.unstubAllGlobals())

describe('rotarFoto', () => {
  it('gira 90 grados y devuelve una imagen que puede guardarse', async () => {
    const bitmap = { width: 120, height: 60, close: vi.fn() }
    const ctx = { translate: vi.fn(), rotate: vi.fn(), drawImage: vi.fn() }
    const canvas = { width: 0, height: 0, getContext: () => ctx,
      toBlob: (callback: (blob: Blob) => void) => callback(new Blob(['foto'], { type: 'image/webp' })) }
    vi.stubGlobal('createImageBitmap', vi.fn().mockResolvedValue(bitmap))
    vi.stubGlobal('document', { createElement: () => canvas })
    const girada = await rotarFoto(new File(['original'], 'ticket.png', { type: 'image/png' }))
    expect([canvas.width, canvas.height]).toEqual([60, 120])
    expect(ctx.translate).toHaveBeenCalledWith(60, 0)
    expect(ctx.rotate).toHaveBeenCalledWith(Math.PI / 2)
    expect(girada.type).toBe('image/webp')
    expect(bitmap.close).toHaveBeenCalledOnce()
  })

  it('libera la imagen y rechaza si no puede obtener el lienzo', async () => {
    const bitmap = { width: 120, height: 60, close: vi.fn() }
    vi.stubGlobal('createImageBitmap', vi.fn().mockResolvedValue(bitmap))
    vi.stubGlobal('document', { createElement: () => ({ getContext: () => null }) })
    await expect(rotarFoto(new File(['x'], 'ticket.png'))).rejects.toThrow()
    expect(bitmap.close).toHaveBeenCalledOnce()
  })
})
