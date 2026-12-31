<template>
  <details class="bg-white border border-slate-200 rounded-xl p-5">
    <summary class="cursor-pointer text-lg font-black text-slate-800">Categorías de inventario ({{ categorias.length }})</summary>
    <p v-if="error" role="alert" class="mt-3 rounded-xl bg-red-100 p-3 text-sm text-red-800">{{ error }}</p>
    <ul class="mt-3 divide-y divide-slate-100">
      <li v-for="c in categorias" :key="c.id" class="flex items-center gap-2 py-2">
        <input
          :value="c.nombre"
          :aria-label="`Nombre de ${c.nombre}`"
          maxlength="80"
          :disabled="busy"
          class="min-w-0 flex-1 rounded-xl border border-slate-300 p-3 font-medium"
          @change="renombrar(c, $event)"
        >
        <button type="button" class="min-h-[3rem] px-3 text-sm font-bold text-red-700" :disabled="busy" @click="borrar(c)">
          Borrar
        </button>
      </li>
    </ul>
    <form class="mt-3 flex gap-2" @submit.prevent="crear">
      <input v-model.trim="nueva" required maxlength="80" placeholder="Nueva categoría" class="min-w-0 flex-1 rounded-xl border border-slate-300 p-3">
      <button type="submit" class="min-h-[3rem] px-5 rounded-xl bg-[#00126D] text-white font-black text-sm disabled:opacity-40" :disabled="busy">
        Agregar
      </button>
    </form>
  </details>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import api from '@/api/client'
import type { Catalogo } from './types'

defineProps<{ categorias: Catalogo[] }>()
const emit = defineEmits<{ cambio: [] }>()

const nueva = ref('')
const busy = ref(false)
const error = ref('')

async function ejecutar(operacion: () => Promise<unknown>) {
  busy.value = true
  error.value = ''
  try {
    await operacion()
    return true
  } catch (e) {
    error.value = (e as { response?: { data?: { detail?: string } } }).response?.data?.detail || 'No se pudo guardar la categoría.'
    return false
  } finally {
    busy.value = false
    emit('cambio')
  }
}

async function crear() {
  if (await ejecutar(() => api.post('/inventario/categorias', { nombre: nueva.value }))) nueva.value = ''
}

async function renombrar(c: Catalogo, event: Event) {
  const input = event.target as HTMLInputElement
  const nombre = input.value.trim()
  const guardado = nombre && (await ejecutar(() => api.put(`/inventario/categorias/${c.id}`, { nombre })))
  if (!guardado) input.value = c.nombre
}

function borrar(c: Catalogo) {
  if (window.confirm(`¿Borrar la categoría "${c.nombre}"?`)) ejecutar(() => api.delete(`/inventario/categorias/${c.id}`))
}
</script>
