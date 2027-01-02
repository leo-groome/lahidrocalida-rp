<template>
  <main class="h-dvh bg-slate-50 flex flex-col overflow-hidden">
    <!-- Barra superior unificada: sin header de título "Inventario".
         Durante carga o error mantiene el botón volver accesible. -->
    <CategoriaSlider
      v-if="detalle"
      v-model:busqueda="busqueda"
      :categorias="categorias"
      :resumen="resumenPorCategoria"
      :activa="categoriaActual"
      :volver-to="volverTo"
      @seleccionar="seleccionarCategoria"
    />
    <div v-else class="shrink-0 flex items-center gap-2 px-2.5 py-2 bg-[#00126D] h-[3.75rem]">
      <router-link
        :to="volverTo"
        aria-label="Volver"
        class="w-11 h-11 shrink-0 flex items-center justify-center rounded-xl bg-white/10 text-white hover:bg-white/20"
      >
        <ArrowLeft class="h-5 w-5" />
      </router-link>
      <span class="text-sm font-bold text-blue-100">Inventario</span>
    </div>

    <div v-if="error" role="alert" class="shrink-0 mx-3 mt-2 rounded-xl bg-red-100 p-2.5 text-sm text-red-800">{{ error }} <button type="button" class="underline font-bold ml-2" @click="reintentar">Reintentar</button></div>

    <div v-if="cargando" class="flex-1 p-3 space-y-2">
      <div v-for="n in 10" :key="n" class="h-14 rounded-xl bg-slate-200 animate-pulse"></div>
    </div>

    <div v-else-if="!detalle" class="flex-1 flex items-center justify-center p-8">
      <div class="text-center space-y-4"><p class="text-slate-500">No hay un conteo en curso.</p><button type="button" class="rounded-xl bg-[#00126D] text-white font-bold px-5 py-3 disabled:opacity-50" :disabled="busy || !!error" @click="iniciarConteo">Iniciar conteo</button></div>
    </div>

    <template v-else>
      <!-- Encabezado de columnas de la tabla (sticky, alineado al píxel con las filas) -->
      <div
        role="row"
        class="shrink-0 grid grid-cols-[minmax(0,1fr)_auto] sm:grid-cols-[minmax(0,1fr)_9.5rem_8.5rem] items-center gap-x-3 px-3.5 pl-[1.125rem] py-2 bg-slate-100 border-b border-slate-200 text-[11px] font-black uppercase tracking-wider text-slate-500"
      >
        <span role="columnheader">
          <template v-if="busquedaActiva">
            Resultados para “{{ busqueda.trim() }}” ({{ articulosVisibles.length }})
          </template>
          <template v-else>
            Artículo
          </template>
        </span>
        <span role="columnheader" class="hidden sm:block text-right">Referencia</span>
        <span role="columnheader" class="text-right">Conteo</span>
      </div>

      <!-- Tabla densa por grupos de triage -->
      <div role="table" aria-label="Artículos de inventario" class="flex-1 overflow-y-auto bg-white">
        <div v-if="!articulosVisibles.length" class="p-10 text-center text-sm text-slate-400">
          <template v-if="busquedaActiva">
            No se encontraron artículos que coincidan con “{{ busqueda.trim() }}”.
          </template>
          <template v-else>
            No hay artículos pendientes en esta categoría.
          </template>
        </div>

        <section v-for="grupo in gruposVisibles" :key="grupo.clave" role="rowgroup">
          <button
            v-if="grupo.colapsable"
            type="button"
            class="sticky top-0 z-10 w-full flex items-center justify-between px-3.5 py-1.5 text-[11px] font-black uppercase tracking-wider border-y border-slate-200/80 backdrop-blur"
            :class="grupo.estilo"
            :aria-expanded="!yaContadoColapsado"
            @click="yaContadoColapsado = !yaContadoColapsado"
          >
            <span>{{ grupo.titulo }} · {{ grupo.items.length }}</span>
            <ChevronDown
              class="h-4 w-4 transition-transform"
              :class="yaContadoColapsado ? '-rotate-90' : ''"
            />
          </button>
          <h2
            v-else
            class="sticky top-0 z-10 px-3.5 py-1.5 text-[11px] font-black uppercase tracking-wider border-y border-slate-200/80 backdrop-blur"
            :class="grupo.estilo"
          >
            {{ grupo.titulo }} · {{ grupo.items.length }}
          </h2>

          <div
            v-show="!grupo.colapsable || !yaContadoColapsado"
            class="divide-y divide-slate-100"
          >
            <ArticuloPill
              v-for="a in grupo.items"
              :key="a.id"
              :articulo="a"
              :categoria-nombre="busquedaActiva ? nombreCategoria(a.categoria_id) : undefined"
              @click="modalArticulo = a"
            />
          </div>
        </section>
      </div>

      <!-- Barra inferior: progreso, filtro táctil y cierre -->
      <div class="safe-area-bottom shrink-0 border-t border-slate-200 bg-white px-3 pt-2 pb-2">
        <div class="h-1 w-full rounded-full bg-slate-200 overflow-hidden mb-2">
          <div
            class="h-full rounded-full bg-emerald-500 transition-all"
            :style="{ width: `${progreso}%` }"
          ></div>
        </div>
        <div class="flex items-center gap-2">
          <span class="text-xs font-bold text-slate-600 tabular-nums whitespace-nowrap">
            {{ contados }} / {{ detalle.articulos.length }}
          </span>
          <button
            type="button"
            class="min-h-[2.5rem] px-3 rounded-xl border text-xs font-bold transition-colors active:scale-[0.97]"
            :class="soloPendientes
              ? 'bg-[#00126D] border-[#00126D] text-white'
              : 'bg-slate-50 border-slate-200 text-slate-600 hover:bg-slate-100'"
            :aria-pressed="soloPendientes"
            @click="soloPendientes = !soloPendientes"
          >
            Solo pendientes ({{ pendientes }})
          </button>
          <button
            v-if="!detalle.cerrado"
            type="button"
            class="ml-auto min-h-[2.5rem] px-4 rounded-xl bg-slate-900 text-white font-bold text-xs disabled:opacity-40 active:scale-[0.97]"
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
import { ArrowLeft, ChevronDown } from 'lucide-vue-next'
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
let solicitudInicio: string | null = null
const categoriaActual = ref<number | null>(null)
const busqueda = ref('')
const soloPendientes = ref(false)
const yaContadoColapsado = ref(false)
const modalArticulo = ref<Item | null>(null)

