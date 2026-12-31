<template>
  <div
    class="fixed inset-0 z-[150] flex items-center justify-center bg-black/60 backdrop-blur-sm p-0 sm:p-4"
    @click.self="$emit('cerrar')"
  >
    <div
      class="w-full max-w-md bg-white sm:rounded-2xl shadow-2xl border border-slate-100 flex flex-col max-h-[100dvh] sm:max-h-[90vh] overflow-hidden"
      role="dialog"
      aria-modal="true"
      :aria-label="`Conteo de ${articulo.nombre}`"
    >
      <!-- Header -->
      <div class="bg-gradient-to-r from-[#00126D] to-[#001D9A] px-5 py-4 flex items-start justify-between text-white shrink-0">
        <div class="min-w-0">
          <h2 class="text-lg font-black tracking-tight truncate">{{ articulo.nombre }}</h2>
          <p v-if="articulo.alias" class="text-blue-100 text-xs font-medium truncate">{{ articulo.alias }}</p>
        </div>
        <button
          type="button"
          aria-label="Cerrar"
          class="w-11 h-11 -mr-2 -mt-1 shrink-0 flex items-center justify-center text-white hover:text-rose-300 text-3xl leading-none font-light focus:outline-none focus-visible:ring-2 focus-visible:ring-white rounded-lg"
          @click="$emit('cerrar')"
        >
          &times;
        </button>
      </div>

      <div class="flex-1 overflow-y-auto p-4 space-y-4">
        <!-- Cuánto debe haber -->
        <div class="bg-slate-50 border border-slate-200 rounded-xl px-4 py-3 flex items-center justify-between gap-3">
          <span class="text-xs font-black uppercase tracking-wider text-slate-500">Debe haber</span>
          <span class="text-sm font-bold text-slate-800 text-right">
            <template v-if="articulo.minimo">Mínimo {{ articulo.minimo }} {{ articulo.unidad }}</template>
            <template v-else-if="articulo.objetivo">Objetivo {{ articulo.objetivo }} {{ articulo.unidad }}</template>
            <template v-else>Sin definir</template>
          </span>
        </div>

        <!-- Lectura anterior, solo como contexto -->
        <p v-if="articulo.lectura_anterior" class="text-xs text-slate-400 text-center">
          Conteo anterior: {{ articulo.lectura_anterior.cantidad ?? articulo.lectura_anterior.estado }}
          {{ articulo.lectura_anterior.cantidad !== null ? articulo.lectura_anterior.unidad : '' }}
          · {{ fecha(articulo.lectura_anterior.fecha) }}
        </p>

        <!-- Solo lectura: conteo cerrado -->
        <template v-if="soloLectura">
          <div class="bg-white border border-slate-200 rounded-xl px-4 py-6 text-center">
            <p class="text-xs font-black uppercase tracking-wider text-slate-400 mb-1">Cuántos hay</p>
            <p class="text-3xl font-black text-slate-800 tabular-nums">
              {{ articulo.lectura?.cantidad ?? articulo.lectura?.estado ?? 'Sin revisar' }}
              <span v-if="articulo.lectura?.cantidad !== null && articulo.lectura?.cantidad !== undefined" class="text-base font-bold text-slate-400">{{ articulo.unidad }}</span>
            </p>
            <p class="text-xs text-slate-400 mt-2">Este conteo está cerrado — ya no admite cambios.</p>
          </div>
        </template>

        <!-- Captura -->
        <template v-else>
          <div class="bg-white border border-slate-200 rounded-xl p-4">
            <p class="text-xs font-black uppercase tracking-wider text-slate-500 mb-2">Cuántos hay</p>
            <div class="flex items-center gap-2 mb-3">
              <div class="flex-1 h-14 rounded-xl bg-slate-50 border border-slate-200 flex items-center justify-end px-4 text-2xl font-black tabular-nums text-slate-800">
                {{ cantidad || '0' }}
              </div>
              <span class="text-sm font-bold text-slate-400 w-14 shrink-0">{{ articulo.unidad }}</span>
            </div>
            <div class="grid grid-cols-3 gap-2">
              <button
                v-for="tecla in teclas"
                :key="tecla.label"
                type="button"
                class="min-h-[3rem] rounded-xl bg-slate-100 hover:bg-slate-200 active:scale-[0.96] text-lg font-black text-slate-700 transition-all focus:outline-none focus-visible:ring-4 focus-visible:ring-blue-200"
                @click="tecla.accion()"
              >
                {{ tecla.label }}
              </button>
            </div>
            <button
              type="button"
              class="w-full mt-3 min-h-[3rem] rounded-xl bg-[#00126D] text-white font-black uppercase tracking-wide text-sm disabled:opacity-40 disabled:cursor-not-allowed active:scale-[0.98] transition-all focus:outline-none focus-visible:ring-4 focus-visible:ring-blue-200"
              :disabled="!cantidadValida || busy"
              @click="guardarCantidad"
            >
              Guardar cantidad
            </button>
          </div>

          <div class="bg-white border border-slate-200 rounded-xl p-4">
            <p class="text-xs font-black uppercase tracking-wider text-slate-500 mb-2">O marca el estado</p>
            <div class="grid grid-cols-3 gap-2">
              <button
                v-for="e in estados"
                :key="e"
                type="button"
                class="min-h-[3rem] rounded-xl border font-bold text-sm capitalize transition-all active:scale-[0.96] disabled:opacity-40 focus:outline-none focus-visible:ring-4 focus-visible:ring-blue-200"
                :class="estiloEstado[e]"
                :disabled="busy"
                @click="$emit('guardar-estado', e)"
              >
                {{ e }}
              </button>
            </div>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { ESTADOS, type Item } from './types'

