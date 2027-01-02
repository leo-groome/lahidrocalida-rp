<template>
  <main class="min-h-screen bg-slate-50 flex flex-col">
    <header class="sticky top-0 z-10 bg-white border-b border-slate-200 px-4 py-3 flex items-center gap-3">
      <router-link
        :to="{ name: auth.role === 'administrador' ? 'admin-hub' : 'personal-hub' }"
        aria-label="Volver"
        class="w-11 h-11 shrink-0 flex items-center justify-center rounded-xl bg-slate-100 text-slate-500 hover:bg-slate-200"
      >
        <ArrowLeft class="h-5 w-5" />
      </router-link>
      <div class="min-w-0">
        <p class="text-[10px] font-black tracking-widest text-slate-400 uppercase leading-none">Inventario</p>
        <h1 class="text-lg font-black text-slate-900 tracking-tight leading-tight">Lista de compra</h1>
      </div>
      <p v-if="detalle" class="ml-auto text-xs font-bold text-slate-400 text-right">
        Según el conteo del {{ fecha(detalle.fecha) }}
      </p>
    </header>

    <div class="flex-1 p-4">
      <p v-if="error" role="alert" class="mb-4 rounded-xl bg-red-100 p-3 text-sm text-red-800">{{ error }}</p>
      <div v-if="cargando" class="space-y-3">
        <div v-for="n in 4" :key="n" class="h-16 rounded-xl bg-slate-200 animate-pulse"></div>
      </div>
      <div v-else-if="!detalle" class="bg-white border border-slate-200 rounded-2xl p-8 text-center text-slate-500">
        Todavía no hay ningún conteo cerrado.
      </div>
      <template v-else><p v-if="detalle.historica" class="mb-3 text-sm text-amber-700">Lista anterior a esta actualización: se calcula con el catálogo actual.</p><ListaCompraSection :grupos="grupos" /></template>
    </div>
  </main>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ArrowLeft } from 'lucide-vue-next'
import api from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import ListaCompraSection from '@/components/inventario/ListaCompraSection.vue'
import type { Item, Grupo } from '@/components/inventario/types'

const auth = useAuthStore()
const error = ref('')
const cargando = ref(true)
type ArticuloLista = Item & { proveedor: string }
const detalle = ref<{ fecha: string; historica: boolean; articulos: ArticuloLista[] } | null>(null)

function fecha(s: string) {
  return new Date(s).toLocaleString('es-MX')
}

function mensaje(e: unknown) {
  error.value = (e as { response?: { data?: { detail?: string } } }).response?.data?.detail || 'No se pudo completar la operación. Intenta de nuevo.'
}

const grupos = computed<Grupo[]>(() => {
  const m = new Map<string, ArticuloLista[]>()
  for (const a of detalle.value?.articulos ?? []) {
    if (a.situacion !== 'pedir' && a.situacion !== 'urgente') continue
    const n = a.proveedor
    m.set(n, [...(m.get(n) ?? []), a])
  }
  return [...m].map(([nombre, items]) => ({ nombre, items }))
})

async function cargar() {
  try {
    detalle.value = (await api.get('/inventario/lista-compra')).data
  } catch (e) {
    mensaje(e)
  } finally {
    cargando.value = false
  }
}

onMounted(cargar)
</script>
