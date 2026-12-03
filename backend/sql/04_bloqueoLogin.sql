-- INAGRI: bloqueo del login tras 3 intentos fallidos (30 minutos).
-- Solo para bases que ya existen (las nuevas ya traen estas columnas en 01_tablas.sql).
-- Ejecutar con el usuario administrador:
--   psql -h <host> -U <usuario_admin> -d inagri -f sql/04_bloqueoLogin.sql

ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS intentos_fallidos INTEGER NOT NULL DEFAULT 0;
ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS bloqueado_hasta TIMESTAMPTZ;
