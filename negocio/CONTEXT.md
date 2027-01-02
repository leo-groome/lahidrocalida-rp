# Cómo caminar este mapa

Este Brain es un **mapa de contexto** (Context map): nodos = negocio, equipo, operación, productos, finanzas, ERP. Cada carpeta numerada es un nodo o grupo de nodos; `05-costeo/platillos/` es además una **librería de registros** — un archivo por platillo, con `status` propio.

## Regla de propiedad de datos (no negociable)

- **ERP = fuente de datos transaccionales**: ventas, horas trabajadas, compras registradas, catálogo de insumos con costo. Este Brain no duplica esas tablas.
- **Brain = reglas, contexto y lo que el ERP no puede capturar todavía**: por qué un número es lo que es, qué falta, qué se está midiendo, decisiones y su fecha.
- **Excepción temporal — Nómina**: el Sheet histórico (no el módulo de nómina del ERP) es la fuente de verdad hoy. El ERP ya registra horas y tarifa por hora, pero no captura bien horas extra ni retardos — está en desarrollo. Cuando el módulo de nómina del ERP sea preciso y suficientemente simple de usar, esta excepción se retira y el ERP pasa a ser fuente única. Ver [07-finanzas/resumen-financiero.md](07-finanzas/resumen-financiero.md).
- **Gastos pequeños sin registrar**: no es "mala administración" en el sentido de mal gasto — es que compras mundanas (chicas, sueltas) a veces no se capturan en el ERP. Es un problema de fricción de captura, no de control. Ver [09-erp/mejoras-pendientes.md](09-erp/mejoras-pendientes.md).

## Estado del costeo (mission en curso)

Todo el menú está en proceso de pasar de "al ojo" a medido. Mientras eso avanza, cada receta en [04-productos/recetas/](04-productos/recetas/) y cada registro en [05-costeo/platillos/](05-costeo/platillos/) debe declarar si sus cantidades son `medido` o `estimado-al-ojo`. Ver [05-costeo/CONTEXT.md](05-costeo/CONTEXT.md).

## Walk test

Abrir [AGENTS.md](AGENTS.md) → la tabla manda a la carpeta correcta en una lectura más. Cada carpeta numerada tiene su propio archivo `.md` de nodo (o `CONTEXT.md` si es una librería) que dice qué contiene y qué falta.
