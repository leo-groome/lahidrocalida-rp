<template>
  <section class="space-y-4">
    <p class="text-sm text-slate-500 bg-white border border-slate-200 rounded-xl px-4 py-3">
      Solo incluye artículos marcados para pedir o con cantidad en o debajo del mínimo. Los pendientes y mínimos sin definir requieren revisión manual.
    </p>
    <p v-if="!grupos.length" class="bg-white border border-slate-200 rounded-xl p-6 text-center text-slate-500">
      No hay artículos marcados para comprar en este conteo.
    </p>
    <div v-for="grupo in grupos" :key="grupo.nombre" class="bg-white border border-slate-200 rounded-xl overflow-hidden">
      <h2 class="font-black text-sm uppercase tracking-wide text-slate-500 bg-slate-50 px-4 py-2.5 border-b border-slate-200">
        {{ grupo.nombre }}
      </h2>
      <div v-for="a in grupo.items" :key="a.id" class="px-4 py-3 flex items-center justify-between gap-3 border-b border-slate-100 last:border-b-0">
        <div class="min-w-0">
          <p class="font-bold text-slate-800 truncate">{{ a.nombre }}</p>
          <p class="text-xs text-slate-500">
            {{ a.lectura?.cantidad ?? a.lectura?.estado }}
            <template v-if="a.lectura?.cantidad !== null && a.lectura?.cantidad !== undefined">{{ a.unidad }}</template>
          </p>
        </div>
        <span
          class="shrink-0 text-xs font-black px-3 py-1.5 rounded-full"
          :class="a.cantidad_sugerida !== null && a.cantidad_sugerida !== undefined ? 'bg-blue-50 text-blue-700' : 'bg-slate-100 text-slate-500'"
        >
          {{ a.cantidad_sugerida !== null && a.cantidad_sugerida !== undefined ? `Pedir ${a.cantidad_sugerida} ${a.unidad}` : 'Cantidad por definir' }}
        </span>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import type { Grupo } from './types'

defineProps<{
  grupos: Grupo[]
}>()
</script>
