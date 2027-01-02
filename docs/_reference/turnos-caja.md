# Turnos y cierre de caja

Factory de referencia citada desde `apps/backend/CONTEXT.md` y `apps/frontend/CONTEXT.md`. Control de efectivo y turnos de cajero.

## Backend — endpoints (`/turnos`)

- `POST /turnos/iniciar` — iniciar turno con conteo inicial.
- `POST /turnos/{id}/cerrar` — cerrar turno con conteo final y resumen automático.
- `GET /turnos/activo` — obtener turno activo actual.
- `GET /turnos` — listar turnos (filtros: fecha, estado, cajero).
- `GET /turnos/{id}` — detalle completo de turno.
- `PUT /turnos/{id}` — editar turno (solo si está abierto).
- `GET /turnos/{id}/resumen` — resumen para modal de cierre (comandas cobradas en efectivo, gastos del turno, total esperado en caja).

## Modelos de base de datos

- `Turno`: sucursal, cajero, fechas, totales, estado (abierto/cerrado).
- `TurnoDenominacion`: tipo (inicial/final), denominación (1000-1), cantidad, subtotal.

## Frontend — componentes

- `TurnoModal.vue`: modal reutilizable para inicio/cierre con 10 denominaciones.
- `CajaView.vue`: botón dinámico "Iniciar/Cerrar Turno" en barra superior.

## Flujo de usuario

1. Cajero hace clic en "Iniciar Turno" (verde).
2. Ingresa cantidades de billetes/monedas (1000, 500, 200, 100, 50, 20, 10, 5, 2, 1).
3. Sistema calcula total en tiempo real.
4. Al cerrar turno, calcula automáticamente: ventas en efectivo del turno, propinas en efectivo, diferencia entre conteo final y esperado.
5. Botón cambia a "Cerrar Turno" (rojo) durante el turno activo.

**Ejemplo request iniciar turno:**
```json
{
  "conteo_inicial": {
    "denominaciones": [
      {"denominacion": 1000, "cantidad": 5},
      {"denominacion": 500, "cantidad": 10},
      {"denominacion": 100, "cantidad": 20}
    ]
  },
  "observaciones": "Fondo inicial del día"
}
```

## Validaciones

- Solo un turno activo por sucursal.
- Solo cajeros/administradores pueden gestionar turnos.
- Cajeros solo pueden editar sus propios turnos.
- Denominaciones válidas: 1000, 500, 200, 100, 50, 20, 10, 5, 2, 1.
- Cálculos automáticos de ventas y diferencias.

El historial de correcciones y mejoras de UI de este módulo está en [docs/_archive/turnos-caja-changelog.md](../_archive/turnos-caja-changelog.md) — no es vigente, es bitácora.