const volverTo = computed(() => ({
  name: auth.role === 'administrador' ? 'admin-hub' : 'personal-hub',
}))

const pendientes = computed(() => detalle.value?.articulos.filter(a => !a.lectura).length ?? 0)
const contados = computed(() => (detalle.value?.articulos.length ?? 0) - pendientes.value)
const progreso = computed(() => {
  const total = detalle.value?.articulos.length ?? 0
  return total ? Math.round((contados.value / total) * 100) : 0
})

const busquedaActiva = computed(() => busqueda.value.trim().length > 0)

function normalizar(texto: string) {
  return texto.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
}

const mapaCategorias = computed(() => {
  const mapa = new Map<number, string>()
  for (const c of categorias.value) mapa.set(c.id, c.nombre)
  return mapa
})

function nombreCategoria(id: number) {
  return mapaCategorias.value.get(id) ?? ''
}

const articulosVisibles = computed(() => {
  const todos = detalle.value?.articulos ?? []
  let base: Item[]
  if (busquedaActiva.value) {
    const q = normalizar(busqueda.value.trim())
    base = todos.filter(a =>
      normalizar(a.nombre).includes(q)
      || (a.alias && normalizar(a.alias).includes(q)),
    )
  } else {
    base = todos.filter(a => a.categoria_id === categoriaActual.value)
  }
  return soloPendientes.value ? base.filter(a => !a.lectura) : base
})

