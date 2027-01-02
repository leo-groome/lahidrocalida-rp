# Reglas de negocio — POS

Factory de referencia citada desde `apps/backend/CONTEXT.md` y `apps/frontend/CONTEXT.md`. No es un changelog: describe comportamiento vigente, no una lista de cambios por PR.

## Reglas por flujo

1. **Flujo de propina**: el modal de propina solo aparece tras elegir tarjeta/transferencia como método de pago, con botones rápidos de porcentaje (10%/15%/20%) y campo de monto específico. En efectivo, se muestra el campo de efectivo recibido antes de la propina opcional.
2. **División de cuenta** (solo admin): permite dividir cuenta (2-5) para pedidos en `entregado` o `cuenta_solicitada`; marca el pedido original como `dividido` y crea pedidos nuevos en `cuenta_solicitada` con etiqueta `Cuenta i/n`; imprime un ticket por cuenta.
3. **Cambio manual de estatus** (solo admin): desde Caja → "Pedidos Activos", un dropdown en el badge de estatus permite cambiar `estado` (sin tocar pago/propina) — solo para casos excepcionales.
4. **Entrega manual de bebidas** (mesero/admin): las bebidas (`Platillo.categoria == "Bebidas"`) no se entregan automáticamente; mesero/admin las marcan `entregado` desde Mesero → "Ver pedido actual". Caja muestra el estatus de items solo lectura.
5. **Matemática y metadatos del ticket**: las líneas del ticket usan precio unitario (`precio_cobrado / cantidad`) para evitar totales inflados; incluyen `Mesero`, `Hora llegada` (`fecha_creacion`) y `Hora salida` (`fecha_pago`, al pasar a `pagado`).
6. **Filtro de bebidas en KDS**: cocina/KDS oculta `Bebidas`; un pedido solo con bebidas no debe aparecer en KDS.

## Reglas generales (backend + frontend)

- Validar permisos de usuario en todos los endpoints protegidos.
- Probar funcionalidad de WebSocket al modificar features en tiempo real.
- Documentar cambios de API en los docs automáticos de FastAPI (`/docs`).
- Seguir las convenciones de naming existentes (ver `apps/backend/CONTEXT.md` y `apps/frontend/CONTEXT.md`).

## Resiliencia e idempotencia (vigente, no changelog)

- **Polling de respaldo inteligente**: `CajaView`, `KDSView`, `KDSManager` y `MeseroView` corren un polling permanente que refresca cada 5s si el WebSocket está caído (`wsConnected == false`). Con WebSocket conectado, el polling actúa como red de seguridad y hace un refresh preventivo solo si no hay tráfico en los últimos 45s (evita el estado "zombi"/half-open).
- **Reconexión manual en UI**: indicador visual del estado del WebSocket en `AppHeader.vue` y flotante en `KDSView.vue`; clic dispara reconexión inmediata en vez de esperar el backoff exponencial.
- **Idempotencia — creación de pedidos y artículos**: protección con `client_request_id` (UUID generado por el cliente). Un reintento tras corte de red con el mismo ID devuelve el pedido/artículos ya creados, sin duplicar.
- **Idempotencia — división de cuentas**: reintentar dividir una cuenta ya `dividido` devuelve de forma idempotente las cuentas hijas ya vinculadas (`parent_pedido_id`).
- **Idempotencia — edición de artículos**: reintentar eliminar un artículo ya borrado (cantidad 0) no falla con 400; se procesa idempotente.
