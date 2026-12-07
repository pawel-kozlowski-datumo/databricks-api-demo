# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze: surowe CSV z Volume → `bronze_wine`
# MAGIC Wartości zostają jako stringi (tak jak w pliku). Normalizujemy tylko nazwy kolumn i dodajemy metadane.

# COMMAND ----------

dbutils.widgets.text("catalog", "")
dbutils.widgets.text("schema", "")

catalog = dbutils.widgets.get("catalog")
schema = dbutils.widgets.get("schema")
landing_dir = f"/Volumes/{catalog}/{schema}/raw/wine_quality"

# COMMAND ----------

# Pliki wgrywa CI przez Files API (scripts/upload_wine_data.sh).
# Awaryjnie próbujemy skopiować je z wbudowanych /databricks-datasets.


def ensure_landing_files():
    try:
        present = {f.name for f in dbutils.fs.ls(landing_dir)}
    except Exception:
        present = set()

    for wine_type in ("red", "white"):
        name = f"winequality-{wine_type}.csv"
        if name in present:
            continue
        try:
            dbutils.fs.cp(f"dbfs:/databricks-datasets/wine-quality/{name}", f"{landing_dir}/{name}")
            print(f"Skopiowano {name} z /databricks-datasets")
        except Exception as e:
            raise FileNotFoundError(
                f"Brak {landing_dir}/{name}. Uruchom: scripts/upload_wine_data.sh <target>"
            ) from e


ensure_landing_files()

# COMMAND ----------

from functools import reduce

from pyspark.sql import functions as F

from wine_pipeline.transformations import WINE_TYPES, normalize_column_names

frames = [
    spark.read.csv(f"{landing_dir}/winequality-{wine_type}.csv", sep=";", header=True)
    .withColumn("source_file", F.col("_metadata.file_path"))
    .transform(normalize_column_names)
    .withColumn("wine_type", F.lit(wine_type))
    .withColumn("ingested_at", F.current_timestamp())
    for wine_type in WINE_TYPES
]
bronze = reduce(lambda a, b: a.unionByName(b), frames)

target = f"{catalog}.{schema}.bronze_wine"
bronze.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(target)
print(f"{target}: {spark.table(target).count()} wierszy")
