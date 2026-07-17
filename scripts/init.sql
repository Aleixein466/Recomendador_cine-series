-- scripts/init.sql
-- Script de inicialización de PostgreSQL para CineAgent

-- Habilitar extensión pgvector
CREATE EXTENSION IF NOT EXISTS vector;

-- Verificar instalación
SELECT extname, extversion FROM pg_extension WHERE extname = 'vector';
