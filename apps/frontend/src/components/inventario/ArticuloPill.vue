<template>
  <button
    type="button"
    role="row"
    class="w-full min-h-[3.5rem] grid grid-cols-[minmax(0,1fr)_auto] sm:grid-cols-[minmax(0,1fr)_9.5rem_8.5rem] items-center gap-x-3 px-3.5 py-2.5 text-left bg-white hover:bg-slate-50 active:bg-slate-100 border-l-4 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-blue-300"
    :class="estilo.borde"
    @click="$emit('click')"
  >
    <!-- Col 1: Artículo + metadata secundaria -->
    <span role="cell" class="min-w-0 flex flex-col">
      <span class="flex items-center gap-2 min-w-0">
        <span class="font-semibold text-sm text-slate-900 leading-snug truncate">
          {{ articulo.nombre }}
        </span>
        <span
          v-if="categoriaNombre"
          class="shrink-0 rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold text-slate-500 uppercase tracking-wide"
        >
          {{ categoriaNombre }}
        </span>
      </span>
      <span
        v-if="articulo.alias"
        class="text-xs text-slate-400 truncate"
      >
        {{ articulo.alias }}
      </span>
      <!-- En pantallas angostas (< sm), referencia condensada debajo del nombre -->
      <span
        v-if="referenciaResumen"
        class="sm:hidden text-[11px] font-medium text-slate-400 tabular-nums truncate mt-0.5"
      >
        {{ referenciaResumen }}
      </span>
    </span>

    <!-- Col 2 (tablet/desktop): Mínimo/Objetivo y lectura anterior alineados -->
    <span role="cell" class="hidden sm:flex flex-col items-end text-right tabular-nums leading-tight">
      <span v-if="metaTexto" class="text-xs font-semibold text-slate-600">
        {{ metaTexto }}
      </span>
      <span v-if="antesTexto" class="text-[11px] text-slate-400 mt-0.5">
        {{ antesTexto }}
      </span>
      <span v-if="!metaTexto && !antesTexto" class="text-xs text-slate-300">—</span>
    </span>

    <!-- Col 3: Lectura actual / estado -->
    <span role="cell" class="flex items-center justify-end gap-2 shrink-0">
      <template v-if="estado === 'pendiente'">
        <span class="rounded-lg bg-slate-100 px-2.5 py-1.5 text-xs font-semibold text-slate-400">
          Sin contar
        </span>
      </template>
      <template v-else>
        <span
          class="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-black tabular-nums"
          :class="estilo.badge"
        >
          <span v-if="lecturaCantidadTexto">{{ lecturaCantidadTexto }}</span>
          <span v-if="estilo.etiqueta && (!lecturaCantidadTexto || mostrarEtiquetaConCantidad)" class="uppercase tracking-wide text-[10px]">
            {{ estilo.etiqueta }}
          </span>
        </span>
      </template>
    </span>
  </button>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { estadoPastilla, type Item } from './types'

const props = defineProps<{
  articulo: Item
  /** Nombre de categoría opcional, mostrado como etiqueta cuando se filtran resultados globales. */
  categoriaNombre?: string
}>()

defineEmits<{
  click: []
}>()

const estado = computed(() => estadoPastilla(props.articulo))

const estilos = {
  pendiente: {
    borde: 'border-l-transparent',
    badge: 'bg-slate-100 text-slate-500',
    etiqueta: '',
  },
  revisado: {
    borde: 'border-l-blue-400',
    badge: 'bg-blue-50 text-blue-800 ring-1 ring-inset ring-blue-200',
    etiqueta: 'Revisado',
  },
  suficiente: {
    borde: 'border-l-emerald-500',
    badge: 'bg-emerald-50 text-emerald-800 ring-1 ring-inset ring-emerald-200',
    etiqueta: 'Suficiente',
  },
  pedir: {
    borde: 'border-l-amber-400',
    badge: 'bg-amber-100 text-amber-950 ring-1 ring-inset ring-amber-300',
    etiqueta: 'Pedir',
  },
  urgente: {
    borde: 'border-l-red-500',
    badge: 'bg-red-100 text-red-900 ring-1 ring-inset ring-red-300',
    etiqueta: 'Urgente',
  },
} as const

const estilo = computed(() => estilos[estado.value])

const mostrarEtiquetaConCantidad = computed(
  () => estado.value === 'pedir' || estado.value === 'urgente',
)

const lecturaCantidadTexto = computed(() => {
  const c = props.articulo.lectura?.cantidad
  if (c === null || c === undefined || c === '') return null
  return `${c} ${props.articulo.unidad}`
})

const metaTexto = computed(() => {
  if (props.articulo.minimo) return `Mín ${props.articulo.minimo} ${props.articulo.unidad}`
  if (props.articulo.objetivo) return `Obj ${props.articulo.objetivo} ${props.articulo.unidad}`
  return null
})

const ETIQUETA_ESTADO: Record<string, string> = {
  suficiente: 'suficiente',
  pedir: 'pedir',
  urgente: 'urgente',
}

const antesTexto = computed(() => {
  const anterior = props.articulo.lectura_anterior
  if (!anterior) return null
  if (anterior.cantidad) return `Conteo anterior: ${anterior.cantidad} ${anterior.unidad}`
  if (anterior.estado) return `Conteo anterior: ${ETIQUETA_ESTADO[anterior.estado] ?? anterior.estado}`
  return null
})

const referenciaResumen = computed(() => {
  const partes = [metaTexto.value, antesTexto.value].filter(Boolean)
  return partes.length ? partes.join(' · ') : null
})
</script>
