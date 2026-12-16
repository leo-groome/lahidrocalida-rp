import { describe, expect, it, vi } from 'vitest'
import { iniciarSesionPersonal } from './login-flow'

describe('inicio de sesión del personal', () => {
  it('permite reintentar si la navegación se cancela al fallar la verificación', async () => {
    const login = vi.fn().mockResolvedValue(undefined)
    const navegar = vi.fn().mockResolvedValueOnce({ type: 'aborted' }).mockResolvedValueOnce(undefined)
    expect(await iniciarSesionPersonal(login, navegar, () => null)).toContain('verificar tus permisos')
    expect(await iniciarSesionPersonal(login, navegar, () => null)).toBeNull()
    expect(login).toHaveBeenCalledTimes(2)
  })

  it('muestra el error de credenciales si el PIN falla', async () => {
    const navegar = vi.fn()
    expect(await iniciarSesionPersonal(() => Promise.reject(new Error()), navegar, () => 'NIP incorrecto')).toBe('NIP incorrecto')
    expect(navegar).not.toHaveBeenCalled()
  })
})
