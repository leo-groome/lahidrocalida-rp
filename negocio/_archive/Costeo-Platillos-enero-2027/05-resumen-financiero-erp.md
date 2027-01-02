# Resumen Financiero — La Hidrocálida

Datos del ERP (`lahidrocalida.vercel.app/admin`, sesión Claudio/Root Admin, leído 01-ene-2027) + confirmación directa de Claudio sobre gastos fijos que el ERP todavía no registra.

## Ventas (ERP, año 2026 completo — 01-ene al 31-dic-2026)

| Métrica | Valor |
|---|---|
| Ventas totales 2026 | **$2,154,712.35** |
| Ventas mensuales promedio | $179,559.36 |
| Ticket promedio | $317.62 |
| Efectivo | 49% · $1,047,015.05 · 3,498 tickets |
| Tarjeta | 51% · $1,096,679.30 · 3,253 tickets |
| Transferencia | <1% · $9,289.00 · 25 tickets |
| Uber Eats | $18,737.00 · 84 tickets (fuera de caja) |
| Propinas | $192,985.55 (efectivo $104,800.80 · tarjeta $88,184.75) |

## Gastos fijos mensuales — CONFIRMADOS por Claudio (02-ene-2027)

| Concepto | Monto mensual | Notas |
|---|---|---|
| Renta | $25,000.00 | — |
| Luz | $7,000.00 | Rango real $6,000-$8,000, se usó el promedio |
| Agua | $500.00 | — |
| Gas | $2,857.14 | Pagan $2,000 cada 21 días, prorrateado a 30 |
| Internet | $0.00 | No pagan, se lo comparten con el vecino/plaza |
| Contador | $0.00 | No tienen |
| Sistema POS/software | $0.00 | Es propio, sin costo recurrente |
| **Total servicios + renta** | **$35,357.14** | |

## Nómina

| Métrica | Valor | Fuente |
|---|---|---|
| Nómina semanal | ~$10,464 – $11,000 | Sheet histórico (33 semanas de 2026), confirmado por Claudio como la cifra real, **sin duplicado** con el módulo `nomina_periodos` del ERP |
| Nómina mensual (×4.33 semanas) | **~$45,309 – $47,630** | |
| % sobre ventas mensuales | ~25-27% | Dentro de rango sano (25-35%) |

El ERP tiene 10 empleados activos en Recursos Humanos (Cocina: Monica, Lalo, Alejandro · Meseros: Cesar, Gustavo, Santiago, Ricardo, Eli · Caja: Caja, Olivia) con registro de horas por turno, pero el monto de pago por hora/rol no se revisó a detalle — pendiente si se quiere calcular el impacto exacto del nuevo salario mínimo (vigente desde 01-ene-2027) por empleado.

## Gastos fijos totales mensuales

**Renta + servicios + nómina ≈ $80,666 – $82,987/mes**, que es **~45-46% de las ventas mensuales promedio** — antes de un solo peso de insumo.

## Insumos — piso conocido, todavía incompleto

| Concepto | Monto semanal | Fuente |
|---|---|---|
| Carne | $2,000 | Resumen del propio Claudio, 24-nov-2026 |
| Verdura | $2,000 | ídem |
| Pollo | $1,000 | ídem |
| Queso | $1,000 | ídem |
| Refresco | $1,600 | ídem |
| Maíz pozolero | $408 (12kg × $34) | Confirmado 02-ene-2027 |
| **Piso semanal total** | **$12,008** | No incluye condimentos, tortillas extra, ni semanas altas de carne/verdura (hasta $3,127 y $2,544 respectivamente) |
| **Piso mensual (×4.33)** | **~$52,000** | ~29% de ventas — pero este número es un PISO, el real es más alto |

## Utilidad estimada (techo optimista, no el número final)

```
Ventas mensuales:           $179,559
(-) Gastos fijos (renta+servicios+nómina): -$82,000 (~46%)
(-) Insumos (piso, incompleto):            -$52,000 (~29%)
= Utilidad mensual estimada:                ~$45,559 (~25% margen)
```

**Esto es el piso más optimista posible.** El food cost real es más alto porque falta: condimentos, semanas altas de compra, tortillas adicionales, gas de nixtamalización, y sobre todo — el costeo por platillo (ver archivos 02 y 03) ya muestra que algunos insumos (frijol, manteca) siguen sin precio en el ERP.

## ¿Es rentable el negocio hoy?

Con lo que se sabe: **probablemente sí, con margen saludable (~20-25%)**, pero no se puede afirmar con certeza total hasta que el food cost completo (no solo el piso) esté cerrado. El costeo por platillo del sope (archivo 03) apunta en esa dirección — food cost real de 18-21%, mejor que el 28-35% esperado — lo cual sugiere que el margen real del negocio podría ser mejor de lo que el "piso" de insumos sugiere, no peor.

## Fuente completa con fórmulas

`Auditoria_Precios_2027.xlsx`, Hoja 3 ("Resumen Financiero"), con código de colores: verde = confirmado, amarillo = estimado, rojo = pendiente.
