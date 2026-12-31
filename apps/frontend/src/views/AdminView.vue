<template>
  <div class="flex h-dvh bg-slate-50 font-sans selection:bg-blue-100 selection:text-blue-900 overflow-hidden">
    <!-- Sidebar Navegación -->
    <AdminSidebar 
      :active-tab="activeTab" 
      :is-open="menuOpen"
      @close="menuOpen = false"
      :user-name="auth.user?.nombre || 'Administrador'"
      @select-tab="selectTab" 
      @logout="() => { auth.logout(); router.push('/login') }"
    />

    <!-- Backdrop del drawer (solo móvil) -->
    <div
      v-if="menuOpen"
      class="fixed inset-0 z-30 bg-slate-900/60 lg:hidden"
      @click="menuOpen = false"
    ></div>

    <!-- Contenido Principal -->
    <div class="flex-1 flex flex-col min-w-0 relative h-dvh overflow-hidden">
      <!-- Topbar -->
      <AdminTopbar 
        :title="currentTabName" 
        :subtitle="currentTabSubtitle"
        :user-name="auth.user?.nombre || 'Administrador'"
        @toggle-menu="menuOpen = !menuOpen"
      />

      <!-- Scrollable Content Area -->
      <main class="flex-1 overflow-y-auto p-3 sm:p-4 md:p-8 scroll-smooth custom-scrollbar safe-area-bottom">
        <div class="max-w-[1400px] mx-auto">
          
          <keep-alive>
            <component 
              ref="seccionActiva"
              :is="currentSectionComponent"
              :key="`${activeTab}-${refreshKey}`"
              @new-gasto="handleNewGasto"
              @edit-gasto="handleEditGasto"
              @new-platillo="openNewPlatilloModal"
              @edit-platillo="editPlatillo"
              @new-user="openNewUsuarioModal"
              @edit-user="editUsuario"
            />
          </keep-alive>

        </div>
      </main>
    </div>

    <!-- MODALES GLOBALES (Mantenidos desde original con leve ajuste visual) -->
    <AdminModals
      v-if="showPlatilloModal"
      :show-platillo-modal="showPlatilloModal"
      :editing-platillo="editingPlatillo"
      @close-platillo-modal="closePlatilloModal"
      @save-platillo="savePlatillo"
    />

    <UsuarioModal
      v-if="showUsuarioModal"
      :key="editingUsuario?.id ?? 'nuevo'"
      ref="usuarioModal"
      :usuario="editingUsuario"
      @close="closeUsuarioModal"
      @save="saveUsuario"
    />

    <!-- Modal Gasto NUEVO -->
    <GastoFormModal
      v-if="showGastoModal"
      :initial-data="editingGastoData"
      @close="showGastoModal = false"
      @save="handleGastoSaved"
    />

  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import api from '@/api/client'

// Componentes Nucleo
import AdminSidebar from '@/components/admin/AdminSidebar.vue'
import AdminTopbar from '@/components/admin/AdminTopbar.vue'

// Secciones
import DashboardSection from '@/components/admin/sections/DashboardSection.vue'
import GastosSection from '@/components/admin/sections/GastosSection.vue'
import PlatillosSection from '@/components/admin/sections/PlatillosSection.vue'
import UsuarioModal from '@/components/admin/UsuarioModal.vue'
import UsuariosSection from '@/components/admin/sections/UsuariosSection.vue'
import ConfiguracionSection from '@/components/admin/sections/ConfiguracionSection.vue'
import TurnosSection from '@/components/admin/sections/TurnosSection.vue'
import RecursosHumanosSection from '@/components/admin/sections/RecursosHumanosSection.vue'
import InventarioArticulosSection from '@/components/admin/sections/InventarioArticulosSection.vue'

// Modales y Formas
import AdminModals from '@/components/AdminModals.vue'
import GastoFormModal from '@/components/gastos/GastoFormModal.vue'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

// Seguridad
if (auth.user?.rol !== 'administrador') {
  router.replace({ name: 'login' })
}

// Navegación - Sincronizar con URL
const activeTab = ref(route.query.tab as string || 'dashboard')

// Watcher para cambios en la URL (al navegar vía sidebar o histórico)
watch(() => route.query.tab, (newTab) => {
  if (newTab && typeof newTab === 'string') {
    activeTab.value = newTab
  }
}, { immediate: true })

// Función para cambiar de pestaña actualizando la URL
const menuOpen = ref(false)
// Remonta la sección activa tras guardar (reemplaza window.location.reload)
const refreshKey = ref(0)

const selectTab = (id: string) => {
  menuOpen.value = false
  activeTab.value = id
  router.push({ query: { ...route.query, tab: id } })
}

