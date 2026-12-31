<template>
  <main class="h-dvh bg-slate-50 flex flex-col overflow-hidden">
    <!-- Barra superior mínima: solo navegación. Pendientes/cerrar conteo se movieron
         abajo (feedback del dueño: la barra de arriba se sentía sobrecargada). -->
    <div class="shrink-0 flex items-center gap-2 px-3 py-2 bg-white border-b border-slate-200">
      <router-link
        :to="{ name: auth.role === 'administrador' ? 'admin-hub' : 'personal-hub' }"
        aria-label="Volver"
        class="w-10 h-10 shrink-0 flex items-center justify-center rounded-xl bg-slate-100 text-slate-500 hover:bg-slate-200"
      >
        <ArrowLeft class="h-5 w-5" />
      </router-link>
      <span class="text-sm font-bold text-slate-500">Inventario</span>
    </div>

    <p v-if="error" role="alert" class="shrink-0 mx-3 mt-2 rounded-xl bg-red-100 p-2.5 text-sm text-red-800">{{ error }}</p>

    <div v-if="cargando" class="flex-1 p-4 space-y-3">
      <div v-for="n in 8" :key="n" class="h-16 rounded-2xl bg-slate-200 animate-pulse"></div>
    </div>

    <div v-else-if="!detalle" class="flex-1 flex items-center justify-center p-8">
      <p class="text-slate-400">No se pudo preparar el conteo de hoy.</p>
    </div>

    <template v-else>
      <CategoriaSlider
        :categorias="categorias"
        :resumen="resumenPorCategoria"
        :activa="categoriaActual"
        @seleccionar="categoriaActual = $event"
      />

      <!-- Patrón tomado de apps de conteo reales (MarginEdge/Apicbase): dentro de una
           categoría larga no se muestra todo en una sola masa — se agrupa por lo que
           requiere acción primero ("Necesita atención"), luego lo que falta contar,
           y al final lo ya resuelto, con encabezado pegajoso por grupo. Así una
           categoría con 17-23 artículos se escanea en segundos en vez de buscar a ojo. -->
      <div class="flex-1 overflow-y-auto p-3 space-y-5">
        <div v-if="!articulosCategoria.length" class="bg-white border border-slate-200 rounded-2xl p-6 text-center text-slate-400">
          No hay artículos pendientes en esta categoría.
        </div>
        <section v-for="grupo in gruposCategoria" :key="grupo.titulo" class="space-y-2">
          <h2
            class="sticky top-0 z-10 -mx-3 px-3 py-1.5 text-xs font-black uppercase tracking-wide backdrop-blur"
            :class="grupo.estilo"
          >
            {{ grupo.titulo }} · {{ grupo.items.length }}
          </h2>
          <div class="space-y-2">
            <ArticuloPill v-for="a in grupo.items" :key="a.id" :articulo="a" @click="modalArticulo = a" />
          </div>
        </section>
      </div>

      <!-- Barra inferior: lo que antes vivía arriba (pendientes, filtro, cerrar conteo).
           Fija al fondo del flex-col, nunca se superpone al hacer scroll porque es un
           hermano shrink-0, no un overlay. -->
      <div class="safe-area-bottom shrink-0 border-t border-slate-200 bg-white px-3 pt-2">
        <div class="h-1.5 w-full rounded-full bg-slate-200 overflow-hidden mb-2">
          <div
            class="h-full rounded-full bg-emerald-500 transition-all"
            :style="{ width: `${progreso}%` }"
          ></div>
        </div>
        <div class="flex items-center gap-2">
          <span class="text-xs font-bold text-slate-500 whitespace-nowrap">
            {{ contados }} de {{ detalle.articulos.length }} contados
          </span>
          <label class="ml-1 flex items-center gap-1.5 text-xs font-bold text-slate-400">
            <input v-model="soloPendientes" type="checkbox" class="h-4 w-4 rounded border-slate-300">
            Solo pendientes
          </label>
          <button
            v-if="!detalle.cerrado"
            type="button"
            class="ml-auto min-h-[2.5rem] px-4 rounded-lg bg-slate-800 text-white font-bold text-xs disabled:opacity-40"
            :disabled="busy"
            @click="cerrar"
          >
            Cerrar conteo
          </button>
          <span v-else class="ml-auto text-xs font-bold text-emerald-600">Conteo cerrado</span>
        </div>
      </div>
    </template>

    <ConteoModal
      v-if="modalArticulo"
      :key="modalArticulo.id"
      :articulo="modalArticulo"
      :solo-lectura="!!detalle?.cerrado"
      :busy="busy"
      @cerrar="modalArticulo = null"
      @guardar-cantidad="(valor) => leer(modalArticulo!, 'cantidad', valor)"
      @guardar-estado="(estado) => leer(modalArticulo!, estado)"
    />
  </main>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ArrowLeft } from 'lucide-vue-next'
import api from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import CategoriaSlider from '@/components/inventario/CategoriaSlider.vue'
import ArticuloPill from '@/components/inventario/ArticuloPill.vue'
import ConteoModal from '@/components/inventario/ConteoModal.vue'
import { estadoPastilla } from '@/components/inventario/types'
import type { Catalogo, Item, Conteo, Detalle } from '@/components/inventario/types'

