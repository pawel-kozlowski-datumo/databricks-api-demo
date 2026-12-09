#!/usr/bin/env bash
# To samo, co robią CLI, SDK i Terraform – tylko „na gołym” HTTP.
# Wymaga: zalogowania przez `databricks auth login --host $DATABRICKS_HOST` oraz jq.
set -euo pipefail

: "${DATABRICKS_HOST:=https://adb-7405604850724897.17.azuredatabricks.net}"

# Krótkotrwały token OAuth (U2M) zamiast PAT-a.
TOKEN=$(databricks auth token --host "$DATABRICKS_HOST" | jq -r .access_token)

echo "== Kim jestem (SCIM API)"
# GET /Me – dane użytkownika, do którego należy token.
curl -sS -H "Authorization: Bearer $TOKEN" \
  "$DATABRICKS_HOST/api/2.0/preview/scim/v2/Me" | jq '{userName, displayName}'

echo "== Lista jobów (Jobs API 2.2)"
# Pierwsze 25 jobów w workspace: ID i nazwa.
curl -sS -H "Authorization: Bearer $TOKEN" \
  "$DATABRICKS_HOST/api/2.2/jobs/list?limit=25" \
  | jq '.jobs[]? | {job_id, name: .settings.name}'

if [[ -n "${VOLUME_PATH:-}" ]]; then   # np. /Volumes/<catalog>/<schema>/raw
  echo "== Pliki w Volume (Files API)"
  # Zawartość katalogu wine_quality w Volume: nazwa i rozmiar plików.
  curl -sS -H "Authorization: Bearer $TOKEN" \
    "$DATABRICKS_HOST/api/2.0/fs/directories$VOLUME_PATH/wine_quality" \
    | jq '.contents[]? | {name, file_size}'
fi

echo "== Ostatnie runy"
# 5 najnowszych uruchomień jobów z wynikiem (SUCCESS/FAILED/...).
curl -sS -H "Authorization: Bearer $TOKEN" \
  "$DATABRICKS_HOST/api/2.2/jobs/runs/list?limit=5" \
  | jq '.runs[]? | {run_id, run_name, state: .state.result_state}'
