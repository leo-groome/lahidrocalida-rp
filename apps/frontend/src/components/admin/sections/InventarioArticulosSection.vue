<template>
  <section class="space-y-4">
    <p v-if="error" role="alert" class="rounded-xl bg-red-100 p-3 text-sm text-red-800">{{ error }}</p>
    <CategoriasInventario :categorias="categorias" @cambio="cargar" />
    <ConfigArticulosSection
      v-model:form="form"
      :categorias="categorias"
      :proveedores="proveedores"
      :catalogo="catalogo"
      :articulos="articulos"
      :editando="editando"
      :busy="busy"
      @guardar="guardarConfig"
      @limpiar="resetForm"
      @editar="editar"
    />
  </section>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import api from '@/api/client'
import CategoriasInventario from '@/components/inventario/CategoriasInventario.vue'
import ConfigArticulosSection from '@/components/inventario/ConfigArticulosSection.vue'
import type { FormArticulo } from '@/components/inventario/ConfigArticulosSection.vue'
import type { Catalogo, Item } from '@/components/inventario/types'

const error = ref('')
const busy = ref(false)
const categorias = ref<Catalogo[]>([])
const proveedores = ref<Catalogo[]>([])
const catalogo = ref<Catalogo[]>([])
const articulos = ref<Item[]>([])
const editando = ref<number | null>(null)

const empty = (): FormArticulo => ({ nombre: '', alias: '', articulo_id: '', categoria_id: 0, unidad: '', minimo: '', objetivo: '', proveedor_id: '', activo: true })
const form = ref<FormArticulo>(empty())

function mensaje(e: unknown) {
  error.value = (e as { response?: { data?: { detail?: string } } }).response?.data?.detail || 'No se pudo completar la operación. Intenta de nuevo.'
}

async function cargar() {
  try {
    const [cs, ps, as, ins] = await Promise.all([
      api.get('/inventario/categorias'),
      api.get('/gastos/proveedores'),
      api.get('/gastos/articulos'),
      api.get('/inventario/articulos'),
    ])
    categorias.value = cs.data
    proveedores.value = ps.data
    catalogo.value = as.data
    articulos.value = ins.data
  } catch (e) {
    mensaje(e)
  }
}

function resetForm() {
  form.value = empty()
  editando.value = null
}

function editar(a: Item) {
  editando.value = a.id
  form.value = {
    nombre: a.nombre,
    alias: a.alias ?? '',
    articulo_id: a.articulo_id ?? '',
    categoria_id: a.categoria_id,
    unidad: a.unidad,
    minimo: a.minimo ?? '',
    objetivo: a.objetivo ?? '',
    proveedor_id: a.proveedor_id ?? '',
    activo: a.activo,
  }
}

async function guardarConfig() {
  busy.value = true
  error.value = ''
  const f = form.value
  const data = { ...f, alias: f.alias || null, minimo: f.minimo || null, objetivo: f.objetivo || null, proveedor_id: f.proveedor_id || null, articulo_id: f.articulo_id || null }
  try {
    if (editando.value) await api.put(`/inventario/articulos/${editando.value}`, data)
    else await api.post('/inventario/articulos', data)
    resetForm()
    await cargar()
  } catch (e) {
    mensaje(e)
  } finally {
    busy.value = false
  }
}

onMounted(cargar)

defineExpose({ loadAll: cargar })
</script>
