#!/bin/sh
# Runs once, when the database volume is empty: 2 databases, 3 roles with the least rights.
set -eu

psql -v ON_ERROR_STOP=1 -U postgres \
  -v reader="$READER_PASSWORD" -v loader="$LOADER_PASSWORD" -v app="$APP_PASSWORD" <<'SQL'
CREATE ROLE shop_reader LOGIN PASSWORD :'reader'; -- pipeline: reads the sales
CREATE ROLE results_loader LOGIN PASSWORD :'loader'; -- pipeline: writes the results
CREATE ROLE results_app LOGIN PASSWORD :'app'; -- API: reads the results, adds actions
ALTER ROLE shop_reader SET default_transaction_read_only = on;
CREATE DATABASE shop_source;
CREATE DATABASE shop_results;
CREATE DATABASE test_results; -- emptied by the tests
REVOKE CONNECT ON DATABASE shop_source, shop_results, test_results FROM PUBLIC;
GRANT CONNECT ON DATABASE shop_source TO shop_reader;
GRANT CONNECT ON DATABASE shop_results TO results_loader, results_app;
SQL

psql -v ON_ERROR_STOP=1 -U postgres -d shop_source -f /db/source.sql
psql -v ON_ERROR_STOP=1 -U postgres -d shop_source -c "GRANT SELECT ON sales TO shop_reader"

psql -v ON_ERROR_STOP=1 -U postgres -d shop_results -f /db/results.sql
psql -v ON_ERROR_STOP=1 -U postgres -d shop_results <<'SQL'
GRANT SELECT, INSERT, DELETE ON ALL TABLES IN SCHEMA public TO results_loader;
REVOKE INSERT, DELETE ON customer_actions FROM results_loader; -- never erased by a load
GRANT SELECT ON ALL TABLES IN SCHEMA public TO results_app;
GRANT INSERT ON customer_actions TO results_app;
SQL
