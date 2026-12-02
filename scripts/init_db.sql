-- init_db.sql: Extensions and initial setup run once by Docker entrypoint
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";  -- for fuzzy name search
