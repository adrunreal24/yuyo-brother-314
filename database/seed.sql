-- =====================================================================
-- YUYO BROTHER 314 — DATOS DE EJEMPLO
-- =====================================================================
--
-- Este archivo inserta datos de ejemplo para que el panel arranque con
-- algo visible al primer login. NO es obligatorio ejecutarlo.
--
-- Cómo usarlo:
--   1. Ejecutar PRIMERO el archivo schema.sql.
--   2. Menú lateral → SQL Editor → New query.
--   3. Pegar TODO este archivo.
--   4. Clic en "Run".
--   5. Los datos de ejemplo aparecen. Se pueden borrar después desde
--      el panel.
-- =====================================================================

-- Socios de ejemplo
INSERT INTO public.members (name, cedula, status, date, founder, role) VALUES
    ('Socio Ejemplo 1', '11111111', 'Miembro Activo', '01/01/2026', 'Si', 'Presidente'),
    ('Socio Ejemplo 2', '22222222', 'Miembro Activo', '01/01/2026', 'Si', 'Secretario'),
    ('Socio Ejemplo 3', '33333333', 'Pendiente de Aprobación', '01/01/2026', 'No', NULL);

-- Lote de ejemplo
INSERT INTO public.plant_lots (genetics, plant_count, phase, sow_date, room_desc, manager, est_yield_per_plant, substrate) VALUES
    ('Animal Cookies', 10, 'Vegetativo', '2026-01-15', 'Sala A - Carpa 1', 'Encargado de Cultivo', 50,
     '[{"product": "Tierra", "quantity": "200 L"}, {"product": "Perlita", "quantity": "50 L"}, {"product": "Humus", "quantity": "50 L"}]'::jsonb);

-- Genética de ejemplo
INSERT INTO public.genetics (name, dominance, flowering_days, notes, url_cannaconnection) VALUES
    ('Animal Cookies', 'Híbrido 50/50', '60-70 días',
     'La Animal Cookies es una índica dominante con un perfil de sabor único y potentes efectos. Ideal para relajarse.',
     'https://www.cannaconnection.com/es/variedades/animal-cookies');

-- Retiro de ejemplo (referencia al primer socio)
INSERT INTO public.deliveries (member_id, date, species, grams)
SELECT id, '2026-01-20', 'Indica', 20.0
FROM public.members
WHERE name = 'Socio Ejemplo 1';

-- Verificación: contar filas
SELECT 'members' AS tabla, COUNT(*) AS filas FROM public.members
UNION ALL
SELECT 'deliveries', COUNT(*) FROM public.deliveries
UNION ALL
SELECT 'plant_lots', COUNT(*) FROM public.plant_lots
UNION ALL
SELECT 'harvests', COUNT(*) FROM public.harvests
UNION ALL
SELECT 'genetics', COUNT(*) FROM public.genetics;
