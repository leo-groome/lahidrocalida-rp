// Token de dispositivo KDS: credencial de larga duración para la pantalla de
// cocina, separada de la sesión de usuario (JWT de 24h). Se captura una sola
// vez en la pantalla de activación (generada en /admin → Ajustes → KDS) y
// vive en localStorage indefinidamente, hasta que se revoque desde admin.
//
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

