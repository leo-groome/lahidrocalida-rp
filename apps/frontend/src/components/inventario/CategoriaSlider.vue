<template>
  <nav aria-label="Categorías de inventario" class="shrink-0 bg-[#00126D] px-2.5 py-2">
    <!-- Modo búsqueda inline: reemplaza temporalmente el strip de categorías sin sumar altura -->
    <div v-if="buscando" class="flex items-center gap-2 h-11">
      <div class="relative flex-1 flex items-center">
        <Search class="pointer-events-none absolute left-3 h-4 w-4 text-blue-200" />
        <input
          ref="searchInputEl"
          :value="busqueda"
          type="search"
          placeholder="Buscar artículo en todo el inventario..."
          class="w-full h-11 pl-9 pr-9 rounded-xl bg-white/15 text-white placeholder:text-blue-200/80 text-sm font-semibold focus:outline-none focus:bg-white/20 focus:ring-2 focus:ring-white/40"
          @input="$emit('update:busqueda', ($event.target as HTMLInputElement).value)"
          @keydown.escape="cerrarBusqueda"
        />
        <button
          v-if="busqueda"
          type="button"
          aria-label="Limpiar búsqueda"
          class="absolute right-2 w-7 h-7 flex items-center justify-center rounded-lg text-blue-100 hover:bg-white/15"
          @click="$emit('update:busqueda', '')"
        >
          <X class="h-4 w-4" />
        </button>
      </div>
      <button
        type="button"
        class="h-11 px-3 shrink-0 rounded-xl bg-white/10 text-blue-100 text-xs font-bold hover:bg-white/20 active:scale-[0.97]"
        @click="cerrarBusqueda"
      >
        Listo
      </button>
    </div>

    <!-- Barra unificada: Volver + Scroll táctil de categorías + Buscar -->
    <div v-else class="flex items-center gap-2 h-11">
      <router-link
        :to="volverTo"
        aria-label="Volver"
        class="w-11 h-11 shrink-0 flex items-center justify-center rounded-xl bg-white/10 text-white hover:bg-white/20 active:scale-[0.96] transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-white/50"
      >
        <ArrowLeft class="h-5 w-5" />
      </router-link>

      <div
        class="no-scrollbar flex-1 flex items-center gap-1.5 overflow-x-auto scroll-smooth snap-x py-0.5"
      >
        <button
          v-for="c in categorias"
          :key="c.id"
          :ref="(el) => setChipRef(c.id, el)"
          type="button"
          class="snap-start shrink-0 h-10 px-3.5 rounded-xl flex items-center gap-2 transition-all active:scale-[0.97] focus:outline-none focus-visible:ring-2 focus-visible:ring-white/50"
          :class="c.id === activa
            ? 'bg-white text-[#00126D] shadow-sm'
            : 'bg-white/10 text-blue-100 hover:bg-white/15'"
          :aria-current="c.id === activa ? 'true' : undefined"
          @click="$emit('seleccionar', c.id)"
        >
          <span class="font-bold text-sm whitespace-nowrap">{{ c.nombre }}</span>
          <span
            v-if="resumen[c.id]?.atencion"
            class="min-w-[1.25rem] h-5 px-1.5 rounded-full bg-amber-400 text-[#00126D] text-[11px] font-black tabular-nums flex items-center justify-center"
            :title="`${resumen[c.id].atencion} requieren atención`"
          >
            {{ resumen[c.id].atencion }}
          </span>
          <span
            v-else-if="resumen[c.id]?.pendientes"
            class="text-[11px] font-bold tabular-nums"
            :class="c.id === activa ? 'text-[#00126D]/60' : 'text-blue-200/70'"
          >
            {{ resumen[c.id].pendientes }}
          </span>
        </button>
      </div>

      <button
        type="button"
        aria-label="Buscar artículo"
        class="w-11 h-11 shrink-0 flex items-center justify-center rounded-xl transition-all active:scale-[0.96] focus:outline-none focus-visible:ring-2 focus-visible:ring-white/50"
        :class="busqueda ? 'bg-amber-400 text-[#00126D]' : 'bg-white/10 text-white hover:bg-white/20'"
        @click="abrirBusqueda"
      >
        <Search class="h-5 w-5" />
      </button>
    </div>
  </nav>
</template>

<script setup lang="ts">
import { ref, nextTick, watch } from 'vue'
import type { RouteLocationRaw } from 'vue-router'
import { ArrowLeft, Search, X } from 'lucide-vue-next'
import type { Catalogo } from './types'

export interface ResumenCategoria {
  pendientes: number
  atencion: number
}

const props = defineProps<{
  categorias: Catalogo[]
  /** Resumen por id de categoría: pendientes de revisar y en atención (pedir/urgente). */
  resumen: Record<number, ResumenCategoria>
  /** Id de la categoría activa; null si todavía no hay ninguna seleccionable. */
  activa: number | null
  /** Destino del botón volver integrado en la barra. */
  volverTo: RouteLocationRaw
  /** Texto de búsqueda global (v-model:busqueda). */
  busqueda: string
}>()

const emit = defineEmits<{
  seleccionar: [id: number]
  'update:busqueda': [valor: string]
}>()

const buscando = ref(false)
const searchInputEl = ref<HTMLInputElement | null>(null)

async function abrirBusqueda() {
  buscando.value = true
  await nextTick()
  searchInputEl.value?.focus()
}

function cerrarBusqueda() {
  buscando.value = false
  if (props.busqueda) emit('update:busqueda', '')
}

const chips = new Map<number, HTMLButtonElement>()

function setChipRef(id: number, el: Element | { $el: Element } | null) {
  if (!el) {
    chips.delete(id)
    return
  }
  const node = el instanceof Element ? el : (el as { $el: Element }).$el
  chips.set(id, node as HTMLButtonElement)
}

watch(
  () => props.activa,
  async (id) => {
    if (id === null) return
    await nextTick()
    chips.get(id)?.scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' })
  },
  { immediate: true },
)
</script>

<style scoped>
.no-scrollbar {
  scrollbar-width: none;
  -ms-overflow-style: none;
}
.no-scrollbar::-webkit-scrollbar {
  display: none;
}
</style>
