<template>
  <button
    type="button"
    class="min-h-[3.75rem] w-full flex items-center gap-2.5 rounded-2xl border-2 px-3 py-2 text-left transition-all active:scale-[0.97] focus:outline-none focus-visible:ring-4 focus-visible:ring-blue-200"
    :class="estilo.pill"
    @click="$emit('click')"
  >
    <component :is="estilo.icono" class="h-5 w-5 shrink-0" :class="estilo.icono_color" />
    <span class="flex flex-col min-w-0 flex-1">
      <span class="font-bold text-sm leading-tight truncate">{{ articulo.nombre }}</span>
      <span v-if="antesTexto" class="text-[11px] font-semibold leading-tight truncate opacity-70">
        {{ antesTexto }}
      </span>
    </span>
    <span
      v-if="estilo.etiqueta"
      class="shrink-0 rounded-full px-2 py-1 text-[11px] font-black uppercase tracking-wide"
      :class="estilo.etiqueta_bg"
    >
      {{ estilo.etiqueta }}
    </span>
  </button>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Circle, CheckCircle2, ShoppingCart, AlertTriangle, Eye } from 'lucide-vue-next'
import { estadoPastilla, type Item } from './types'

const props = defineProps<{
  articulo: Item
}>()

defineEmits<{
  click: []
}>()

// Señal de estado: antes dependía de un punto de 2.5mm + ícono pequeño, poco legible
// en una grilla densa de 15-23 pastillas. Ahora cada estado tiene fondo/borde propio
// MÁS una etiqueta de texto corta — no se depende solo de color/ícono para distinguir
// "hay que pedir" de "urgente" de un vistazo (patrón de badges de estado tipo
// Toast/Square: texto corto > solo color, porque color+ícono chico no se lee rápido
// en una tablet sostenida en la mano, con luz de cocina variable).
const estilos = {
  pendiente: {
    pill: 'bg-white border-dashed border-slate-300 text-slate-500',
    icono: Circle,
    icono_color: 'text-slate-400',
    etiqueta: '',
    etiqueta_bg: '',
  },
  revisado: {
    pill: 'bg-blue-50 border-blue-300 text-blue-800',
    icono: Eye,
    icono_color: 'text-blue-500',
    etiqueta: 'Revisado',
    etiqueta_bg: 'bg-blue-200 text-blue-900',
  },
  suficiente: {
    pill: 'bg-emerald-50 border-emerald-400 text-emerald-800',
    icono: CheckCircle2,
    icono_color: 'text-emerald-600',
    etiqueta: 'Listo',
    etiqueta_bg: 'bg-emerald-200 text-emerald-900',
  },
  pedir: {
    pill: 'bg-amber-100 border-amber-400 text-amber-900',
    icono: ShoppingCart,
    icono_color: 'text-amber-700',
    etiqueta: 'Pedir',
    etiqueta_bg: 'bg-amber-400 text-amber-950',
  },
  urgente: {
    pill: 'bg-red-100 border-red-500 text-red-900',
    icono: AlertTriangle,
    icono_color: 'text-red-700',
    etiqueta: 'Urgente',
    etiqueta_bg: 'bg-red-500 text-white',
  },
} as const

const estilo = computed(() => estilos[estadoPastilla(props.articulo)])

const ETIQUETA_ESTADO: Record<string, string> = {
  suficiente: 'suficiente',
  pedir: 'pedir',
  urgente: 'urgente',
}

// Qué se contó/marcó la vez pasada. Nunca inventamos un valor: si no hay
// lectura_anterior, o viene sin cantidad ni estado, no mostramos nada.
const antesTexto = computed(() => {
  const anterior = props.articulo.lectura_anterior
  if (!anterior) return null
  if (anterior.cantidad) return `Antes: ${anterior.cantidad} ${anterior.unidad}`
  if (anterior.estado) return `Antes: ${ETIQUETA_ESTADO[anterior.estado] ?? anterior.estado}`
  return null
})
</script>
