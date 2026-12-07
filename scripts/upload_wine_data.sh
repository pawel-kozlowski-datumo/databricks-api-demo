#!/usr/bin/env bash
# Wgrywa pliki zbioru Wine Quality (UCI) do volume'u `raw` w schemacie wskazanego targetu bundle'a.
# `databricks fs cp` korzysta pod spodem z Files API (PUT /api/2.0/fs/files/Volumes/...).
#
# Użycie:  scripts/upload_wine_data.sh <target>          (np. dev, prod)
#          VOLUME_PATH=/Volumes/<katalog>/<schemat>/raw scripts/upload_wine_data.sh <target>
#          (VOLUME_PATH pomija odczyt ścieżki z konfiguracji bundle'a)
# Dane:    data/wine_quality/winequality-{red,white}.csv, jeśli oba pliki istnieją;
#          w przeciwnym razie archiwum jest pobierane z UCI do katalogu tymczasowego.
# Zbiór:   Cortez et al. (2009), Wine Quality, UCI ML Repository, licencja CC BY 4.0.
set -euo pipefail

TARGET="${1:?Podaj target, np. dev}"
UCI_ZIP_URL="https://archive.ics.uci.edu/static/public/186/wine+quality.zip"
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOCAL_DIR="$REPO_ROOT/data/wine_quality"

# 1) Ścieżka docelowa: jeśli nie podano VOLUME_PATH, odczytujemy ją z rozwiązanej
#    konfiguracji bundle'a (w trybie development nazwa schematu dostaje prefiks użytkownika).
if [[ -z "${VOLUME_PATH:-}" ]]; then
  VOLUME_PATH=$(cd "$REPO_ROOT" && databricks bundle validate -t "$TARGET" --output json 2>/dev/null \
    | jq -r '.resources | "/Volumes/" + .schemas.wine.catalog_name + "/" + .schemas.wine.name + "/" + .volumes.raw.name')
fi
# Nierozwiązana zmienna (`${...}`) lub brak pola w JSON-ie (`null`) oznacza błąd.
if [[ "$VOLUME_PATH" == *'${'* || "$VOLUME_PATH" == *null* ]]; then
  echo "Nie udało się ustalić ścieżki volume: $VOLUME_PATH" >&2
  echo "Ustaw ją ręcznie: VOLUME_PATH=/Volumes/<katalog>/<schemat>/raw" >&2
  exit 1
fi
echo "Volume: $VOLUME_PATH"

# 2) Pliki źródłowe: lokalna kopia albo pobranie archiwum z UCI.
SRC_DIR="$LOCAL_DIR"
if [[ ! -f "$SRC_DIR/winequality-red.csv" || ! -f "$SRC_DIR/winequality-white.csv" ]]; then
  SRC_DIR="$(mktemp -d)"
  echo "Pobieram dane z UCI do $SRC_DIR"
  curl -fsSL "$UCI_ZIP_URL" -o "$SRC_DIR/wine_quality.zip"
  unzip -q -o "$SRC_DIR/wine_quality.zip" -d "$SRC_DIR"
fi

# 3) Upload przez Files API (katalog docelowy tworzony, jeśli nie istnieje).
databricks fs mkdir "dbfs:$VOLUME_PATH/wine_quality"
for wine_type in red white; do
  databricks fs cp --overwrite \
    "$SRC_DIR/winequality-$wine_type.csv" \
    "dbfs:$VOLUME_PATH/wine_quality/winequality-$wine_type.csv"
done

# 4) Kontrola: lista wgranych plików.
databricks fs ls "dbfs:$VOLUME_PATH/wine_quality"
