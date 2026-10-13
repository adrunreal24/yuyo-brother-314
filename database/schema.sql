-- =====================================================================
-- YUYO BROTHER 314 — ESQUEMA DE BASE DE DATOS
-- =====================================================================
--
-- Este archivo crea las 5 tablas del panel, sus índices, y habilita
-- Row Level Security (RLS). Se ejecuta UNA SOLA VEZ al instalar el
-- proyecto en un Supabase nuevo.
--
-- Cómo usarlo:
--   1. Abrir el proyecto en Supabase.
--   2. Menú lateral → SQL Editor.
--   3. Clic en "New query".
--   4. Pegar TODO este archivo.
--   5. Clic en "Run" (abajo a la derecha).
--   6. Debe decir "Success. No rows returned".
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. MEMBERS (Socios del club)
-- ---------------------------------------------------------------------
CREATE TABLE public.members (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    cedula TEXT,
    status TEXT NOT NULL DEFAULT 'Miembro Activo',
    date TEXT,
    founder TEXT DEFAULT 'No',
    role TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- 2. DELIVERIES (Retiros de cada socio)
-- ---------------------------------------------------------------------
CREATE TABLE public.deliveries (
    id BIGINT PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    member_id UUID NOT NULL REFERENCES public.members(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    species TEXT,
    grams NUMERIC(8,2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_deliveries_member ON public.deliveries(member_id);
CREATE INDEX idx_deliveries_date ON public.deliveries(date);
CREATE INDEX idx_deliveries_member_date ON public.deliveries(member_id, date);

-- ---------------------------------------------------------------------
-- 3. PLANT_LOTS (Lotes de cultivo)
-- ---------------------------------------------------------------------
CREATE TABLE public.plant_lots (
    id BIGINT PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    genetics TEXT NOT NULL,
    plant_count INTEGER NOT NULL,
    phase TEXT NOT NULL,
    sow_date DATE NOT NULL,
    room_desc TEXT,
    manager TEXT,
    est_yield_per_plant NUMERIC(6,2),
    harvested BOOLEAN DEFAULT FALSE,
    harvested_grams NUMERIC(8,2) DEFAULT 0,
    substrate JSONB DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_plant_lots_phase ON public.plant_lots(phase);

-- ---------------------------------------------------------------------
-- 4. HARVESTS (Cosechas reales)
-- ---------------------------------------------------------------------
CREATE TABLE public.harvests (
    id BIGINT PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    lot_id BIGINT REFERENCES public.plant_lots(id) ON DELETE SET NULL,
    genetics TEXT NOT NULL,
    date DATE NOT NULL,
    grams NUMERIC(8,2) NOT NULL,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_harvests_lot ON public.harvests(lot_id);
CREATE INDEX idx_harvests_date ON public.harvests(date);

-- ---------------------------------------------------------------------
-- 5. GENETICS (Biblioteca de genéticas)
-- ---------------------------------------------------------------------
CREATE TABLE public.genetics (
    id BIGINT PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    name TEXT NOT NULL,
    dominance TEXT,
    flowering_days TEXT,
    notes TEXT,
    url_cannaconnection TEXT,
    url_seedfinder TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_genetics_name ON public.genetics(name);

-- =====================================================================
-- SEGURIDAD: ROW LEVEL SECURITY (RLS)
-- =====================================================================
--
-- Habilitamos RLS en TODAS las tablas. No creamos ninguna política
-- para los roles 'anon' ni 'authenticated', lo que significa que
-- CUALQUIER request que use la 'anon' key será DENEGADA automáticamente.
--
-- El backend Flask (Render) usa la 'service_role' key, que bypassa
-- RLS por completo. Así, solo el backend puede leer/escribir datos.
-- =====================================================================

ALTER TABLE public.members ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.deliveries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.plant_lots ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.harvests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.genetics ENABLE ROW LEVEL SECURITY;

-- Documentación en el esquema
COMMENT ON TABLE public.members IS 'Socios del club. Acceso: solo backend con service_role.';
COMMENT ON TABLE public.deliveries IS 'Retiros. Acceso: solo backend con service_role.';
COMMENT ON TABLE public.plant_lots IS 'Lotes de cultivo. Acceso: solo backend con service_role.';
COMMENT ON TABLE public.harvests IS 'Cosechas. Acceso: solo backend con service_role.';
COMMENT ON TABLE public.genetics IS 'Biblioteca de genéticas. Acceso: solo backend con service_role.';
