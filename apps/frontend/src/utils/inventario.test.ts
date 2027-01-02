import { describe, expect, it } from 'vitest'
import { ultimoConteoCerrado } from './inventario'

const conteo = (id: number, cerrado: boolean) => ({ id, cerrado, fecha: '2027-01-01' })

describe('último conteo cerrado para lista de compra', () => {
  it('conserva el conteo cerrado mientras hay otro abierto, vacío o parcial', () => {
    expect(ultimoConteoCerrado([conteo(2, false), conteo(1, true)])?.id).toBe(1)
  })
  it('usa el nuevo conteo después de cerrarlo', () => {
    expect(ultimoConteoCerrado([conteo(2, true), conteo(1, true)])?.id).toBe(2)
  })
  it('no selecciona un conteo abierto si todavía no hay uno cerrado', () => {
    expect(ultimoConteoCerrado([conteo(1, false)])).toBeUndefined()
    expect(ultimoConteoCerrado([])).toBeUndefined()
  })
})