const props = defineProps<{
  articulo: Item
  soloLectura: boolean
  busy: boolean
}>()

const emit = defineEmits<{
  cerrar: []
  'guardar-cantidad': [valor: string]
  'guardar-estado': [estado: string]
}>()

const estados = ESTADOS
const estiloEstado: Record<string, string> = {
  suficiente: 'border-emerald-300 bg-emerald-50 text-emerald-700 hover:bg-emerald-100',
  pedir: 'border-amber-300 bg-amber-50 text-amber-700 hover:bg-amber-100',
  urgente: 'border-red-300 bg-red-50 text-red-700 hover:bg-red-100',
}

const cantidad = ref('')

const cantidadValida = computed(() => {
  if (cantidad.value === '' || cantidad.value === '.') return false
  return !Number.isNaN(Number(cantidad.value)) && Number(cantidad.value) >= 0
})

function agregarDigito(d: string) {
  if (d === '.' && cantidad.value.includes('.')) return
  if (cantidad.value.replace('.', '').length >= 9) return
  cantidad.value += d
}

function borrar() {
  cantidad.value = cantidad.value.slice(0, -1)
}

const teclas = [
  { label: '7', accion: () => agregarDigito('7') },
  { label: '8', accion: () => agregarDigito('8') },
  { label: '9', accion: () => agregarDigito('9') },
  { label: '4', accion: () => agregarDigito('4') },
  { label: '5', accion: () => agregarDigito('5') },
  { label: '6', accion: () => agregarDigito('6') },
  { label: '1', accion: () => agregarDigito('1') },
  { label: '2', accion: () => agregarDigito('2') },
  { label: '3', accion: () => agregarDigito('3') },
  { label: '.', accion: () => agregarDigito('.') },
  { label: '0', accion: () => agregarDigito('0') },
  { label: '⌫', accion: borrar },
]

function guardarCantidad() {
  if (!cantidadValida.value) return
  emit('guardar-cantidad', cantidad.value)
}

function fecha(s: string) {
  return new Date(s).toLocaleString('es-MX')
}
</script>
