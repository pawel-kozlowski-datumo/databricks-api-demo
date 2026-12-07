# Databricks notebook source
# MAGIC %md
# MAGIC # Silver: typy, deduplikacja, reguły jakości
# MAGIC Wiersze łamiące reguły nie giną – lądują w `silver_wine_quarantine` z listą złamanych reguł.

# COMMAND ----------

dbutils.widgets.text("catalog", "")
dbutils.widgets.text("schema", "")

catalog = dbutils.widgets.get("catalog")
schema = dbutils.widgets.get("schema")

# COMMAND ----------

from wine_pipeline.transformations import (
    add_quality_label,
    apply_quality_rules,
    cast_types,
    deduplicate,
)

bronze = spark.table(f"{catalog}.{schema}.bronze_wine")
typed = bronze.transform(cast_types).transform(deduplicate)
valid, quarantine = apply_quality_rules(typed)
silver = valid.transform(add_quality_label)

for df, name in [(silver, "silver_wine"), (quarantine, "silver_wine_quarantine")]:
    df.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{catalog}.{schema}.{name}")

# COMMAND ----------

stats = {
    "bronze_rows": bronze.count(),
    "after_dedup": typed.count(),
    "silver_rows": spark.table(f"{catalog}.{schema}.silver_wine").count(),
    "quarantine_rows": spark.table(f"{catalog}.{schema}.silver_wine_quarantine").count(),
}
print(stats)

# Wartości tasku są widoczne w UI runu i w Jobs API (runs/get-output) – kolejne taski też mogą je czytać.
for key, value in stats.items():
    dbutils.jobs.taskValues.set(key=key, value=value)
