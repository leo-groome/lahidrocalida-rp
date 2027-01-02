# Bitácora — Turnos y Caja

Changelog histórico, no vigente. La referencia viva del módulo está en [docs/_reference/turnos-caja.md](../_reference/turnos-caja.md).

## Bug Fix Backend

- Corregido `NameError: name 'Opt' is not defined` en `app/routers/turnos.py`.
- Reemplazado alias `Opt` por `Optional` en parámetros de función `listar_turnos`.
- Servidor ahora inicia sin errores de importación.

## Mejoras UI — Modal Compacto

- Modal redimensionado: `max-w-4xl` → `max-w-2xl` (más estrecho).
- Altura máxima reducida: `max-h-[90vh]` → `max-h-[85vh]`.
- Header más compacto con menos padding.
- Tabla de denominaciones con fuentes y elementos más pequeños.
- Botones +/- reducidos (`w-8 h-8` → `w-6 h-6`).
- Inputs numéricos más estrechos (`w-20` → `w-14`).
- Scroll vertical solo en contenido, no en todo el modal.
- Espacios entre secciones optimizados.

## Mejoras en Reporte del Día — CajaView

- Eliminada la caja inicial con 3 recuadros (propina efectivo, tarjeta, total) en "Reporte del día".
- Agregada tabla completa "Pedidos del Día" desde AdminView.vue a la sección de analíticas, con filtros por método de pago, ordenamiento por fecha y resumen estadístico.
- Conectadas las analíticas al WebSocket para actualizaciones en tiempo real, eliminando el polling automático de 60 segundos.
- Actualizado endpoint backend `/reportes/dia/tickets` para incluir campo `tipo_orden` en la respuesta.
- Actualizadas interfaces TypeScript para incluir `tipo_orden` opcional en `ReporteDiaTicket`.
