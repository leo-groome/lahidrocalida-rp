/** Acceso independiente a los módulos del portal del personal. */

export type Modulo = 'cocina' | 'mesero' | 'caja'

export interface UsuarioConAccesos {
  rol: string
  puede_cocina?: boolean
  puede_meseros?: boolean
  puede_caja?: boolean
}

const FLAG_POR_MODULO: Record<Modulo, keyof UsuarioConAccesos> = {
  cocina: 'puede_cocina',
  mesero: 'puede_meseros',
  caja: 'puede_caja',
}

export function tieneAccesoModulo(usuario: UsuarioConAccesos | null | undefined, modulo: Modulo): boolean {
  if (!usuario) return false
  if (usuario.rol === 'administrador') return true
  return !!usuario[FLAG_POR_MODULO[modulo]]
}

export function modulosHabilitados(usuario: UsuarioConAccesos | null | undefined): Modulo[] {
  return (['cocina', 'mesero', 'caja'] as Modulo[]).filter(m => tieneAccesoModulo(usuario, m))
}
