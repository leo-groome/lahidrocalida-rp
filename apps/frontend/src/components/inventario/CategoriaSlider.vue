<template>
  <nav aria-label="Categorías de inventario" class="shrink-0 bg-[#00126D] py-2.5">
    <div class="flex items-center gap-1.5 px-1.5">
      <button
        type="button"
        aria-label="Categoría anterior"
        class="shrink-0 w-10 h-10 flex items-center justify-center rounded-full bg-white/10 text-white disabled:opacity-20 focus:outline-none focus-visible:ring-4 focus-visible:ring-white/40"
        :disabled="currentIndex <= 0"
        @click="ir(currentIndex - 1)"
      >
        <ChevronLeft class="h-6 w-6" />
      </button>

      <div
        ref="scrollerEl"
        class="no-scrollbar flex-1 flex items-center gap-3 overflow-x-auto scroll-smooth snap-x snap-mandatory px-2 py-1.5"
      >
        <button
          v-for="(c, i) in categorias"
          :key="c.id"
          :ref="(el) => setChipRef(c.id, el)"
          type="button"
          class="snap-center shrink-0 flex flex-col items-center justify-center gap-1 rounded-3xl border-2 px-2 transition-all active:scale-[0.97] focus:outline-none focus-visible:ring-4 focus-visible:ring-white/40"
          :class="c.id === activa
            ? 'w-36 h-20 sm:w-48 sm:h-24 bg-white border-white text-[#00126D] shadow-lg'
            : 'w-24 h-14 sm:w-28 sm:h-16 bg-white/10 border-transparent text-blue-100 opacity-70 scale-95'"
          :aria-current="c.id === activa ? 'true' : undefined"
          @click="ir(i)"
        >
          <span
            class="font-black text-center leading-tight line-clamp-2"
            :class="c.id === activa ? 'text-base sm:text-lg' : 'text-xs'"
          >{{ c.nombre }}</span>
          <span
            v-if="resumen[c.id]?.atencion"
            class="min-w-[1.5rem] h-5 px-1.5 rounded-full bg-amber-400 text-[#00126D] text-[11px] font-black flex items-center justify-center shrink-0"
          >
            {{ resumen[c.id].atencion }} por pedir
          </span>
          <span
            v-else-if="resumen[c.id]?.pendientes"
            class="text-[11px] font-bold shrink-0"
            :class="c.id === activa ? 'text-[#00126D]/60' : 'text-white/50'"
          >
            {{ resumen[c.id].pendientes }} pend.
          </span>
        </button>
      </div>

      <button
        type="button"
        aria-label="Siguiente categoría"
        class="shrink-0 w-10 h-10 flex items-center justify-center rounded-full bg-white/10 text-white disabled:opacity-20 focus:outline-none focus-visible:ring-4 focus-visible:ring-white/40"
        :disabled="currentIndex >= categorias.length - 1"
        @click="ir(currentIndex + 1)"
      >
        <ChevronRight class="h-6 w-6" />
      </button>
    </div>

    <!-- Indicador de posición: dónde estás dentro de la lista de categorías -->
    <div class="flex items-center justify-center gap-1 pt-1.5">
      <span
        v-for="c in categorias"
        :key="c.id"
        class="h-1.5 rounded-full transition-all"
        :class="c.id === activa ? 'w-4 bg-white' : 'w-1.5 bg-white/30'"
      ></span>
    </div>
  </nav>
</template>

<script setup lang="ts">
import { computed, nextTick, watch } from 'vue'
import { ChevronLeft, ChevronRight } from 'lucide-vue-next'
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
}>()

const emit = defineEmits<{
  seleccionar: [id: number]
}>()

const currentIndex = computed(() => props.categorias.findIndex((c) => c.id === props.activa))

function ir(index: number) {
  const c = props.categorias[index]
  if (c) emit('seleccionar', c.id)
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

// Al activarse una categoría (por tap, flechas, o selección por defecto), la centra
// en el slider para que siempre se vea grande y en el centro.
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
/* Tailwind no trae utilidad para ocultar la scrollbar nativa; se oculta a propósito
   para que el slider se lea como un carrusel deslizable, no como una lista con scrollbar. */
.no-scrollbar {
  scrollbar-width: none;
  -ms-overflow-style: none;
}
.no-scrollbar::-webkit-scrollbar {
  display: none;
}
</style>
