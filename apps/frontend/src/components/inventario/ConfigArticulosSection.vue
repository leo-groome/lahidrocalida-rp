<template>
  <section class="space-y-4">
    <div class="bg-white border border-slate-200 rounded-xl p-5">
      <h2 class="text-lg font-black text-slate-800">{{ editando ? 'Editar artículo' : 'Agregar artículo' }}</h2>
      <form class="grid gap-3 sm:grid-cols-2 mt-4" @submit.prevent="$emit('guardar')">
        <label class="text-sm font-bold text-slate-600">
          Nombre para pedir
          <input v-model.trim="form.nombre" required maxlength="150" class="field">
        </label>
        <label class="text-sm font-bold text-slate-600">
          Alias
          <input v-model.trim="form.alias" maxlength="150" class="field">
        </label>
        <label class="text-sm font-bold text-slate-600">
          Categoría
          <select v-model.number="form.categoria_id" required class="field">
            <option :value="0" disabled>Selecciona</option>
            <option v-for="c in categorias" :key="c.id" :value="c.id">{{ c.nombre }}</option>
          </select>
        </label>
        <label class="text-sm font-bold text-slate-600">
          Unidad de conteo
          <input v-model.trim="form.unidad" required maxlength="20" placeholder="kg, pieza, paquete…" class="field">
        </label>
        <label class="text-sm font-bold text-slate-600">
          Mínimo (opcional)
          <input v-model="form.minimo" type="number" min="0" step="0.001" class="field">
        </label>
        <label class="text-sm font-bold text-slate-600">
          Objetivo (opcional)
          <input v-model="form.objetivo" type="number" min="0" step="0.001" class="field">
        </label>
        <label class="text-sm font-bold text-slate-600">
          Proveedor preferido
          <select v-model="form.proveedor_id" class="field">
            <option value="">Sin definir</option>
            <option v-for="p in proveedores" :key="p.id" :value="p.id">{{ p.nombre }}</option>
          </select>
        </label>
        <label class="text-sm font-bold text-slate-600">
          Artículo de compras vinculado
          <select v-model="form.articulo_id" class="field">
            <option value="">Sin vincular</option>
            <option v-for="a in catalogo" :key="a.id" :value="a.id">{{ a.nombre }} ({{ a.unidad }})</option>
          </select>
        </label>
        <label class="flex items-center gap-2 text-sm font-bold text-slate-600 sm:col-span-2">
          <input v-model="form.activo" type="checkbox" class="h-5 w-5 rounded border-slate-300">
          Activo
        </label>
        <div class="flex gap-2 sm:col-span-2">
          <button type="submit" class="min-h-[3rem] px-5 rounded-xl bg-[#00126D] text-white font-black text-sm disabled:opacity-40" :disabled="busy">
            Guardar
          </button>
          <button type="button" class="min-h-[3rem] px-5 rounded-xl bg-slate-100 text-slate-600 font-black text-sm" @click="$emit('limpiar')">
            Limpiar
          </button>
        </div>
      </form>
    </div>

    <div class="bg-white border border-slate-200 rounded-xl overflow-hidden">
      <h2 class="font-black text-sm uppercase tracking-wide text-slate-500 bg-slate-50 px-4 py-2.5 border-b border-slate-200">
        Artículos de inventario
      </h2>
      <button
        v-for="a in articulos"
        :key="a.id"
        type="button"
        class="w-full text-left px-4 py-3 flex items-center justify-between gap-3 border-b border-slate-100 last:border-b-0 hover:bg-slate-50 min-h-[3rem]"
        @click="$emit('editar', a)"
      >
        <span class="text-slate-800 font-medium truncate">
          {{ a.nombre }} · {{ a.unidad }}
          <span v-if="!a.activo" class="text-slate-400 font-normal">· inactivo</span>
        </span>
        <span class="text-blue-700 text-sm font-bold shrink-0">Editar</span>
      </button>
      <p v-if="!articulos.length" class="px-4 py-6 text-center text-slate-400 text-sm">Sin artículos todavía.</p>
    </div>
  </section>
</template>

<script setup lang="ts">
import type { Catalogo, Item } from './types'

export interface FormArticulo {
  nombre: string
  alias: string
  articulo_id: string | number
  categoria_id: number
  unidad: string
  minimo: string
  objetivo: string
  proveedor_id: string | number
  activo: boolean
}

defineProps<{
  categorias: Catalogo[]
  proveedores: Catalogo[]
  catalogo: Catalogo[]
  articulos: Item[]
  editando: number | null
  busy: boolean
}>()

defineEmits<{
  guardar: []
  limpiar: []
  editar: [articulo: Item]
}>()

const form = defineModel<FormArticulo>('form', { required: true })
</script>

<style scoped>
.field {
  margin-top: 0.25rem;
  display: block;
  width: 100%;
  border-radius: 0.75rem;
  border: 1px solid #cbd5e1;
  background: white;
  padding: 0.75rem;
  font-weight: 500;
}
.field:focus {
  outline: none;
  border-color: #2563eb;
  box-shadow: 0 0 0 4px rgb(37 99 235 / 0.1);
}
</style>
