import { describe, expect, it } from 'vitest'
import { modulosHabilitados, tieneAccesoModulo } from './permisos'

describe('tieneAccesoModulo (VAL-289)', () => {
  it('administrador tiene acceso a los tres módulos sin flags', () => {
    const admin = { rol: 'administrador' }
    expect(tieneAccesoModulo(admin, 'cocina')).toBe(true)
    expect(tieneAccesoModulo(admin, 'mesero')).toBe(true)
    expect(tieneAccesoModulo(admin, 'caja')).toBe(true)
  })

  it('el acceso del rol puede revocarse', () => {
    expect(tieneAccesoModulo({ rol: 'cocina' }, 'cocina')).toBe(false)
    expect(tieneAccesoModulo({ rol: 'mesero' }, 'mesero')).toBe(false)
    expect(tieneAccesoModulo({ rol: 'cajero' }, 'caja')).toBe(false)
  })

  it('sin flag ni rol correspondiente, no hay acceso', () => {
    expect(tieneAccesoModulo({ rol: 'mesero' }, 'caja')).toBe(false)
    expect(tieneAccesoModulo({ rol: 'mesero' }, 'cocina')).toBe(false)
  })

  it('el flag otorga acceso adicional fuera del rol base', () => {
    expect(tieneAccesoModulo({ rol: 'mesero', puede_caja: true }, 'caja')).toBe(true)
    expect(tieneAccesoModulo({ rol: 'cocina', puede_meseros: true }, 'mesero')).toBe(true)
  })

  it('usuario nulo no tiene acceso a nada', () => {
    expect(tieneAccesoModulo(null, 'caja')).toBe(false)
  })
})

describe('modulosHabilitados', () => {
  it('devuelve solo los módulos habilitados, en orden fijo', () => {
    expect(modulosHabilitados({ rol: 'mesero', puede_meseros: true, puede_caja: true })).toEqual(['mesero', 'caja'])
  })

  it('usuario sin ningún módulo habilitado devuelve lista vacía', () => {
    expect(modulosHabilitados({ rol: 'compras' })).toEqual([])
  })
})
