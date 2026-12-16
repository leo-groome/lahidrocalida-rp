<script setup lang="ts">
import { onMounted, onUnmounted, ref, computed } from 'vue'
import { api } from '../api/client'
import { useAuthStore } from '../stores/auth'
import { usePedidosStore } from '../stores/pedidos'
import { useRouter } from 'vue-router'
import { formatElapsed } from '@/utils/dateUtils'
import { EstadoArticuloPedido, EstadoPedido, esBebida } from '@/constants/estados'
import { etapaCocina } from '@/utils/kds'
import { 
  Flame, 
  CheckCircle, 
  PackageCheck, 
  RotateCcw, 
  Search, 
  AlertCircle,
  LayoutDashboard,
  Clock,
  Utensils,
  Package,
  Car,
  Circle,
  ShieldCheck
} from 'lucide-vue-next'

interface Articulo {
  id: number
  cantidad: number
  precio_cobrado: string | number
  modificaciones?: string | null
  estado_item: EstadoArticuloPedido
  platillo?: { nombre: string; kds_name?: string | null; categoria?: string | null }
}

interface Pedido {
  id: number
  numero_display: string
  nombre_cliente: string | null
  mesa: string | null
  tipo_orden: 'aqui' | 'llevar' | 'uber_eats'
  estado: EstadoPedido
  articulos_pedido?: Articulo[]
  fecha_creacion: string
}

const auth = useAuthStore()
const pedidosStore = usePedidosStore()
const router = useRouter()

const error = ref<string | null>(null)
const selectedPedidoId = ref<number | null>(null)
let timer: number | undefined

const pedidosActivos = computed(() => {
  return pedidosStore.pedidosKDS
    // CUENTA_SOLICITADA se incluye: pedir la cuenta no debe sacar la comanda
    // de cocina mientras le falten artículos por preparar/entregar (VAL-292).
    .filter(p => ([EstadoPedido.PENDIENTE, EstadoPedido.PREPARANDO, EstadoPedido.LISTO, EstadoPedido.ENTREGADO, EstadoPedido.CUENTA_SOLICITADA] as string[]).includes(p.estado))
    .map(p => {
      const articulosVisibles = (p.articulos_pedido || []).filter(a =>
        ([EstadoArticuloPedido.PENDIENTE, EstadoArticuloPedido.PREPARANDO, EstadoArticuloPedido.LISTO] as string[]).includes(a.estado_item) &&
        !esBebida(a.platillo?.categoria)
      )

      return {
        ...p,
        articulos_pedido: articulosVisibles
      }
    })
    .filter(p => (p.articulos_pedido || []).length > 0)
})

const pedidosRecienCompletados = computed(() => {
  const hace20Minutos = Date.now() - (20 * 60 * 1000)

  return pedidosStore.pedidosKDS
    .filter(p => {
      if (p.estado !== EstadoPedido.LISTO) return false
      const tiempoCreacion = new Date(p.fecha_creacion).getTime()
      return tiempoCreacion >= hace20Minutos
    })
    // Igual que en pedidosActivos: las bebidas no cuentan para el resumen de
    // cocina (íconos/contador), si no, inflan la vista con artículos que
    // nunca pasaron por KDS.
    .map(p => ({
      ...p,
      articulos_pedido: (p.articulos_pedido || []).filter(a => !esBebida(a.platillo?.categoria))
    }))
    .sort((a, b) => new Date(b.fecha_creacion).getTime() - new Date(a.fecha_creacion).getTime())
})

const selectedPedido = computed(() => {
  return pedidosActivos.value.find(p => p.id === selectedPedidoId.value)
})

const vistaActual = ref<'activos' | 'completados' | 'disponibilidad'>('activos')

const platillos = ref<any[]>([])
const searchPlatillo = ref('')
const loading_platillos = ref(false)

