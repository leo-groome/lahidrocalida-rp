<template>
  <div v-if="sugerencias.length" class="space-y-2">
    <p class="text-xs font-bold text-slate-500">Proveedores sugeridos por historial</p>
    <div class="flex flex-wrap gap-2">
      <button v-for="proveedor in sugerencias" :key="proveedor.id" type="button"
        class="rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-2 text-sm font-bold text-indigo-700"
        @click="$emit('seleccionar', proveedor.id)">
        {{ proveedor.nombre }} · {{ proveedor.compras }} compra{{ proveedor.compras === 1 ? '' : 's' }}
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import api from '@/api/client'

const props = defineProps<{ articulos: number[] }>()
defineEmits<{ seleccionar: [id: number] }>()
const sugerencias = ref<Array<{ id: number; nombre: string; compras: number }>>([])
let version = 0
watch(() => [...new Set(props.articulos)].sort((a, b) => a - b).join(','), async (valor) => {
  const actual = ++version
  sugerencias.value = []
  if (!valor) return
  const params = new URLSearchParams()
  valor.split(',').slice(0, 50).forEach(id => params.append('articulo_id', id))
  try {
    const { data } = await api.get('/gastos/proveedores/sugerencias', { params })
    if (actual === version) sugerencias.value = data
  } catch {
    if (actual === version) sugerencias.value = []
  }
}, { immediate: true })
</script>
