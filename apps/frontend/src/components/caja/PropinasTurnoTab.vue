<script setup lang="ts">
import { ref, watch } from 'vue'
import api from '@/api/client'
import NipKeypad from '@/components/NipKeypad.vue'
import { useAnalyticsAccess } from '@/composables/useAnalyticsAccess'
import { formatTime } from '@/utils/dateUtils'
import {
  HandCoins,
  Percent,
  Users,
  AlertCircle,
  Lock,
  CircleDollarSign,
  Medal
} from 'lucide-vue-next'

interface MesaSinPropina {
  pedido_id: number
  numero_display: string
  mesa: string | null
  metodo_pago: string | null
  fecha_pago: string | null
}

interface PersonaActiva {
  usuario_id: number
  nombre: string
}

interface PropinasTurnoBase {
  turno_id: number
  total_propinas: number
  eficiencia_pct: number | null
  personas_activas: PersonaActiva[]
  mesas_sin_propina: MesaSinPropina[]
}

interface RepartoPersona {
  usuario_id: number
  nombre: string
  total_asignado: number
  fecha_entrada: string | null
}

interface RankingIndividual {
  usuario_id: number
  nombre: string
  pct: number | null
}

interface PropinasRepartoDetalle {
  turno_id: number
  por_persona: RepartoPersona[]
  ranking_individual: RankingIndividual[]
  pendientes_revision: { pedido_id: number; numero_display: string; mesa: string | null; total_propina: number; motivo: string }[]
}

const props = defineProps<{ turnoId: number | null }>()
const emit = defineEmits<{ (e: 'refrescar'): void }>()

const base = ref<PropinasTurnoBase | null>(null)
const loadingBase = ref(false)

const detalle = ref<PropinasRepartoDetalle | null>(null)
const access = useAnalyticsAccess('Ver reparto', 'Ingresa el PIN de un administrador para ver el reparto detallado')

const mesaEnEdicion = ref<MesaSinPropina | null>(null)
const montoForm = ref('')
const tipoForm = ref<'efectivo' | 'tarjeta'>('efectivo')
const guardando = ref(false)

async function cargarBase() {
  if (!props.turnoId) {
    base.value = null
    return
  }
  loadingBase.value = true
  try {
    const { data } = await api.get<PropinasTurnoBase>('/propinas/turno', { params: { turno_id: props.turnoId } })
    base.value = data
  } finally {
    loadingBase.value = false
  }
}

async function cargarDetalle() {
  if (!props.turnoId) return
  await access.unlock(async () => {
    const { data } = await api.get<PropinasRepartoDetalle>('/propinas/reparto', {
      params: { turno_id: props.turnoId },
      headers: access.headers()
    })
    detalle.value = data
  }, () => {
    detalle.value = null
  })
}

watch(() => props.turnoId, cargarBase, { immediate: true })

function abrirRegistro(mesa: MesaSinPropina) {
  mesaEnEdicion.value = mesa
  tipoForm.value = mesa.metodo_pago === 'efectivo' ? 'tarjeta' : 'efectivo'
  montoForm.value = ''
}

function cerrarRegistro() {
  mesaEnEdicion.value = null
  montoForm.value = ''
  guardando.value = false
}

// Registrar una propina donde no había ninguna NO exige PIN de admin (VAL-303):
// el backend solo pide PIN si pedido.propina_registrada_en ya tenía valor.
async function guardarPropinaFaltante() {
  if (!mesaEnEdicion.value || guardando.value) return
  const monto = parseFloat(montoForm.value) || 0
  if (monto < 0) return
  guardando.value = true
  try {
    await api.put(`/pedidos/${mesaEnEdicion.value.pedido_id}`, {
      estado: 'pagado',
      propina_efectivo: tipoForm.value === 'efectivo' ? monto : 0,
      propina_tarjeta: tipoForm.value === 'tarjeta' ? monto : 0
    })
    cerrarRegistro()
    await cargarBase()
    emit('refrescar')
  } catch (e) {
    console.error('Error registrando propina faltante:', e)
  } finally {
    guardando.value = false
  }
}
</script>