const auth = useAuthStore()
const error = ref('')
const busy = ref(false)
const cargando = ref(true)

const categorias = ref<Catalogo[]>([])
const detalle = ref<Detalle | null>(null)
const conteoId = ref(0)
const categoriaActual = ref<number | null>(null)
const soloPendientes = ref(false)
const modalArticulo = ref<Item | null>(null)

const pendientes = computed(() => detalle.value?.articulos.filter(a => !a.lectura).length ?? 0)
const contados = computed(() => (detalle.value?.articulos.length ?? 0) - pendientes.value)
const progreso = computed(() => {
  const total = detalle.value?.articulos.length ?? 0
  return total ? Math.round((contados.value / total) * 100) : 0
})

const articulosCategoria = computed(() => {
  const base = detalle.value?.articulos.filter(a => a.categoria_id === categoriaActual.value) ?? []
  return soloPendientes.value ? base.filter(a => !a.lectura) : base
})

interface GrupoTriage {
  titulo: string
  estilo: string
  items: Item[]
}

const gruposCategoria = computed<GrupoTriage[]>(() => {
  const base = articulosCategoria.value
  const urgentes = base.filter(a => estadoPastilla(a) === 'urgente')
  const porPedir = base.filter(a => estadoPastilla(a) === 'pedir')
  const sinContar = base.filter(a => estadoPastilla(a) === 'pendiente')
  const contadosOk = base.filter(a => {
    const e = estadoPastilla(a)
    return e === 'suficiente' || e === 'revisado'
  })

  const grupos: GrupoTriage[] = []
  if (urgentes.length || porPedir.length) {
    grupos.push({
      titulo: 'Necesita atención',
      estilo: 'bg-red-100/90 text-red-800',
      items: [...urgentes, ...porPedir],
    })
  }
  if (sinContar.length) {
    grupos.push({ titulo: 'Falta contar', estilo: 'bg-slate-100/90 text-slate-600', items: sinContar })
  }
  if (contadosOk.length) {
    grupos.push({ titulo: 'Ya contado', estilo: 'bg-emerald-50/90 text-emerald-700', items: contadosOk })
  }
  return grupos
})

const resumenPorCategoria = computed(() => {
  const mapa: Record<number, { pendientes: number; atencion: number }> = {}
  for (const a of detalle.value?.articulos ?? []) {
    const r = mapa[a.categoria_id] ?? { pendientes: 0, atencion: 0 }
    if (!a.lectura) r.pendientes++
    if (a.situacion === 'pedir' || a.situacion === 'urgente') r.atencion++
    mapa[a.categoria_id] = r
  }
  return mapa
})

function mensaje(e: unknown) {
  error.value = (e as { response?: { data?: { detail?: string } } }).response?.data?.detail || 'No se pudo completar la operación. Intenta de nuevo.'
}

function elegirCategoriaInicial() {
  const activas = categorias.value.filter(c => detalle.value?.articulos.some(a => a.categoria_id === c.id))
  const conPendientes = activas.find(c => (resumenPorCategoria.value[c.id]?.pendientes ?? 0) > 0)
  categoriaActual.value = (conPendientes ?? activas[0])?.id ?? null
}

async function cargar() {
  try {
    const [cs, counts] = await Promise.all([
      api.get('/gastos/categorias-articulo'),
      api.get<Conteo[]>('/inventario/conteos'),
    ])
    categorias.value = cs.data
    const abierto = counts.data.find(c => !c.cerrado)
    conteoId.value = abierto ? abierto.id : (await api.post('/inventario/conteos', { client_request_id: crypto.randomUUID() })).data.id
    await cargarDetalle()
  } catch (e) {
    mensaje(e)
  } finally {
    cargando.value = false
  }
}

async function cargarDetalle() {
  if (!conteoId.value) return
  detalle.value = (await api.get(`/inventario/conteos/${conteoId.value}`)).data
  if (categoriaActual.value === null) elegirCategoriaInicial()
}

async function leer(a: Item, tipo: string, valor?: string) {
  busy.value = true
  error.value = ''
  try {
    await api.post(`/inventario/conteos/${conteoId.value}/lecturas`, {
      client_request_id: crypto.randomUUID(),
      articulo_id: a.id,
      cantidad: tipo === 'cantidad' ? valor : null,
      estado: tipo === 'cantidad' ? null : tipo,
    })
    await cargarDetalle()
    modalArticulo.value = null
  } catch (e) {
    mensaje(e)
  } finally {
    busy.value = false
  }
}

async function cerrar() {
  if (pendientes.value && !window.confirm(`Hay ${pendientes.value} artículos pendientes. ¿Cerrar de todos modos?`)) return
  busy.value = true
  try {
    await api.post(`/inventario/conteos/${conteoId.value}/cerrar`)
    await cargarDetalle()
  } catch (e) {
    mensaje(e)
  } finally {
    busy.value = false
  }
}

onMounted(cargar)
</script>
