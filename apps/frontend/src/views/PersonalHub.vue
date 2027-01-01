<template>
  <main class="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-slate-100 p-5 sm:p-8">
    <section class="mx-auto max-w-5xl">
      <div class="mb-8 flex items-center justify-between gap-4">
        <div>
          <p class="text-xs font-black uppercase tracking-[0.2em] text-blue-600">{{ auth.user?.nombre }}</p>
          <h1 class="mt-2 text-3xl font-black tracking-tight text-slate-900 sm:text-4xl">¿A qué área deseas entrar?</h1>
          <p class="mt-2 text-sm text-slate-500">Elige el módulo que necesitas operar.</p>
        </div>
        <button
          class="rounded-xl px-4 py-2 text-sm font-bold text-slate-500 transition hover:bg-white hover:text-red-600"
          @click="logout"
        >
          Cerrar sesión
        </button>
      </div>

      <div v-if="areasDisponibles.length > 0" class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <router-link
          v-for="area in areasDisponibles"
          :key="area.name"
          :to="{ name: area.name }"
          class="group flex flex-col rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition hover:-translate-y-1 hover:border-blue-200 hover:shadow-xl"
        >
          <component :is="area.icon" class="mb-5 h-9 w-9 text-blue-600 transition group-hover:scale-110" />
          <h2 class="text-xl font-black text-slate-800">{{ area.title }}</h2>
          <p class="mt-2 text-sm leading-6 text-slate-500">{{ area.description }}</p>
          <span class="mt-auto pt-5 inline-block text-sm font-bold text-blue-600">Entrar →</span>
        </router-link>
      </div>

      <div v-else class="rounded-2xl border border-amber-200 bg-amber-50 p-8 text-center">
        <AlertTriangle class="mx-auto mb-4 h-10 w-10 text-amber-500" />
        <h2 class="text-lg font-black text-amber-900">Acceso no configurado</h2>
        <p class="mt-2 text-sm text-amber-700">
          Tu cuenta todavía no tiene ningún módulo habilitado. Pide a un administrador que te dé
          acceso a Cocina, Meseros, Caja, Compras, Inventario o Lista de compra desde la sección
          de Usuarios.
        </p>
      </div>
    </section>
  </main>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { AlertTriangle, ChefHat, ClipboardList, Package, ReceiptText, ShoppingCart, UtensilsCrossed } from 'lucide-vue-next'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import type { Modulo } from '@/utils/permisos'

const router = useRouter()
const auth = useAuthStore()

interface Area {
  name: string
  modulo?: Modulo
  title: string
  description: string
  icon: unknown
}

const todasLasAreas: Area[] = [
  { name: 'registro-rapido', modulo: 'compras', title: 'Compras', description: 'Registrar gastos y compras.', icon: ShoppingCart },
  { name: 'inventario', modulo: 'inventario', title: 'Inventario', description: 'Contar existencias por categoría.', icon: Package },
  { name: 'inventario-compras', modulo: 'lista_compras', title: 'Lista de compra', description: 'Qué pedir según el último conteo, por proveedor.', icon: ClipboardList },
  { name: 'mesero', modulo: 'mesero', title: 'Mesero', description: 'Tomar pedidos y dar seguimiento a las mesas.', icon: UtensilsCrossed },
  { name: 'caja', modulo: 'caja', title: 'Caja', description: 'Cobrar pedidos, gestionar turnos y revisar el corte.', icon: ReceiptText },
  { name: 'kds-manager', modulo: 'cocina', title: 'Cocina', description: 'Preparar y entregar los pedidos de cocina.', icon: ChefHat },
]

const areasDisponibles = computed(() => {
  const areas = todasLasAreas.filter(area => area.modulo && auth.tieneAcceso(area.modulo))
  return areas
})

function logout() {
  auth.logout()
  router.replace({ name: 'login' })
}
</script>
