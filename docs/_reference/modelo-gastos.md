# Modelo de datos — Gastos

Factory de referencia citada desde `apps/backend/CONTEXT.md`. No es el mismo tema que [NOMINA.md](../NOMINA.md) (reglas de cálculo de nómina) — aquí solo se documenta la estructura del registro de gasto; `nomina` es uno de tres `tipo_gasto` posibles, sin desglose de artículos.

**Modelo y flujo:**
- `Gasto` es cabecera de compra con proveedor, tipo de gasto, método de pago, subtotal/total y `total_manual` opcional.
- `GastoDetalle` son líneas con artículo, cantidad y precio unitario.
- `nomina` no lleva artículos; se captura con `total_manual` + `notas` (nombre/periodo).

**Catálogos:**
- `Proveedor`: nombre, teléfono, dirección, notas.
- `CategoriaArticulo`: catálogo editable.
- `Articulo`: nombre, unidad, categoría, costo estándar.

**Enums y valores fijos:**
- Tipos de gasto: `directo`, `indirecto`, `nomina`.
- Métodos de pago: `efectivo`, `tarjeta`.
- Unidades válidas: `kg`, `g`, `lt`, `ml`, `pza`, `caja`, `paq`.

**API:**
- `/gastos` (CRUD con filtros por fecha, proveedor, tipo, método, categoría).
- `/gastos/proveedores`, `/gastos/categorias-articulo`, `/gastos/articulos`.

**UI (Admin):**
- Tab Gestión de Gastos con subtabs: Gastos, Proveedores, Artículos, Categorías.