const pedidosMostrados = computed(() => {
  if (vistaActual.value === 'completados') {
    return pedidosRecienCompletados.value as Pedido[]
  }
  
  const activos = pedidosActivos.value as Pedido[]
  
  return activos.sort((a, b) => {
    const tiempoA = new Date(a.fecha_creacion).getTime()
    const tiempoB = new Date(b.fecha_creacion).getTime()
    const diffA = Date.now() - tiempoA
    const diffB = Date.now() - tiempoB
    
    const urgentA = diffA > 10 * 60 * 1000
    const urgentB = diffB > 10 * 60 * 1000
    
    if (urgentA && !urgentB) return -1
    if (!urgentA && urgentB) return 1
    if (tiempoA !== tiempoB) return tiempoA - tiempoB
    return (a.numero_display || '').localeCompare(b.numero_display || '')
  })
})

const loading = computed(() => pedidosStore.loading)

function recuperarPedido(pedido: any) {
  updateEstadoPedidoOptimistic(pedido, EstadoPedido.PREPARANDO)
}

async function cargarPlatillos() {
  if (loading_platillos.value) return
  loading_platillos.value = true
  try {
    const response = await api.get('/platillos')
    platillos.value = response.data
  } catch (e: any) {
    error.value = 'Error al cargar platillos'
  } finally {
    loading_platillos.value = false
  }
}

async function toggleDisponibilidad(platillo: any) {
  const nuevoEstado = platillo.estado === 'disponible' ? 'no_disponible' : 'disponible'
  const estadoOriginal = platillo.estado
  platillo.estado = nuevoEstado
  try {
    await api.patch(`/platillos/${platillo.id}/disponibilidad`, { estado: nuevoEstado })
  } catch (e: any) {
    platillo.estado = estadoOriginal
    error.value = e?.response?.data?.detail || 'Error al cambiar disponibilidad'
  }
}

const platillosPorCategoria = computed(() => {
  const filtrados = platillos.value.filter(p => 
    p.nombre.toLowerCase().includes(searchPlatillo.value.toLowerCase())
  )
  const categorias: Record<string, any[]> = {}
  filtrados.forEach(platillo => {
    if (!categorias[platillo.categoria]) {
      categorias[platillo.categoria] = []
    }
    categorias[platillo.categoria].push(platillo)
  })
  return categorias
})

function getDisponiblesPorCategoria(categoria: string) {
  const platillosCategoria = platillosPorCategoria.value[categoria] || []
  const disponibles = platillosCategoria.filter(p => p.estado === 'disponible').length
  return { disponibles, total: platillosCategoria.length }
}

function getEstadoStyles(estado: string): string {
  const styles: Record<string, string> = {
    [EstadoPedido.PENDIENTE]: 'bg-[#00126D]/40 border-rose-500/60',
    [EstadoPedido.PREPARANDO]: 'bg-[#00126D]/50 border-amber-400/80 shadow-[0_0_24px_rgba(245,158,11,0.25)]',
    [EstadoPedido.LISTO]: 'bg-[#00126D]/70 border-emerald-400/70',
    [EstadoPedido.ENTREGADO]: 'bg-[#00126D]/20 border-blue-400/50'
  }
  return styles[estado] || 'bg-slate-800'
}

const timerTick = ref(0)
let timerInterval: number | undefined

function calcularTiempoTranscurrido(fechaCreacion: string) {
  timerTick.value
  return formatElapsed(fechaCreacion)
}

function getTiempoColor(fechaCreacion: string) {
  const ahora = new Date()
  const fechaPedido = new Date(fechaCreacion)
  const diferenciaMs = ahora.getTime() - fechaPedido.getTime()
  const minutos = Math.floor(diferenciaMs / (1000 * 60))
  if (minutos < 5) return 'text-emerald-400'
  if (minutos < 10) return 'text-amber-400'
  if (minutos < 15) return 'text-orange-400'
  return 'text-rose-400 animate-pulse'
}

function getTipoOrdenIcon(tipo: string) {
  const icons: Record<string, any> = {
    'aqui': Utensils,
    'llevar': Package,
    'uber_eats': Car
  }
  return icons[tipo] || Utensils
}

