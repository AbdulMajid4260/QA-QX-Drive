#!/bin/sh
set -eu
psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set=ON_ERROR_STOP=1 <<'SQL'
\getenv app_name Qx_DB_USER
\getenv app_pass Qx_DB_PASSWORD
\getenv app_db POSTGRES_DB
CREATE ROLE :"app_name" LOGIN PASSWORD :'app_pass' NOSUPERUSER NOCREATEDB NOCREATEROLE;
ALTER DATABASE :"app_db" OWNER TO :"app_name";
ALTER SCHEMA public OWNER TO :"app_name";
SQL
