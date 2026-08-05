-- =============================================================================
-- Chronoscope PostgreSQL Initialization Script
-- This runs once on first container start.
-- =============================================================================

-- Create application user with restricted permissions
CREATE USER chronoscope_app WITH PASSWORD 'changeme_app_password';

-- Grant connection and schema usage
GRANT CONNECT ON DATABASE chronoscope TO chronoscope_app;
GRANT USAGE ON SCHEMA public TO chronoscope_app;

-- Grant standard DML on all current and future tables
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO chronoscope_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO chronoscope_app;

-- The WORM audit_log table will have UPDATE/DELETE revoked in a migration.
-- See services/api-gateway/alembic/versions/002_audit_log_worm.py
