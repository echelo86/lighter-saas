-- PostgreSQL initialization script for Lighter SaaS
-- This runs automatically when the postgres container starts for the first time

-- Create extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Create additional indexes for performance (will be created by Alembic migrations)
-- This is just a placeholder for any custom initialization

-- Grant permissions
GRANT ALL PRIVILEGES ON DATABASE lighter_saas TO lighter;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO lighter;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO lighter;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO lighter;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO lighter;