function getArticuloStyles(estado: string) {
  switch (estado) {
    case EstadoArticuloPedido.PENDIENTE: return 'bg-white/8 text-white'
    case EstadoArticuloPedido.PREPARANDO: return 'bg-amber-500/20 text-amber-50 border-amber-400/70'
    case EstadoArticuloPedido.LISTO: return 'bg-emerald-500/20 text-emerald-100 border-emerald-400/70'
    default: return 'bg-white/5'
  }
}

function articulosPorPreparar(pedido: Pedido): number {
  return (pedido.articulos_pedido || []).filter(a =>
    a.estado_item === EstadoArticuloPedido.PENDIENTE || a.estado_item === EstadoArticuloPedido.PREPARANDO
  ).length
}

function getArticuloIcon(estado: string) {
  switch (estado) {
    case EstadoArticuloPedido.PENDIENTE: return Circle
    case EstadoArticuloPedido.PREPARANDO: return Flame
    case EstadoArticuloPedido.LISTO: return CheckCircle
    default: return Circle
  }
}

async function updateEstadoPedidoOptimistic(pedido: any, nuevoEstado: string) {
  try {
    const success = await pedidosStore.updatePedidoEstado(pedido.id, nuevoEstado)
    if (!success) error.value = pedidosStore.error || 'Error actualizando pedido'
  } catch (e: any) {
    error.value = 'Error actualizando pedido'
  }
}

async function toggleArticuloEstadoOptimistic(articulo: any) {
  let nuevoEstado: string
  switch (articulo.estado_item) {
    case EstadoArticuloPedido.PENDIENTE: nuevoEstado = EstadoArticuloPedido.PREPARANDO; break
    case EstadoArticuloPedido.PREPARANDO: nuevoEstado = EstadoArticuloPedido.LISTO; break
    case EstadoArticuloPedido.LISTO: nuevoEstado = EstadoArticuloPedido.PREPARANDO; break
    default: nuevoEstado = EstadoArticuloPedido.PREPARANDO
  }
  try {
    const success = await pedidosStore.updateArticuloEstado(articulo.id, nuevoEstado)
    if (!success) error.value = pedidosStore.error || 'Error actualizando artículo'
  } catch (e: any) {
    error.value = 'Error actualizando artículo'
  }
}

onMounted(async () => {
  // Rol base o acceso adicional habilitado (VAL-289)
  if (!auth.isAuthenticated || !auth.tieneAcceso('cocina')) {
    router.replace({ name: 'login' })
    return
  }
  try {
    await pedidosStore.loadInitialData(true, 'kds')
    await cargarPlatillos()
    await pedidosStore.initWebSocket('kds')
    
    // Polling de respaldo permanente: si el WS está caído refresca cada 5s;
    // si está vivo, red de seguridad solo cuando no ha llegado tráfico en 45s
    timer = window.setInterval(() => {
      const staleMs = Date.now() - (pedidosStore.lastUpdate?.getTime() ?? 0)
      if (!pedidosStore.wsConnected || staleMs > 45_000) {
        pedidosStore.refreshPedidos()
      }
    }, 5000)

    timerInterval = window.setInterval(() => timerTick.value++, 1000)
  } catch (error) {
    console.error('❌ KDS Manager error:', error)
  }
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
  if (timerInterval) clearInterval(timerInterval)
  pedidosStore.disconnectWebSocket()
})
</script>

