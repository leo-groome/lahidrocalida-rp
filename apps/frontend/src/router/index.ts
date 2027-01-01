import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import type { Modulo } from '../utils/permisos'

const Login = () => import('../views/Login.vue')
const AdminLogin = () => import('../views/AdminLogin.vue')
const AdminHub = () => import('../views/AdminHub.vue')
const PersonalHub = () => import('../views/PersonalHub.vue')
const ClockInView = () => import('../views/ClockInView.vue')
const MeseroView = () => import('../views/MeseroView.vue')
const CajaView = () => import('../views/CajaView.vue')
const KDSView = () => import('../views/KDSView.vue')
const KDSManager = () => import('../views/KDSManager.vue')
const AdminView = () => import('../views/AdminView.vue')
const InventarioView = () => import('../views/InventarioView.vue')
const ListaCompraView = () => import('../views/ListaCompraView.vue')
const ComprasView = () => import('../views/ComprasView.vue')
const RegistroRapidoView = () => import('../views/RegistroRapidoView.vue')

// Destino tras login / tras acceso denegado, por rol. 'personal-hub' para
// quien cubre módulos de staff (VAL-289): landing con solo lo habilitado,
// no un atajo fijo que podría ya no estar autorizado si se revocó.
const porRol: Record<string, string> = {
  cajero: 'personal-hub', mesero: 'personal-hub', cocina: 'personal-hub',
  compras: 'personal-hub', administrador: 'admin-hub',
}

const routes: RouteRecordRaw[] = [
  {
    // start_url del PWA: sesión activa → vista de su rol; si no, login.
    path: '/',
    name: 'inicio',
    component: Login,
    beforeEnter: () => {
      const auth = useAuthStore()
      const name = auth.isAuthenticated && auth.role ? porRol[auth.role] : undefined
      return { name: name ?? 'login' }
    },
  },
  { path: '/login', name: 'login', component: Login, meta: { public: true } },
  { path: '/personal', name: 'personal-hub', component: PersonalHub, meta: { requiresAuth: true, roles: ['mesero', 'cajero', 'cocina', 'compras'] } },
  { path: '/mesero', name: 'mesero', component: MeseroView, meta: { requiresAuth: true, modulo: 'mesero' } },
  { path: '/caja', name: 'caja', component: CajaView, meta: { requiresAuth: true, modulo: 'caja' } },
  { path: '/kds-view', name: 'kds-view', component: KDSView, meta: { public: true } },
  { path: '/kds-manager', name: 'kds-manager', component: KDSManager, meta: { requiresAuth: true, modulo: 'cocina' } },
  { path: '/admin-hub', name: 'admin-hub', component: AdminHub, meta: { requiresAuth: true, roles: ['administrador'] } },
  { path: '/admin', name: 'admin', component: AdminView, meta: { requiresAuth: true, roles: ['administrador'] } },
  { path: '/inventario', name: 'inventario', component: InventarioView, meta: { requiresAuth: true, modulo: 'inventario' } },
  { path: '/inventario/compras', name: 'inventario-compras', component: ListaCompraView, meta: { requiresAuth: true, modulo: 'lista_compras' } },
  { path: '/compras', name: 'compras', component: ComprasView, meta: { requiresAuth: true, modulo: 'compras' } },
  { path: '/rapido', name: 'registro-rapido', component: RegistroRapidoView, meta: { requiresAuth: true, modulo: 'compras', roles: ['cajero'] } },
  { path: '/kds', name: 'kds', component: KDSView, meta: { public: true } },
  { path: '/admin-login', name: 'admin-login', component: AdminLogin, meta: { public: true } },
  { path: '/checkin', name: 'checkin', component: ClockInView, meta: { public: true } },
]

export const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  // Consultar los permisos actuales también en sesiones ya iniciadas.
  if (auth.token && !to.meta.public) {
    await auth.fetchMe()
  }
  if (to.meta.public) return true
  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  // Sin permisos verificados no se habilita una ruta privada durante un fallo
  // de red; la sesión se conserva para reintentar al recuperar la conexión.
  if (to.meta.requiresAuth && !auth.user) return false

  // Algunas rutas (p. ej. /rapido) las usa tanto quien tiene el módulo
  // activado como un rol fijo (cajero); basta con pasar cualquiera de los dos.
  const pasaModulo = to.meta.modulo ? auth.tieneAcceso(to.meta.modulo as Modulo) : false
  const pasaRoles = Boolean(
    to.meta.roles && auth.role && Array.isArray(to.meta.roles) && (to.meta.roles as string[]).includes(auth.role),
  )
  const denegado = (to.meta.modulo || to.meta.roles) && !pasaModulo && !pasaRoles

  if (denegado) {
    // fallback por rol — 'personal-hub' para staff: un módulo revocado no
    // debe mandar de vuelta a sí mismo (ya no autorizado), ni a otro módulo
    // al azar.
    const destino = auth.role ? porRol[auth.role] : undefined
    return { name: destino ?? 'login' }
  }

  return true
})