const sections: Record<string, { name: string, subtitle: string, component: any }> = {
  dashboard: { 
    name: 'Analíticas', 
    subtitle: 'Visión general del rendimiento del restaurante.',
    component: DashboardSection 
  },
  gastos: {
    name: 'Egresos',
    subtitle: 'Gestión de compras, nómina y proveedores.',
    component: GastosSection
  },
  turnos: {
    name: 'Turnos',
    subtitle: 'Historial de turnos y arqueos de caja.',
    component: TurnosSection
  },
  menu: { 
    name: 'Menú', 
    subtitle: 'Administra tus platillos, precios y categorías.',
    component: PlatillosSection 
  },
  inventario: {
    name: 'Inventario',
    subtitle: 'Catálogo, categorías y mínimos usados en el conteo.',
    component: InventarioArticulosSection
  },
  usuarios: {
    name: 'Equipo',
    subtitle: 'Colaboradores y permisos de acceso.',
    component: UsuariosSection
  },
  rrhh: {
    name: 'Recursos Humanos',
    subtitle: 'Horas trabajadas y registro de asistencia.',
    component: RecursosHumanosSection
  },
  configuracion: { 
    name: 'Ajustes', 
    subtitle: 'Parámetros globales del sistema e impresión.',
    component: ConfiguracionSection 
  }
}

const currentTabName = computed(() => sections[activeTab.value]?.name || '')
const currentTabSubtitle = computed(() => sections[activeTab.value]?.subtitle || '')
const currentSectionComponent = computed(() => sections[activeTab.value]?.component)

// --- LÓGICA DE MODALES ---
const showPlatilloModal = ref(false)
const showUsuarioModal = ref(false)
const editingPlatillo = ref<any>(null)
const editingUsuario = ref<any>(null)

const openNewPlatilloModal = () => {
  editingPlatillo.value = null
  showPlatilloModal.value = true
}

const editPlatillo = (platillo: any) => {
  editingPlatillo.value = platillo
  showPlatilloModal.value = true
}

const closePlatilloModal = () => {
  showPlatilloModal.value = false
  editingPlatillo.value = null
}

const savePlatillo = async (data: any) => {
  try {
    if (editingPlatillo.value) {
      await api.put(`/platillos/${editingPlatillo.value.id}`, data)
    } else {
      await api.post('/platillos/', data)
    }
    closePlatilloModal()
    refreshKey.value++
  } catch (error) {
    alert('Error al guardar platillo')
  }
}

// LOGICA GASTOS
const showGastoModal = ref(false)
const editingGastoData = ref(null)

const handleNewGasto = () => {
  editingGastoData.value = null
  showGastoModal.value = true
}

const handleEditGasto = (gasto: any) => {
  editingGastoData.value = gasto
  showGastoModal.value = true
}

// Sección activa (keep-alive): GastosSection expone loadAll para recargar Historial/Resumen.
const seccionActiva = ref<{ loadAll?: () => void } | null>(null)

const handleGastoSaved = () => {
  showGastoModal.value = false
  seccionActiva.value?.loadAll?.()
}

// LOGICA USUARIOS
const openNewUsuarioModal = () => {
  editingUsuario.value = null
  showUsuarioModal.value = true
}

const editUsuario = (user: any) => {
  editingUsuario.value = user
  showUsuarioModal.value = true
}

const closeUsuarioModal = () => {
  showUsuarioModal.value = false
  editingUsuario.value = null
}

const usuarioModal = ref<{ fallo: (msg: string) => void } | null>(null)

const saveUsuario = async ({ data, pago, horario }: { data: any; pago: any; horario: any[] | null }) => {
  try {
    let usuarioId: number
    if (editingUsuario.value) {
      usuarioId = editingUsuario.value.id
      if (Object.keys(data).length) await api.put(`/usuarios/${usuarioId}`, data)
    } else {
      usuarioId = (await api.post('/usuarios/', data)).data.id
    }
    if (pago) await api.put(`/nomina/empleados/${usuarioId}/pago`, pago)
    if (horario) await api.put(`/nomina/empleados/${usuarioId}/horario`, { dias: horario })
    closeUsuarioModal()
    refreshKey.value++
  } catch (e: any) {
    const d = e?.response?.data?.detail
    usuarioModal.value?.fallo(typeof d === 'string' ? d : 'No se pudo guardar el usuario')
  }
}
</script>


<style>
.custom-scrollbar::-webkit-scrollbar {
  width: 6px;
}
.custom-scrollbar::-webkit-scrollbar-track {
  background: transparent;
}
.custom-scrollbar::-webkit-scrollbar-thumb {
  background: #e2e8f0;
  border-radius: 10px;
}
.custom-scrollbar::-webkit-scrollbar-thumb:hover {
  background: #cbd5e1;
}

/* Transitions */
.fade-enter-active, .fade-leave-active {
  transition: opacity 0.3s ease;
}
.fade-enter-from, .fade-leave-to {
  opacity: 0;
}
</style>
