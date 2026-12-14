import { describe, expect, it } from 'vitest'
import { esBebida } from './estados'

describe('esBebida', () => {
  it('reconoce las categorías de bebida del catálogo', () => {
    expect(esBebida('Bebidas')).toBe(true)
    expect(esBebida('Aguas')).toBe(true)
    expect(esBebida('Refrescos')).toBe(true)
  })

  it('no marca como bebida un platillo de cocina', () => {
    expect(esBebida('Pozole')).toBe(false)
    expect(esBebida('Tacos')).toBe(false)
  })

  it('maneja categoría ausente sin lanzar error', () => {
    expect(esBebida(null)).toBe(false)
    expect(esBebida(undefined)).toBe(false)
    expect(esBebida('')).toBe(false)
  })
})
