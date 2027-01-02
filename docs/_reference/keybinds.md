# Sistema de atajos de teclado (Keybinds y Numpad)

Factory de referencia citada desde `apps/frontend/CONTEXT.md`.

## 1. Entrada de NIP / PIN / Claves (`NipKeypad.vue`)

Funciona en login, asistencia, turnos y autorizaciones de administrador en Caja.
- **`0`–`9`** / **`Numpad0`–`Numpad9`**: ingresar dígitos directamente.
- **`Backspace` / `Delete`**: borrar el último dígito.
- **`Escape` / `C`**: cancelar / limpiar NIP.
- **`Enter` / `NumpadEnter`**: confirmar clave (si aplica).

## 2. Flujo de cobro rápido en Caja (`CajaView.vue`)

**Selección de método de pago:**
- **`E` / `1`**: Efectivo (abre calculadora de efectivo con auto-foco).
- **`T` / `2`**: Tarjeta (abre modal de propina).
- **`R` / `3`**: Transferencia (abre modal de propina).
- **`D`**: Dividir cuenta (si aplica).
- **`Esc`**: volver / cerrar modal.

**Calculadora de efectivo:**
- Entrada directa de recibido con Numpad.
- **`Enter`**: confirmar pago en efectivo.
- **`Esc`**: cancelar calculadora.

**Modal de propina:**
- **`1`**: 5% | **`2`**: 10% | **`3`**: 15% | **`0`**: 0% (sin propina).
- **`Enter`**: confirmar pago con propina.
- **`Esc`**: cancelar modal.

**Lista de cuentas (Overview / Cuentas):**
- **`↑`/`↓`/`←`/`→`/`J`/`K`**: mover el foco entre tarjetas.
- **`Enter`**: acción primaria (entregado → solicitar cuenta; cuenta solicitada → abrir cobro).
- **`P`** imprimir, **`X`** editar artículos, **`M`** menú de estatus (pide PIN de admin), **`Esc`** quitar foco.

**Modal editar propina:** **`E`** efectivo, **`T`** tarjeta, **`Enter`** guardar (pide PIN), **`Esc`** cancelar.

**Navegación general:**
- **`F2` / `Ctrl+F`**: enfocar buscador de pedidos.
- **`Esc`**: deseleccionar pedido activo.
