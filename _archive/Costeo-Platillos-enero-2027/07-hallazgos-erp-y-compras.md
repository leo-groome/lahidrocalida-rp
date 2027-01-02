# Hallazgos del ERP y del Informe de Compras Fase 1

## Estado real del ERP (lahidrocalida.vercel.app/admin)

Revisado en vivo el 01-ene-2027 (sesión Claudio/Root Admin, solo lectura).

### Gastos — el módulo apenas se está llenando

- **Egresos totales registrados en TODO 2026: $104,936.29** — contra $2,154,712 en ventas. Es matemáticamente imposible que sea el gasto real de un restaurante de ese tamaño (nómina + insumos normalmente son 50-65% de ventas). Confirma que el ERP **apenas se está migrando** para registrar gastos (confirmado por Claudio).
- **"Servicios y fijos" estaba completamente vacío**: "Aún no hay pagos recurrentes" — ni renta, ni luz, ni agua, ni gas estaban cargados. Esos montos se obtuvieron directo de Claudio (ver [05-resumen-financiero-erp.md](05-resumen-financiero-erp.md)).
- Top categorías de gasto SÍ registrado en el ERP (año 2026, $104,936 total): Nómina 21.4% ($22,466) · Derivados Maíz 18.0% ($18,920) · Verduras 10.3% ($10,800) · Condimentos 8.1% ($8,458) · Proteínas 7.9% ($8,286).
- Top proveedores registrados: Nómina ($8,500) · Tamales Paseos ($6,750) · Sopes Mercado Bonanza ($5,725) · Jerezana ($5,417) · Cafira ($4,994) · José Cruz Maíz ($4,695) · Abarrotellez ($4,048) · Tortillería La Fé en Dios ($3,728) · Alpura ($3,315) · Agropecuario ($3,284), entre otros 20+ proveedores más.

### Catálogo de insumos (`/gastos/articulos`) — 117 artículos

Estructura completa (categorías: verduras, proteínas, lácteos, condimentos, desechables, limpieza, higiene personal, curtidos, leguminosas, derivados maíz, bebidas) pero **muchos artículos activos tienen `costo_estandar = $0.00`**: Cebolla, Limón, Chile poblano, Chile serrano, Jitomate, Zanahoria, Ajo, Cilantro, Frijol, Pollo, Cerdo, Queso rallado, Queso sierra, Crema, Manteca, Refresco, Cueritos, Pata, Tortilla para taco, Tortilla enchilada, Sopes. Ver [01-insumos-precios.md](01-insumos-precios.md) para los valores reales que sí se confirmaron fuera del sistema.

Artículos que SÍ tenían costo cargado y correcto: Tostada ($70/paq 100pz), Orégano ($400/kg), Hueso Tuetanero ($10/kg), Masa para quesadillas ($16/kg), Trompa Curtida ($90/kg).

Artículo con costo desactualizado: Maíz Pozolero ($30/kg en ERP vs. $34/kg real confirmado).

Discrepancia sin resolver: Rábano en catálogo a $15.00/**paq** vs. $38.75-$40.00/**pza-manojo** confirmado por compra real — posible diferencia de presentación, no confirmada.

### Recursos Humanos

10 empleados activos con seguimiento de horas por turno (Cocina: Monica, Lalo, Alejandro · Meseros: Cesar, Gustavo, Santiago, Ricardo, Eli · Caja: Caja, Olivia). No se revisó el monto de pago por hora/rol — pendiente si se quiere calcular el impacto exacto del aumento al salario mínimo vigente desde 01-ene-2027.

## Informe de Compras Fase 1 (documento previo, `Informe de Compras — La Hidrocálida.md`)

Resumen de lo ya consolidado antes de esta sesión, para no repetir el trabajo:

- **4 fuentes cruzadas**: Google Sheet (19-abr a 10-dic-2026, 539 líneas — 94% nómina, no compras), chat "Tío Abraham" (bitácora real de compras por transferencia, 245+ menciones, nunca migrada al sistema), chat de tickets "CDL" (348 fotos, se quedó mudo el 18-nov-2026 cuando empezó a usarse el módulo de compras del ERP — confirma que no falta nada, solo cambió de canal), y el propio ERP (nov-2026 en adelante, ya estructurado).
- **Nómina semanal del Sheet histórico**: promedio $10,464, mediana $10,937, desviación ±$3,627 — estable, sin señales de descontrol. 3 semanas atípicas (semana 21 casi el doble; semanas 38 y 45 muy por debajo, probablemente registro incompleto).
- **Precios verificados con ticket real** (antes de las notas de verdura de esta sesión): pechuga +41.6%, chile poblano +40% (corregido a +156% con las notas nuevas, ver 01), pierna de puerco -5.7%, tamal +28.6%.

## Próximos pasos que el propio Informe de Compras ya señalaba (siguen vigentes)

1. Migrar el histórico (Sheet + WhatsApp Tío Abraham + tickets CDL) al ERP para que el dashboard de Analíticas refleje el gasto real, no solo lo capturado desde noviembre.
2. OCR selectivo de las 348 fotos de tickets del chat "CDL" si se quiere precisión peso por peso del histórico completo (se hizo OCR selectivo de 9 fotos, no las 348).
