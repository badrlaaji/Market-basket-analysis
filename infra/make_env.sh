#!/bin/sh
# Write infra/.env (ignored by Git) with random passwords. Run once, from the repository root.
set -eu
file="$(dirname "$0")/.env"
if [ -e "$file" ]; then
  echo "$file already exists: kept"
  exit 0
fi
password() { od -An -N24 -tx1 /dev/urandom | tr -d ' \n'; }
admin=$(password) reader=$(password) loader=$(password) app=$(password)
server=localhost:5433
umask 077 # readable by you only
cat >"$file" <<ENV
POSTGRES_PASSWORD=$admin
READER_PASSWORD=$reader
LOADER_PASSWORD=$loader
APP_PASSWORD=$app
# Pipeline: read the sales, write the results
DATABASE_URL=postgresql://shop_reader:$reader@$server/shop_source
LOAD_URL=postgresql://results_loader:$loader@$server/shop_results
# API outside Docker
RESULTS_URL=postgresql://results_app:$app@$server/shop_results
# Demo data and tests
SEED_URL=postgresql://postgres:$admin@$server/shop_source
TEST_DATABASE_URL=postgresql://postgres:$admin@$server/test_results
ENV
echo "Wrote $file"
