// Tipos compartidos entre InventarioView y sus componentes de presentación.
// Reflejan el contrato real de apps/backend/app/routers/inventario.py — no
// inventar campos que el backend no envía.

export interface Catalogo {
  id: number
  nombre: string
  unidad?: string
}

export interface Lectura {
  cantidad: string | null
  estado: string | null
  fecha: string
}

export interface LecturaAnterior extends Lectura {
  unidad: string
}

export interface Item {
  id: number
  nombre: string
  alias: string | null
  articulo_id: number | null
  categoria_id: number
  unidad: string
  minimo: string | null
  objetivo: string | null
  proveedor_id: number | null
  activo: boolean
  lectura?: Lectura | null
  lectura_anterior?: LecturaAnterior | null
  situacion?: string | null
  cantidad_sugerida?: string | null
}

export interface Conteo {
  id: number
  fecha: string
  cerrado: boolean
}

export interface Detalle extends Conteo {
  articulos: Item[]
}

export interface Grupo {
  nombre: string
  items: Item[]
}

export interface ResumenCategoria {
  pendientes: number
  atencion: number
}

export type Estado = 'suficiente' | 'pedir' | 'urgente'

export const ESTADOS: Estado[] = ['suficiente', 'pedir', 'urgente']

/** Estado visual derivado para una pastilla:
 * - pendiente: el conteo actual todavía no tiene lectura para el artículo.
 * - suficiente/pedir/urgente: situación calculada por el backend.
 * - revisado: hay lectura pero sin mínimo definido para juzgarla (no inventamos semáforo). */
export type EstadoPastilla = 'pendiente' | 'revisado' | 'suficiente' | 'pedir' | 'urgente'

export function estadoPastilla(a: Item): EstadoPastilla {
  if (!a.lectura) return 'pendiente'
  if (a.situacion === 'pedir' || a.situacion === 'urgente' || a.situacion === 'suficiente') return a.situacion
  return 'revisado'
}