<template>
  <div class="min-h-screen bg-[#000a20] text-white overflow-x-hidden font-sans pb-10">
    <!-- Background Accents -->
    <div class="fixed inset-0 pointer-events-none opacity-20 z-0">
      <div class="absolute top-0 right-0 w-[600px] h-[600px] bg-[#00126D] blur-[150px] rounded-full"></div>
      <div class="absolute bottom-0 left-0 w-[500px] h-[500px] bg-[#FDB700] blur-[200px] rounded-full opacity-5"></div>
    </div>

    <!-- Header Premium -->
    <div class="z-20 bg-[#00126D]/30 backdrop-blur-xl border-b border-white/5 sticky top-0 shadow-2xl">
      <div class="max-w-7xl mx-auto px-4 sm:px-6 py-3 md:py-4">
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-3 md:gap-6">
          <div class="flex items-center gap-4">
            <div class="p-3 md:p-4 bg-gradient-to-br from-[#FDB700] to-[#FFD700] rounded-xl md:rounded-2xl shadow-lg">
              <LayoutDashboard class="w-7 h-7 text-[#00126D]" />
            </div>
            <div>
              <h1 class="text-2xl font-black tracking-tighter uppercase leading-none">Control de Cocina</h1>
              <div class="flex items-center gap-2 mt-1">
                <div :class="pedidosStore.wsConnected ? 'bg-emerald-500' : 'bg-amber-500'" class="w-1.5 h-1.5 rounded-full"></div>
                <p class="text-slate-400 text-[9px] font-black tracking-[0.2em] uppercase opacity-70">
                  {{ pedidosStore.wsConnected ? 'En línea' : 'Reconectando...' }}
                </p>
              </div>
            </div>
          </div>

          <button
            type="button"
            class="rounded-xl border border-white/20 px-4 py-3 text-xs font-black uppercase tracking-wider text-white hover:bg-white/10"
            @click="router.push({ name: auth.role === 'administrador' ? 'admin-hub' : 'personal-hub' })"
          >
            Áreas
          </button>

          <!-- Navigation Tabs -->
          <div class="flex w-full md:w-auto bg-black/40 p-1 rounded-2xl border border-white/10 shadow-inner">
            <button
              @click="vistaActual = 'activos'"
              class="flex-1 md:flex-auto flex items-center justify-center gap-2 px-3 md:px-6 py-3 rounded-xl text-xs font-black transition-all duration-300 tracking-wider"
              :class="vistaActual === 'activos' ? 'bg-[#FDB700] text-[#00126D] shadow-lg' : 'text-slate-400 hover:text-white'"
            >
              <Flame class="w-4 h-4" />
              <span>ACTIVOS ({{ pedidosActivos.length }})</span>
            </button>
            <button
              @click="vistaActual = 'completados'"
              class="flex-1 md:flex-auto flex items-center justify-center gap-2 px-3 md:px-6 py-3 rounded-xl text-xs font-black transition-all duration-300 tracking-wider"
              :class="vistaActual === 'completados' ? 'bg-emerald-500 text-white shadow-lg' : 'text-slate-400 hover:text-white'"
            >
              <PackageCheck class="w-4 h-4" />
              <span>TERMINADOS</span>
            </button>
            <button
              @click="vistaActual = 'disponibilidad'"
              class="flex-1 md:flex-auto flex items-center justify-center gap-2 px-3 md:px-6 py-3 rounded-xl text-xs font-black transition-all duration-300 tracking-wider"
              :class="vistaActual === 'disponibilidad' ? 'bg-violet-600 text-white shadow-lg' : 'text-slate-400 hover:text-white'"
            >
              <Search class="w-4 h-4" />
              <span>INVENTARIO</span>
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Main Content Area -->
    <div class="relative z-10 max-w-7xl mx-auto p-4 sm:p-6 lg:p-8">
      <!-- Alerta: pedidos sin acuse >60s. La conexión WS puede seguir "viva"
           (sigue respondiendo pings) mientras pierde eventos silenciosamente;
           esta señal viene del server, no de un timeout local. -->
      <div v-if="pedidosStore.pedidosSinAcuse.length > 0"
           class="mb-4 bg-rose-600/90 border border-rose-400 rounded-2xl px-5 py-4 flex items-center gap-4 shadow-2xl animate-pulse">
        <AlertCircle class="w-6 h-6 flex-shrink-0" />
        <p class="text-sm font-bold uppercase tracking-wide">
          Posible pérdida de conexión: {{ pedidosStore.pedidosSinAcuse.length }}
          pedido(s) sin confirmar hace más de 60s (#{{ pedidosStore.pedidosSinAcuse.join(', #') }}).
          Verifica la conexión o refresca.
        </p>
      </div>

      <!-- Error Toasts -->
      <transition enter-active-class="transform transition ease-out duration-300 translate-y-2 opacity-0" 
                  enter-to-class="translate-y-0 opacity-100" 
                  leave-active-class="transition ease-in duration-100 opacity-0">
        <div v-if="error" class="fixed bottom-10 right-10 z-50 bg-rose-600 text-white px-6 py-4 rounded-2xl shadow-2xl flex items-center gap-4 border border-rose-400">
          <AlertCircle class="w-6 h-6" />
          <span class="font-black tracking-tight">{{ error }}</span>
          <button @click="error = null" class="ml-4 opacity-50 hover:opacity-100">✕</button>
        </div>
      </transition>

      <!-- Vista de Disponibilidad -->
      <div v-if="vistaActual === 'disponibilidad'" class="space-y-8 animate-in active">
        <div class="bg-[#00126D]/10 backdrop-blur-xl rounded-2xl md:rounded-[2rem] p-4 md:p-8 border border-white/5 shadow-2xl">
          <div class="flex flex-col sm:flex-row items-center gap-4 md:gap-8">
            <div class="p-5 bg-violet-600/10 rounded-2xl border border-violet-500/20 shadow-inner">
              <Search class="w-10 h-10 text-violet-400" />
            </div>
            <div class="flex-1 w-full">
              <h2 class="text-xl md:text-3xl font-black tracking-tight mb-3 uppercase">Gestión de Stock Activo</h2>
              <div class="relative">
                <Search class="absolute left-5 top-1/2 -translate-y-1/2 w-6 h-6 text-slate-500" />
                <input
                  v-model="searchPlatillo"
                  type="text"
                  placeholder="NOMBRE O CATEGORÍA..."
                  class="w-full pl-14 pr-8 py-3 md:py-5 bg-black/40 border border-white/10 rounded-2xl md:rounded-3xl focus:ring-4 focus:ring-violet-500/20 focus:border-violet-500 outline-none transition-all font-black tracking-wide text-base md:text-xl"
                />
              </div>
            </div>
          </div>
        </div>

        <div v-if="loading_platillos" class="flex flex-col items-center py-24">
          <div class="w-20 h-20 border-4 border-violet-500/20 border-t-violet-500 rounded-full animate-spin"></div>
        </div>

        <div v-else class="space-y-8">
          <div v-for="(platillosCategoria, categoria) in platillosPorCategoria" :key="categoria" 
               class="bg-white/5 backdrop-blur-md rounded-2xl md:rounded-[2rem] p-4 md:p-8 border border-white/5 shadow-xl">
            <div class="flex items-center justify-between mb-6 md:mb-10 border-b border-white/10 pb-4 md:pb-6">
              <h3 class="text-xl md:text-3xl font-black text-white uppercase tracking-tighter">{{ categoria }}</h3>
              <span class="px-6 py-2 bg-black/30 rounded-full text-xs font-black text-[#FDB700] tracking-[0.2em] border border-white/5">
                {{ getDisponiblesPorCategoria(categoria).disponibles }} / {{ getDisponiblesPorCategoria(categoria).total }} DISPONIBLES
              </span>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              <div v-for="platillo in platillosCategoria" :key="platillo.id"
                   class="group/item p-4 md:p-6 rounded-2xl md:rounded-[1.5rem] border-2 transition-all duration-300 flex flex-col justify-between min-h-[140px] md:min-h-[160px]"
                   :class="platillo.estado === 'disponible' ? 'bg-[#00126D]/20 border-emerald-500/40' : 'bg-rose-900/20 border-rose-500/60'">
                
                <div class="flex justify-between items-start mb-4">
                  <div class="flex-1 pr-6">
                    <h4 class="font-black text-lg md:text-2xl uppercase tracking-tighter leading-[1.1] mb-2 group-hover/item:text-[#FDB700] transition-colors">
                      {{ platillo.nombre }}
                    </h4>
                    <p class="text-slate-500 font-bold text-xs tracking-widest">PRECIO U.: ${{ Number(platillo.precio).toFixed(2) }}</p>
                  </div>
                  
                  <button @click="toggleDisponibilidad(platillo)" 
                          class="relative w-20 h-12 md:h-10 rounded-full transition-all flex-shrink-0 border-2"
                          :class="platillo.estado === 'disponible' ? 'bg-emerald-500/20 border-emerald-500 shadow-[0_0_20px_rgba(16,185,129,0.2)]' : 'bg-rose-600/20 border-rose-600'">
                    <div class="absolute top-1 w-6 h-6 rounded-full shadow-2xl transition-all duration-400"
                         :class="[platillo.estado === 'disponible' ? 'left-11 bg-emerald-400 shadow-emerald-500/50' : 'left-1.5 bg-rose-400 shadow-rose-500/50']"></div>
                  </button>
                </div>

                <div class="flex items-center gap-3 bg-black/20 p-3 rounded-2xl border border-white/5">
                  <div class="w-3 h-3 rounded-full animate-pulse" :class="platillo.estado === 'disponible' ? 'bg-emerald-400' : 'bg-rose-400'"></div>
                  <span class="text-xs font-black uppercase tracking-[0.2em]" :class="platillo.estado === 'disponible' ? 'text-emerald-400' : 'text-rose-400'">
                    {{ platillo.estado === 'disponible' ? 'En Stock' : 'Agotado' }}
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Pedidos View -->
      <div v-else class="animate-in active">
        <div v-if="pedidosMostrados.length === 0" class="flex flex-col items-center justify-center py-20 md:py-40 opacity-40">
          <div class="p-8 md:p-12 bg-white/5 rounded-full mb-6 md:mb-8 border border-white/10 shadow-2xl">
            <ShieldCheck class="w-16 h-16 md:w-24 md:h-24 text-slate-600" />
          </div>
          <h2 class="text-3xl md:text-5xl font-black uppercase tracking-tighter text-white">Cocina Limpia</h2>
          <p class="text-[#FDB700] mt-3 font-bold tracking-[0.4em] text-sm uppercase">Sin pedidos activos</p>
        </div>

        <div v-else class="space-y-6">
          <div v-for="p in pedidosMostrados" :key="p.id"
               class="relative group rounded-2xl md:rounded-[2rem] border-2 p-4 md:p-6 lg:p-8 transition-all duration-500"
               :class="[getEstadoStyles(p.estado)]">
            
            <div class="flex flex-col lg:flex-row lg:items-center gap-3 md:gap-4 lg:gap-10">
              <!-- Ticket Meta -->
              <div class="flex items-center gap-4 w-full lg:w-auto lg:min-w-[260px]">
                <div class="p-3 md:p-5 bg-black/30 rounded-2xl md:rounded-3xl border border-white/10 shadow-inner">
                  <component :is="getTipoOrdenIcon(p.tipo_orden)" class="w-8 h-8 md:w-10 md:h-10 text-white" />
                </div>
                <div>
                  <span class="text-[11px] font-black text-[#FDB700] uppercase tracking-[0.3em] mb-1 block">TICKET #{{ p.numero_display }}</span>
                  <p class="text-2xl md:text-4xl font-black leading-none uppercase tracking-tighter text-white">
                    {{ p.mesa ? 'Mesa ' + p.mesa : (p.nombre_cliente || 'Para Llevar') }}
                  </p>
                </div>
              </div>

              <!-- Status Flag & Time -->
              <div class="flex items-center gap-6 flex-1">
                <div class="px-6 py-4 bg-black/50 rounded-2xl border border-white/10 flex items-center gap-4 shadow-xl">
                  <Clock class="w-6 h-6 text-[#FDB700] opacity-80" />
                  <span class="text-2xl font-black tabular-nums tracking-tighter" :class="[getTiempoColor(p.fecha_creacion)]">
                    {{ calcularTiempoTranscurrido(p.fecha_creacion) }}
                  </span>
                </div>
                <!-- Indicador de acción (solo si preparando) -->
                <div v-if="etapaCocina(p.estado, p.articulos_pedido || []) === EstadoPedido.PREPARANDO" class="flex gap-2">
                  <div v-for="i in 3" :key="i" class="w-2.5 h-2.5 rounded-full bg-amber-500 animate-pulse" :style="`animation-delay: ${i * 0.3}s`"></div>
                </div>
              </div>

              <!-- Main Actions -->
              <div class="flex flex-col sm:flex-row gap-3 md:gap-4 w-full lg:w-auto">
                <template v-if="vistaActual === 'completados'">
                  <button @click="recuperarPedido(p)"
                          class="flex items-center justify-center gap-3 bg-rose-600 hover:bg-rose-500 text-white font-black px-6 py-4 md:px-10 md:py-5 rounded-2xl md:rounded-[2rem] transition-all shadow-2xl active:scale-95 group/btn border border-rose-400/50 w-full lg:w-auto">
                    <RotateCcw class="w-6 h-6 md:w-7 md:h-7 group-hover/btn:rotate-180 transition-transform duration-500" />
                    <span class="text-sm md:text-lg uppercase tracking-widest font-black">Reactivar</span>
                  </button>
                </template>
                <template v-else>
                  <button v-if="etapaCocina(p.estado, p.articulos_pedido || []) === EstadoPedido.PENDIENTE" @click="updateEstadoPedidoOptimistic(p, EstadoPedido.PREPARANDO)"
                          class="flex items-center justify-center gap-3 bg-amber-500 hover:bg-amber-400 text-[#00126D] font-black px-6 py-4 md:px-10 md:py-5 rounded-2xl md:rounded-[2rem] transition-all shadow-2xl active:scale-95 border border-amber-300 w-full lg:w-auto">
                    <Flame class="w-6 h-6 md:w-8 md:h-8" />
                    <span class="text-base md:text-xl uppercase tracking-widest font-black">¡Cocinar!</span>
                  </button>
                  <button v-else-if="etapaCocina(p.estado, p.articulos_pedido || []) === EstadoPedido.PREPARANDO" @click="updateEstadoPedidoOptimistic(p, EstadoPedido.LISTO)"
                          class="flex items-center justify-center gap-3 bg-emerald-500 hover:bg-emerald-400 text-white font-black px-6 py-4 md:px-10 md:py-5 rounded-2xl md:rounded-[2rem] transition-all shadow-2xl active:scale-95 border border-emerald-400 w-full lg:w-auto">
                    <CheckCircle class="w-6 h-6 md:w-8 md:h-8" />
                    <span class="text-base md:text-xl uppercase tracking-widest font-black">¡Listo!</span>
                  </button>
                  <button v-else-if="etapaCocina(p.estado, p.articulos_pedido || []) === EstadoPedido.LISTO" @click="updateEstadoPedidoOptimistic(p, EstadoPedido.ENTREGADO)"
                          class="flex items-center justify-center gap-3 bg-blue-600 hover:bg-blue-500 text-white font-black px-6 py-4 md:px-10 md:py-5 rounded-2xl md:rounded-[2rem] transition-all shadow-2xl active:scale-95 border border-blue-400 w-full lg:w-auto">
                    <PackageCheck class="w-6 h-6 md:w-8 md:h-8" />
                    <span class="text-base md:text-xl uppercase tracking-widest font-black">Entregar</span>
                  </button>
                  <div v-else class="flex items-center gap-3 px-6 py-4 md:px-10 md:py-5 bg-black/40 rounded-2xl md:rounded-[2rem] border border-white/10 opacity-70 w-full lg:w-auto">
                    <ShieldCheck class="w-6 h-6 md:w-8 md:h-8 text-white opacity-40" />
                    <span class="text-white font-black uppercase tracking-widest text-base md:text-lg opacity-40">Archivado</span>
                  </div>
                </template>
              </div>
            </div>

            <!-- Items Detailed (Tactile Grid) -->
            <transition enter-active-class="animate-in active" leave-active-class="opacity-0 duration-200">
              <div v-if="etapaCocina(p.estado, p.articulos_pedido || []) === EstadoPedido.PREPARANDO" class="mt-6 md:mt-10 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 md:gap-6 border-t-2 border-white/5 pt-6 md:pt-10">
                <div v-for="item in (p.articulos_pedido || [])" :key="item.id"
                     @click="toggleArticuloEstadoOptimistic(item)"
                     class="group/item p-4 md:p-6 rounded-2xl md:rounded-[2rem] border-2 transition-all duration-300 cursor-pointer flex items-center justify-between"
                     :class="[getArticuloStyles(item.estado_item)]">
                  <div class="flex-1 pr-6">
                    <div class="flex items-center gap-4 mb-2">
                      <div class="w-10 h-10 md:w-12 md:h-12 bg-[#FDB700]/10 rounded-2xl flex items-center justify-center border border-[#FDB700]/30 shadow-inner">
                        <span class="text-2xl md:text-3xl font-black text-[#FDB700]">{{ item.cantidad }}</span>
                      </div>
                      <p class="text-base md:text-xl font-black leading-tight uppercase truncate text-white">{{ item.platillo?.kds_name || item.platillo?.nombre }}</p>
                    </div>
                    <p v-if="item.modificaciones" class="text-sm font-bold text-[#FDB700] mt-3 bg-black/40 px-4 py-2 rounded-xl border border-[#FDB700]/20 leading-snug uppercase tracking-wide">
                      {{ item.modificaciones }}
                    </p>
                  </div>
                  <div class="flex-shrink-0 group-active/item:scale-90 transition-transform">
                    <component :is="getArticuloIcon(item.estado_item)"
                               class="w-10 h-10 md:w-12 md:h-12 transition-all duration-500" 
                               :class="item.estado_item === EstadoArticuloPedido.LISTO ? 'text-emerald-400 drop-shadow-[0_0_15px_rgba(52,211,153,0.3)]' : 'text-slate-400 opacity-60'" />
                  </div>
                </div>
              </div>
              <div v-else class="mt-4 md:mt-8 flex items-center gap-4">
                <div class="flex -space-x-4">
                   <div v-for="i in Math.min(p.articulos_pedido?.length || 0, 5)" :key="i" class="w-8 h-8 md:w-10 md:h-10 rounded-full border-2 border-[#00126D] bg-white/5 overflow-hidden flex items-center justify-center">
                     <Utensils class="w-3 h-3 md:w-4 md:h-4 text-white opacity-30" />
                   </div>
                </div>
                <span class="text-sm md:text-base font-black uppercase tracking-[0.3em] text-white/70">{{ articulosPorPreparar(p) }} artículos por preparar</span>
              </div>
            </transition>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.animate-in {
  opacity: 0;
  transform: translateY(20px);
}
.animate-in.active {
  opacity: 1;
  transform: translateY(0);
  transition: all 0.6s cubic-bezier(0.16, 1, 0.3, 1);
}

@keyframes slide-up {
  from { opacity: 0; transform: translateY(20px); }
  to { opacity: 1; transform: translateY(0); }
}

::-webkit-scrollbar {
  width: 10px;
}
::-webkit-scrollbar-track {
  background: rgba(0, 0, 0, 0.2);
  border-radius: 20px;
}
::-webkit-scrollbar-thumb {
  background: rgba(253,183,0,0.25);
  border-radius: 20px;
  border: 3px solid transparent;
  background-clip: padding-box;
}
::-webkit-scrollbar-thumb:hover {
  background: rgba(253,183,0,0.4);
}

.group {
  transition: all 0.5s cubic-bezier(0.16, 1, 0.3, 1);
}
.group:hover {
  background-color: rgba(0, 18, 109, 0.25);
  border-color: rgba(253, 183, 0, 0.15);
}
</style>
