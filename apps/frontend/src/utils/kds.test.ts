import { describe, expect, it } from 'vitest'
import { etapaCocina } from './kds'

describe('etapaCocina (VAL-292)', () => {
  it('respeta el estado del pedido cuando no es cuenta_solicitada', () => {
    expect(etapaCocina('pendiente', [])).toBe('pendiente')
    expect(etapaCocina('preparando', [{ estado_item: 'listo' }])).toBe('preparando')
    expect(etapaCocina('listo', [])).toBe('listo')
  })

  it('cuenta_solicitada con todos los artículos pendientes -> pendiente (mostrar ¡Cocinar!)', () => {
    expect(etapaCocina('cuenta_solicitada', [
      { estado_item: 'pendiente' },
      { estado_item: 'pendiente' },
    ])).toBe('pendiente')
  })

  it('cuenta_solicitada con mezcla de estados -> preparando (mostrar ¡Listo!)', () => {
    expect(etapaCocina('cuenta_solicitada', [
      { estado_item: 'pendiente' },
      { estado_item: 'listo' },
    ])).toBe('preparando')
    expect(etapaCocina('cuenta_solicitada', [{ estado_item: 'preparando' }])).toBe('preparando')
  })

  it('cuenta_solicitada con todos los artículos listos -> listo (mostrar Entregar)', () => {
    expect(etapaCocina('cuenta_solicitada', [
      { estado_item: 'listo' },
      { estado_item: 'listo' },
    ])).toBe('listo')
  })

  it('cuenta_solicitada sin artículos restantes no se cuelga (caso ya entregado)', () => {
    expect(etapaCocina('cuenta_solicitada', [])).toBe('cuenta_solicitada')
  })
})