interface GrupoTriage {
  clave: string
  titulo: string
  estilo: string
  colapsable?: boolean
  items: Item[]
}

const gruposVisibles = computed<GrupoTriage[]>(() => {
  const base = articulosVisibles.value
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
      clave: 'atencion',
      titulo: 'Necesita atención',
      estilo: 'bg-red-50/95 text-red-800',
      items: [...urgentes, ...porPedir],
    })
  }
  if (sinContar.length) {
    grupos.push({
      clave: 'pendiente',
      titulo: 'Falta contar',
      estilo: 'bg-slate-50/95 text-slate-600',
      items: sinContar,
    })
  }
  if (contadosOk.length) {
    grupos.push({
      clave: 'contado',
      titulo: 'Ya contado',
      estilo: 'bg-emerald-50/95 text-emerald-700',
      colapsable: true,
      items: contadosOk,
    })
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

function seleccionarCategoria(id: number) {
  categoriaActual.value = id
  busqueda.value = ''
}

function mensaje(e: unknown) {
  error.value = (e as { response?: { data?: { detail?: string } } }).response?.data?.detail || 'No se pudo completar la operación. Intenta de nuevo.'
}

function elegirCategoriaInicial() {
  const activas = categorias.value.filter(c => detalle.value?.articulos.some(a => a.categoria_id === c.id))
  const conPendientes = activas.find(c => (resumenPorCategoria.value[c.id]?.pendientes ?? 0) > 0)
  categoriaActual.value = (conPendientes ?? activas[0])?.id ?? null
}

async function cargar() {
  cargando.value = true
  error.value = ''
  try {
    const [cs, counts] = await Promise.all([
      api.get('/inventario/categorias'),
      api.get<Conteo[]>('/inventario/conteos'),
    ])
    categorias.value = cs.data
    const abierto = counts.data.find(c => !c.cerrado)
    if (abierto) {
      solicitudInicio = null
      conteoId.value = abierto.id
      await cargarDetalle()
    }
  } catch (e) {
    mensaje(e)
  } finally {
    cargando.value = false
  }
}

async function reintentar() {
  if (conteoId.value) {
    error.value = ''
    try { await cargarDetalle() } catch (e) { mensaje(e) }
  } else {
    await cargar()
  }
}

async function iniciarConteo() {
  busy.value = true
  error.value = ''
  try {
    solicitudInicio ??= crypto.randomUUID()
    const respuesta = (await api.post('/inventario/conteos', { client_request_id: solicitudInicio })).data
    solicitudInicio = null
    if (respuesta.cerrado) {
      error.value = 'El conteo anterior ya se cerró. Vuelve a intentar para iniciar uno nuevo.'
      return
    }
    conteoId.value = respuesta.id
    await cargarDetalle()
  } catch (e) { mensaje(e) } finally { busy.value = false }
}

async function cargarDetalle() {
  if (!conteoId.value) return
  const recibido: Detalle = (await api.get(`/inventario/conteos/${conteoId.value}`)).data
  if (recibido.cerrado) {
    detalle.value = null
    conteoId.value = 0
    error.value = 'El conteo ya se cerró. Vuelve a intentar para iniciar uno nuevo.'
    return
  }
  detalle.value = recibido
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
  if (!window.confirm(pendientes.value ? `Hay ${pendientes.value} artículos pendientes. ¿Cerrar y publicar la lista de todos modos?` : '¿Cerrar el conteo y publicar la lista de compra?')) return
  busy.value = true
  try {
    await api.post(`/inventario/conteos/${conteoId.value}/cerrar`)
    detalle.value = null
    conteoId.value = 0
    categoriaActual.value = null
  } catch (e) {
    mensaje(e)
  } finally {
    busy.value = false
  }
}

onMounted(cargar)
</script>
