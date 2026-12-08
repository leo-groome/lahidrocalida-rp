// Token de dispositivo KDS: credencial de larga duración para la pantalla de
// cocina, separada de la sesión de usuario (JWT de 24h). Se captura una sola
// vez desde la URL (#device=<token>, generada en /admin → Ajustes → KDS) y
// vive en localStorage indefinidamente, hasta que se revoque desde admin.
//
// Va en el fragment (#), no en el query string (?): el fragment nunca se
// manda al servidor en la request HTTP, así que no queda en access logs de
// nginx/proxy ni se reenvía en el header Referer — el query string sí.
const STORAGE_KEY = 'kds_device_token'

export function getKdsDeviceToken(): string | null {
  return localStorage.getItem(STORAGE_KEY)
}

export function setKdsDeviceToken(token: string): void {
  localStorage.setItem(STORAGE_KEY, token)
}

export function clearKdsDeviceToken(): void {
  localStorage.removeItem(STORAGE_KEY)
}

/**
 * Si la URL actual trae `#device=<token>`, lo guarda y limpia el fragment
 * (para que no quede en el historial ni se reenvíe en un bookmark). Llamar
 * una vez al montar KDSView.
 */
export function captureKdsDeviceTokenFromUrl(): void {
  const hash = window.location.hash.replace(/^#/, '')
  const params = new URLSearchParams(hash)
  const token = params.get('device')
  if (!token) return

  setKdsDeviceToken(token)
  const url = new URL(window.location.href)
  url.hash = ''
  window.history.replaceState({}, '', url.toString())
}
