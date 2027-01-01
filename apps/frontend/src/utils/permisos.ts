/** Acceso independiente a los módulos del portal del personal. */

export type Modulo = 'cocina' | 'mesero' | 'caja' | 'compras' | 'inventario' | 'lista_compras'

export interface UsuarioConAccesos {
  rol: string
  puede_cocina?: boolean
  puede_meseros?: boolean
  puede_caja?: boolean
  puede_compras?: boolean
  puede_inventario?: boolean
  puede_lista_compras?: boolean
}

const FLAG_POR_MODULO: Record<Modulo, keyof UsuarioConAccesos> = {
  cocina: 'puede_cocina',
  mesero: 'puede_meseros',
  caja: 'puede_caja',
  compras: 'puede_compras',
  inventario: 'puede_inventario',
  lista_compras: 'puede_lista_compras',
}

export function tieneAccesoModulo(usuario: UsuarioConAccesos | null | undefined, modulo: Modulo): boolean {
  if (!usuario) return false
  if (usuario.rol === 'administrador') return true
  return !!usuario[FLAG_POR_MODULO[modulo]]
}

export function modulosHabilitados(usuario: UsuarioConAccesos | null | undefined): Modulo[] {
  return (['cocina', 'mesero', 'caja', 'compras', 'inventario', 'lista_compras'] as Modulo[]).filter(m => tieneAccesoModulo(usuario, m))
}
