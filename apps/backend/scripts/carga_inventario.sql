-- Carga inicial de inventario (VAL-306). Repetible: no duplica ni sobrescribe lo ya capturado.
-- Requiere la migración a7b8c9d0e1f2. Uso: psql -v sucursal_id=1 -f carga_inventario.sql
\set ON_ERROR_STOP on
BEGIN;

CREATE TEMP TABLE carga (
  categoria text, nombre text, alias text, unidad text,
  minimo numeric, objetivo numeric, proveedor text, activo boolean
) ON COMMIT DROP;

INSERT INTO carga (categoria, nombre, alias, unidad, minimo, objetivo, proveedor, activo) VALUES
  ('Abarrotes', 'Aceite', NULL, 'litro', NULL, NULL, NULL, TRUE),
  ('Abarrotes', 'Arroz', NULL, 'kg', NULL, NULL, NULL, TRUE),
  ('Abarrotes', 'Azúcar', NULL, 'kg', NULL, NULL, NULL, TRUE),
  ('Abarrotes', 'Café', NULL, 'kg', NULL, NULL, NULL, TRUE),
  ('Abarrotes', 'Carnation', NULL, 'lata', NULL, NULL, NULL, TRUE),
  ('Abarrotes', 'Chicharrón duro', NULL, 'kg', NULL, NULL, NULL, TRUE),
  ('Abarrotes', 'Chocolate líquido', NULL, 'litro', NULL, NULL, NULL, TRUE),
  ('Abarrotes', 'Crema para café', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Abarrotes', 'Desinfectante para lechuga', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Abarrotes', 'Jamaica', NULL, 'kg', NULL, NULL, NULL, TRUE),
  ('Abarrotes', 'Knorr Suiza', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Abarrotes', 'Knorr tomate', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Abarrotes', 'Maizena', NULL, 'kg', NULL, NULL, NULL, TRUE),
  ('Abarrotes', 'Sal', NULL, 'kg', NULL, NULL, NULL, TRUE),
  ('Abarrotes', 'Splenda o similar', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Abarrotes', 'Vainilla', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Abarrotes', 'Vinagre blanco', NULL, 'litro', NULL, NULL, NULL, TRUE),
  ('Bases', 'Sope 60 g', NULL, 'pieza', NULL, NULL, 'Sopes Mercado Bonanza', TRUE),
  ('Bases', 'Tortilla 14 amarilla delgada', 'Tortilla taco (exclusiva tacos de papa)', 'kg', NULL, NULL, 'Tortillería La Fe en Dios', TRUE),
  ('Bases', 'Tortilla 16 amarilla delgada', 'Tortilla enchilada', 'kg', NULL, NULL, 'Tortillería La Fe en Dios', TRUE),
  ('Bases', 'Tostada', NULL, 'pieza', NULL, NULL, 'Tostadas Montoya', TRUE),
  ('Curtidos', 'Chile jalapeño', NULL, 'kg', NULL, NULL, 'Delencur Curtidos', TRUE),
  ('Curtidos', 'Cueritos', NULL, 'kg', NULL, NULL, 'Delencur Curtidos', TRUE),
  ('Curtidos', 'Manitas', NULL, 'kg', NULL, NULL, 'Delencur Curtidos', TRUE),
  ('Curtidos', 'Zanahoria curtida', NULL, 'kg', NULL, NULL, 'Delencur Curtidos', TRUE),
  ('Desechables de servicio', 'Bolsa camiseta azul', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Desechables de servicio', 'Bolsa camiseta naranja', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Desechables de servicio', 'Bolsa camiseta rosa', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Desechables de servicio', 'Bolsa camiseta verde', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Desechables de servicio', 'Bolsa negra 60x90 (bote chico)', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Desechables de servicio', 'Bolsa negra 70+30x120 (bote grande)', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Desechables de servicio', 'Cuchara desechable', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Desechables de servicio', 'Grapas', NULL, 'caja', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Desechables de servicio', 'Plumón/plumas', NULL, 'pieza', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Desechables de servicio', 'Tenedor desechable', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Empaque para llevar', 'Bolsa cocina 18x25', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Empaque para llevar', 'Bolsas destraza #14', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Empaque para llevar', 'Bolsas mini servicio 8x10', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Empaque para llevar', 'Bolsas salsera 10x25', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Empaque para llevar', 'Bolsas vaso litro 25x35', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Empaque para llevar', 'Bolsa tostada 15x25', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Empaque para llevar', 'Charola Reyma 8x8', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Empaque para llevar', 'Charola Reyma hamburguesa', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Empaque para llevar', 'Emplaye', NULL, 'rollo', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Empaque para llevar', 'Tapa vaso litro térmico Reyma', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Empaque para llevar', 'Vaso litro térmico Reyma', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Empaque para llevar', 'Vaso medio térmico Reyma', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Empaque para llevar', 'Vaso y tapa #0', NULL, 'paquete', NULL, NULL, 'Jaguar del Centro', TRUE),
  ('Especias', 'Canela', NULL, 'kg', NULL, NULL, NULL, TRUE),
  ('Especias', 'Clavo', NULL, 'kg', NULL, NULL, NULL, TRUE),
  ('Especias', 'Comino', NULL, 'kg', NULL, NULL, NULL, TRUE),
  ('Especias', 'Laurel', NULL, 'kg', NULL, NULL, NULL, TRUE),
  ('Especias', 'Orégano', NULL, 'kg', NULL, NULL, NULL, TRUE),
  ('Especias', 'Pimienta negra', NULL, 'kg', NULL, NULL, NULL, TRUE),
  ('Fríos', 'Cerdo', 'Pierna combo', 'pieza', NULL, NULL, 'Cafira', TRUE),
  ('Fríos', 'Crema Alpura', NULL, 'pieza', NULL, NULL, 'Alpura', TRUE),
  ('Fríos', 'Hielo', NULL, 'bolsa', NULL, NULL, NULL, TRUE),
  ('Fríos', 'Manteca', 'Manteca — cubeta 15 kg, pedir al quedar 1/4 (revisión visual)', 'cubeta', NULL, NULL, 'Cafira', TRUE),
  ('Fríos', 'Pay', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Fríos', 'Pollo', NULL, 'kg', NULL, NULL, 'Distribuidora Roca', TRUE),
  ('Fríos', 'Prensado', 'Chicharrón prensado en cubos — presentación y mínimo pendientes', 'kg', NULL, NULL, 'Cafira', TRUE),
  ('Fríos', 'Queso rallado', NULL, 'kg', NULL, NULL, NULL, TRUE),
  ('Fríos', 'Queso sierra', NULL, 'kg', NULL, NULL, NULL, TRUE),
  ('Insumos crudos', 'Cal', NULL, 'g', '500.000', NULL, NULL, TRUE),
  ('Insumos crudos', 'Hueso tuetanero de cerdo', NULL, 'kg', '5.000', NULL, 'Cafira', TRUE),
  ('Insumos crudos', 'Maíz cocido', NULL, 'bowl', '1.000', NULL, NULL, TRUE),
  ('Insumos crudos', 'Maíz pozolero crudo', NULL, 'kg', '12.000', NULL, NULL, TRUE),
  ('Limpieza', 'Atomizadores', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Limpieza', 'Cloro', NULL, 'litro', NULL, NULL, NULL, TRUE),
  ('Limpieza', 'Destapacaños', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Limpieza', 'Esponja para limpiar', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Limpieza', 'Estropajo', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Limpieza', 'Fibra metal', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Limpieza', 'Jabón líquido manos', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Limpieza', 'Jabón trastes', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Limpieza', 'Mata tecuejos', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Limpieza', 'Pinol', NULL, 'litro', NULL, NULL, NULL, TRUE),
  ('Limpieza', 'Raid', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Limpieza', 'Vinagre blanco industrial', NULL, 'litro', NULL, NULL, NULL, TRUE),
  ('Protección y herramientas', 'Guantes baño', NULL, 'par', NULL, NULL, NULL, TRUE),
  ('Protección y herramientas', 'Guantes cocina', NULL, 'par', NULL, NULL, NULL, TRUE),
  ('Protección y herramientas', 'Lijas', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Refresco', 'Agua mineral 355', NULL, 'lata', NULL, NULL, NULL, TRUE),
  ('Refresco', 'Coca regular 355', NULL, 'lata', NULL, NULL, NULL, TRUE),
  ('Refresco', 'Coca zero 355', NULL, 'lata', NULL, NULL, NULL, TRUE),
  ('Refresco', 'Sprite 355', NULL, 'lata', NULL, NULL, NULL, TRUE),
  ('Varios', 'Abrelatas', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Varios', 'Afilador', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Varios', 'Cofias', NULL, 'paquete', NULL, NULL, NULL, TRUE),
  ('Varios', 'Cubrebocas', NULL, 'paquete', NULL, NULL, NULL, TRUE),
  ('Varios', 'Guantes para cosas calientes', NULL, 'par', NULL, NULL, NULL, TRUE),
  ('Varios', 'Guantes para trabajo', NULL, 'par', NULL, NULL, NULL, TRUE),
  ('Varios', 'Papel de baño', NULL, 'rollo', NULL, NULL, NULL, TRUE),
  ('Varios', 'Pelapapas', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Varios', 'Sanitas', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Varios', 'Servilletas', NULL, 'paquete', NULL, NULL, NULL, TRUE),
  ('Verdura', 'Ajo', NULL, 'kg', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Verdura', 'Cebolla', NULL, 'kg', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Verdura', 'Chile ancho seco', NULL, 'kg', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Verdura', 'Chile de árbol', NULL, 'kg', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Verdura', 'Chile guajillo', NULL, 'kg', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Verdura', 'Chile serrano', NULL, 'kg', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Verdura', 'Cilantro', NULL, 'kg', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Verdura', 'Frijol', NULL, 'kg', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Verdura', 'Jitomate', NULL, 'kg', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Verdura', 'Lechuga', NULL, 'pieza', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Verdura', 'Limón', NULL, 'kg', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Verdura', 'Maíz blanco', NULL, 'kg', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Verdura', 'Papa', NULL, 'kg', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Verdura', 'Poblano', NULL, 'kg', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Verdura', 'Rábano', NULL, 'kg', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Verdura', 'Tomatillo', NULL, 'kg', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Verdura', 'Zanahoria', NULL, 'kg', NULL, NULL, 'Mario''s Fruits', TRUE),
  ('Bases', 'Tamales', NULL, 'pieza', NULL, NULL, 'Tamales Paseos', TRUE),
  ('Refresco', 'Garrafón de agua', NULL, 'pieza', NULL, NULL, NULL, TRUE),
  ('Refresco', 'Cerveza Victoria 355', NULL, 'caja', NULL, NULL, 'CHB Cerveza', TRUE),
  ('Refresco', 'Cerveza Corona 355', NULL, 'caja', NULL, NULL, 'CHB Cerveza', TRUE),
  ('Limpieza', 'Jabón en polvo', NULL, 'kg', NULL, NULL, NULL, TRUE);

INSERT INTO inventario_categorias (sucursal_id, nombre)
SELECT DISTINCT :sucursal_id, c.categoria FROM carga c
WHERE NOT EXISTS (
  SELECT 1 FROM inventario_categorias k
  WHERE k.sucursal_id = :sucursal_id AND lower(k.nombre) = lower(c.categoria)
);

INSERT INTO inventario_articulos
  (sucursal_id, nombre, alias, categoria_id, unidad, minimo, objetivo, proveedor_id, activo)
SELECT :sucursal_id, c.nombre, c.alias, k.id, c.unidad, c.minimo::numeric, c.objetivo::numeric,
  (SELECT p.id FROM proveedores p
   WHERE p.sucursal_id = :sucursal_id
     AND translate(lower(trim(p.nombre)), 'áéíóú', 'aeiou') = translate(lower(c.proveedor), 'áéíóú', 'aeiou')
   ORDER BY p.id LIMIT 1),
  c.activo
FROM carga c
JOIN inventario_categorias k
  ON k.sucursal_id = :sucursal_id AND lower(k.nombre) = lower(c.categoria)
WHERE NOT EXISTS (
  SELECT 1 FROM inventario_articulos i
  WHERE i.sucursal_id = :sucursal_id AND lower(i.nombre) = lower(c.nombre)
);

SELECT
  (SELECT count(*) FROM inventario_categorias WHERE sucursal_id = :sucursal_id) AS categorias,
  count(*) AS articulos, count(proveedor_id) AS con_proveedor
FROM inventario_articulos WHERE sucursal_id = :sucursal_id;

COMMIT;
