import type { Conteo } from '@/components/inventario/types'

// La API devuelve los conteos por ID descendente.
export function ultimoConteoCerrado(conteos: Conteo[]): Conteo | undefined {
  return conteos.find(conteo => conteo.cerrado)
}