<template>
  <div class="space-y-8 mt-6">
    <div v-if="!turnoId" class="py-16 text-center bg-white rounded-[2.5rem] border border-slate-100 shadow-sm">
      <p class="text-slate-400 font-bold">No hay un turno activo.</p>
    </div>

    <template v-else>
      <!-- Vista base: siempre visible, sin PIN -->
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div class="bg-amber-50 border border-amber-100 rounded-[2rem] p-6 flex flex-col justify-between group hover:bg-amber-100 transition-colors">
          <div class="flex items-center gap-2 text-amber-500 mb-2">
            <HandCoins class="w-4 h-4" />
            <span class="text-[10px] font-black uppercase tracking-widest">Total Propinas del Turno</span>
          </div>
          <!-- Mostrar monto y % juntos permite inferir la venta aproximada del
               turno (venta ≈ propinas × 100 / %). Decisión consciente VAL-303:
               Caja necesita ambos números para operar; se acepta esa fuga
               parcial solo aquí (no en /dia ni /reporte). -->
          <div class="text-3xl font-black text-amber-700 tracking-tighter">
            ${{ (base?.total_propinas ?? 0).toFixed(2) }}
          </div>
        </div>

        <div class="bg-blue-50 border border-blue-100 rounded-[2rem] p-6 flex flex-col justify-between group hover:bg-blue-100 transition-colors">
          <div class="flex items-center gap-2 text-blue-400 mb-2">
            <Percent class="w-4 h-4" />
            <span class="text-[10px] font-black uppercase tracking-widest">Eficiencia (Propina / Venta)</span>
          </div>
          <div class="text-3xl font-black text-blue-800 tracking-tighter">
            {{ base?.eficiencia_pct === null || base?.eficiencia_pct === undefined ? 'Sin ventas' : base.eficiencia_pct.toFixed(1) + '%' }}
          </div>
        </div>
      </div>

      <!-- Personas activas (solo nombres, sin horas ni montos) -->
      <div class="bg-white rounded-[2.5rem] border border-slate-100 shadow-sm p-6">
        <div class="flex items-center gap-2 text-slate-400 mb-4">
          <Users class="w-4 h-4" />
          <span class="text-[10px] font-black uppercase tracking-widest">Personas activas en el reparto</span>
        </div>
        <div v-if="loadingBase" class="text-slate-300 text-sm font-bold">Cargando...</div>
        <div v-else-if="!base?.personas_activas?.length" class="text-slate-300 text-sm font-bold">Nadie activo en este momento.</div>
        <div v-else class="flex flex-wrap gap-2">
          <span
            v-for="p in base.personas_activas"
            :key="p.usuario_id"
            class="px-4 py-2 rounded-xl bg-slate-50 border border-slate-100 text-sm font-bold text-slate-700"
          >
            {{ p.nombre }}
          </span>
        </div>
      </div>

      <!-- Mesas pagadas sin propina registrada -->
      <div class="bg-white rounded-[2.5rem] border border-slate-100 shadow-sm p-6">
        <div class="flex items-center gap-2 text-slate-400 mb-4">
          <AlertCircle class="w-4 h-4" />
          <span class="text-[10px] font-black uppercase tracking-widest">Mesas sin propina registrada</span>
        </div>
        <div v-if="!base?.mesas_sin_propina?.length" class="text-slate-300 text-sm font-bold">Todas las mesas pagadas tienen propina registrada.</div>
        <div v-else class="space-y-2">
          <div
            v-for="mesa in base.mesas_sin_propina"
            :key="mesa.pedido_id"
            class="flex items-center justify-between px-5 py-3 rounded-2xl bg-slate-50 border border-slate-100"
          >
            <div>
              <div class="font-bold text-slate-700">{{ mesa.mesa ? 'Mesa ' + mesa.mesa : mesa.numero_display }}</div>
              <div class="text-[10px] font-black text-slate-400 uppercase tracking-widest">
                {{ mesa.metodo_pago || '---' }} · {{ mesa.fecha_pago ? formatTime(mesa.fecha_pago) : '' }}
              </div>
            </div>
            <button
              @click="abrirRegistro(mesa)"
              class="flex items-center gap-2 px-4 py-2 rounded-xl bg-emerald-50 text-emerald-700 hover:bg-emerald-100 font-black text-[10px] uppercase tracking-widest transition-colors"
            >
              <CircleDollarSign class="w-3.5 h-3.5" />
              Añadir propina
            </button>
          </div>
        </div>
      </div>

      <!-- Reparto detallado: requiere PIN de admin -->
      <button
        v-if="!access.unlocked.value"
        @click="cargarDetalle"
        class="w-full flex items-center justify-center gap-3 py-4 rounded-2xl bg-[#00126D] text-white font-black text-xs uppercase tracking-widest shadow-lg shadow-blue-900/20"
      >
        <Lock class="w-4 h-4" />
        Ingresar PIN de administrador para ver el reparto detallado
      </button>

      <div v-else class="space-y-6 animate-in fade-in slide-in-from-bottom-4 duration-700">
        <div class="bg-white rounded-[2.5rem] border border-slate-100 shadow-sm p-6">
          <h3 class="text-sm font-black text-slate-800 uppercase tracking-widest mb-4">Reparto por persona activa</h3>
          <table class="w-full text-sm">
            <thead>
              <tr class="text-[10px] font-black text-slate-400 uppercase tracking-widest text-left">
                <th class="pb-2">Empleado</th>
                <th class="pb-2">Hora de entrada</th>
                <th class="pb-2 text-right">Total asignado</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="p in detalle?.por_persona ?? []" :key="p.usuario_id" class="border-t border-slate-50">
                <td class="py-2 font-bold text-slate-700">{{ p.nombre }}</td>
                <td class="py-2 text-slate-500">{{ p.fecha_entrada ? formatTime(p.fecha_entrada) : '---' }}</td>
                <td class="py-2 text-right font-black text-emerald-600">${{ p.total_asignado.toFixed(2) }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="bg-white rounded-[2.5rem] border border-slate-100 shadow-sm p-6">
          <div class="flex items-center gap-2 text-slate-400 mb-4">
            <Medal class="w-4 h-4" />
            <span class="text-[10px] font-black uppercase tracking-widest">% individual por mesero (propina / sus ventas)</span>
          </div>
          <div v-for="r in detalle?.ranking_individual ?? []" :key="r.usuario_id" class="flex items-center justify-between py-2 border-t border-slate-50 first:border-t-0">
            <span class="font-bold text-slate-700">{{ r.nombre }}</span>
            <span class="font-black" :class="r.pct !== null ? 'text-blue-700' : 'text-slate-300'">
              {{ r.pct !== null ? r.pct.toFixed(1) + '%' : 'Sin ventas' }}
            </span>
          </div>
        </div>

        <div v-if="detalle?.pendientes_revision?.length" class="bg-amber-50 rounded-[2.5rem] border border-amber-100 p-6">
          <h3 class="text-sm font-black text-amber-800 uppercase tracking-widest mb-4">Pendientes de revisión</h3>
          <div v-for="p in detalle.pendientes_revision" :key="p.pedido_id" class="text-sm text-amber-700 py-1">
            {{ p.mesa ? 'Mesa ' + p.mesa : p.numero_display }} — ${{ p.total_propina.toFixed(2) }} — {{ p.motivo }}
          </div>
        </div>
      </div>

      <!-- Registrar propina faltante: sin PIN -->
      <div v-if="mesaEnEdicion" class="fixed inset-0 z-[250] flex items-center justify-center bg-black/60 backdrop-blur-sm" @click.self="cerrarRegistro">
        <div class="bg-white rounded-2xl p-8 w-full max-w-sm mx-4 shadow-2xl">
          <h3 class="text-xl font-black text-[#00126D] mb-1">Añadir propina</h3>
          <p class="text-sm text-slate-500 font-semibold mb-6">
            {{ mesaEnEdicion.mesa ? 'Mesa ' + mesaEnEdicion.mesa : mesaEnEdicion.numero_display }}
          </p>

          <div class="flex p-1 bg-slate-100 rounded-2xl mb-4">
            <button
              @click="tipoForm = 'efectivo'"
              :class="['flex-1 py-2 rounded-xl font-black text-[10px] uppercase tracking-widest transition-all', tipoForm === 'efectivo' ? 'bg-white text-amber-700 shadow-sm' : 'text-slate-400']"
            >Efectivo</button>
            <button
              @click="tipoForm = 'tarjeta'"
              :class="['flex-1 py-2 rounded-xl font-black text-[10px] uppercase tracking-widest transition-all', tipoForm === 'tarjeta' ? 'bg-white text-blue-700 shadow-sm' : 'text-slate-400']"
            >Tarjeta</button>
          </div>

          <input
            v-model="montoForm"
            type="number"
            min="0"
            step="0.01"
            placeholder="0.00"
            class="w-full text-center text-3xl font-black text-slate-800 border-2 border-slate-100 rounded-2xl py-4 mb-6 focus:border-emerald-400 focus:outline-none"
          />

          <div class="flex gap-3">
            <button @click="cerrarRegistro" class="flex-1 py-3 rounded-xl font-black text-xs uppercase tracking-widest text-slate-500 bg-slate-100">Cancelar</button>
            <button
              @click="guardarPropinaFaltante"
              :disabled="guardando"
              class="flex-1 py-3 rounded-xl font-black text-xs uppercase tracking-widest text-white bg-emerald-600 disabled:opacity-50"
            >
              {{ guardando ? 'Guardando...' : 'Guardar' }}
            </button>
          </div>
        </div>
      </div>

      <NipKeypad
        v-if="access.pin.isOpen.value"
        :titulo="access.pin.titulo"
        :mensaje="access.pin.mensaje"
        :error="access.pin.error.value"
        :cooldown-seconds="access.pin.cooldownSeconds.value"
        @confirm="access.pin.onConfirm"
        @cancel="access.pin.onCancel"
      />
    </template>
  </div>
</template>
