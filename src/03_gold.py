# Databricks notebook source
# MAGIC %md
# MAGIC # Gold: tabele pod analizy
# MAGIC - `gold_quality_by_type` – profil chemiczny win dla każdej oceny (czerwone vs białe)
# MAGIC - `gold_alcohol_bands` – czy mocniejsze wino dostaje lepsze oceny?

# COMMAND ----------

dbutils.widgets.text("catalog", "")
dbutils.widgets.text("schema", "")

catalog = dbutils.widgets.get("catalog")
schema = dbutils.widgets.get("schema")

# COMMAND ----------

from wine_pipeline.transformations import quality_by_alcohol_band, quality_by_type

silver = spark.table(f"{catalog}.{schema}.silver_wine")

outputs = {
    "gold_quality_by_type": quality_by_type(silver),
    "gold_alcohol_bands": quality_by_alcohol_band(silver),
}
for name, df in outputs.items():
    df.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{catalog}.{schema}.{name}")

display(spark.table(f"{catalog}.{schema}.gold_alcohol_bands"))
