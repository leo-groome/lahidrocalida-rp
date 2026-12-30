import { ref } from 'vue'
import { api } from '../api/client'
import { useAdminPin } from './useAdminPin'

/**
 * Acceso temporal protegido por PIN de administrador (endpoint
 * /auth/analytics-access), distinto de useAdminPin: ese autoriza EJECUTAR
 * una acción puntual; este autoriza VER datos sensibles durante una ventana
 * de tiempo (token de 10 min, revocable). Úsalo en cualquier vista que
 * necesite el mismo gate que ya protege /propinas/reparto, /turnos/{id}/resumen/detallado, etc.
 */
export function useAnalyticsAccess(titulo: string, mensaje?: string) {
  const pin = useAdminPin(titulo, mensaje)
  const unlocked = ref(false)
  const token = ref<string | null>(null)
  let expiryTimer: number | undefined

  const headers = () => ({ 'X-Analytics-Token': token.value ?? '' })

  function lock(onLocked?: () => void) {
    const t = token.value
    if (expiryTimer) window.clearTimeout(expiryTimer)
    expiryTimer = undefined
    unlocked.value = false
    token.value = null
    onLocked?.()
    if (t) {
      void api.delete('/auth/analytics-access', { headers: { 'X-Analytics-Token': t } }).catch(() => {})
    }
  }

  async function unlock(onUnlocked?: () => Promise<void> | void, onLocked?: () => void) {
    try {
      const response = await pin.requestPinVerificado((p) => api.post('/auth/analytics-access', { pin: p }))
      token.value = response.data.token
      unlocked.value = true
      expiryTimer = window.setTimeout(() => lock(onLocked), response.data.expires_in * 1000)
      await onUnlocked?.()
    } catch {
      // Modal cancelado: se queda bloqueado, el usuario puede reintentar.
    }
  }

  return { pin, unlocked, token, headers, unlock, lock }
}
