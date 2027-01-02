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
      <ListaCompraSection v-else :grupos="grupos" />
    </div>
  </main>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ArrowLeft } from 'lucide-vue-next'
import api from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import ListaCompraSection from '@/components/inventario/ListaCompraSection.vue'
import type { Catalogo, Conteo, Detalle, Grupo } from '@/components/inventario/types'
import { ultimoConteoCerrado } from '@/utils/inventario'

const auth = useAuthStore()
const error = ref('')
const cargando = ref(true)
const proveedores = ref<Catalogo[]>([])
const detalle = ref<Detalle | null>(null)

function fecha(s: string) {
  return new Date(s).toLocaleString('es-MX')
}

function mensaje(e: unknown) {
  error.value = (e as { response?: { data?: { detail?: string } } }).response?.data?.detail || 'No se pudo completar la operación. Intenta de nuevo.'
}

const grupos = computed<Grupo[]>(() => {
  const m = new Map<string, Detalle['articulos']>()
  for (const a of detalle.value?.articulos ?? []) {
    if (a.situacion !== 'pedir' && a.situacion !== 'urgente') continue
    const n = proveedores.value.find(p => p.id === a.proveedor_id)?.nombre ?? 'Proveedor sin definir'
    m.set(n, [...(m.get(n) ?? []), a])
  }
  return [...m].map(([nombre, items]) => ({ nombre, items }))
})

async function cargar() {
  try {
    const [ps, counts] = await Promise.all([
      api.get('/gastos/proveedores'),
      api.get<Conteo[]>('/inventario/conteos'),
    ])
    proveedores.value = ps.data
    const ultimo = ultimoConteoCerrado(counts.data)
    detalle.value = ultimo ? (await api.get(`/inventario/conteos/${ultimo.id}`)).data : null
  } catch (e) {
    mensaje(e)
  } finally {
    cargando.value = false
  }
}

onMounted(cargar)
</script>
