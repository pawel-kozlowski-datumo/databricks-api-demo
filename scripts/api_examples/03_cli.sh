#!/usr/bin/env bash
# Databricks CLI: komendy 1:1 z grupami REST API + `databricks api` do dowolnego endpointu.
set -euo pipefail

CATALOG="${CATALOG:-wine_quality_demo}"   # domyślnie: variables.catalog z databricks.yml

echo "== Komenda wysokiego poziomu"
databricks jobs list --output json | jq '.[] | {job_id, name: .settings.name}'

echo "== Dowolny endpoint REST przez CLI (auth załatwia CLI)"
databricks api get "/api/2.2/jobs/list?limit=5" | jq '.jobs[]? | .settings.name'

echo "== Unity Catalog"
databricks schemas list "$CATALOG" --output json | jq '.[].full_name'

echo "== Volumes i pliki (Unity Catalog + Files API)"
for schema in $(databricks schemas list "$CATALOG" --output json | jq -r '.[].name | select(test("wine"))'); do
  databricks fs ls "dbfs:/Volumes/$CATALOG/$schema/raw/wine_quality" || true
done

echo "== Bundle: co jest wdrożone na dev"
databricks bundle summary -t sandbox
