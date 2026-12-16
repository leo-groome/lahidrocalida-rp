/** Ejecuta el acceso y devuelve un mensaje si no se pudo abrir el portal. */
export async function iniciarSesionPersonal(
  login: () => Promise<void>,
  navegar: () => Promise<unknown>,
  errorCredenciales: () => string | null,
): Promise<string | null> {
  try {
    await login()
    const fallo = await navegar()
    return fallo ? 'No se pudieron verificar tus permisos. Revisa la conexión e intenta de nuevo.' : null
  } catch {
    return errorCredenciales() || 'NIP incorrecto'
  }
}
