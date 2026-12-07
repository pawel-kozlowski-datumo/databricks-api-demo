# Databricks notebook source
# MAGIC %md
# MAGIC # Data quality checks
# MAGIC Każdy nieudany warunek wywala task, a więc cały run joba, a więc pipeline CI/CD, który na niego czeka.

# COMMAND ----------

dbutils.widgets.text("catalog", "")
dbutils.widgets.text("schema", "")
dbutils.widgets.text("max_quarantine_ratio", "0.01")

catalog = dbutils.widgets.get("catalog")
schema = dbutils.widgets.get("schema")
max_quarantine_ratio = float(dbutils.widgets.get("max_quarantine_ratio"))

t = lambda name: spark.table(f"{catalog}.{schema}.{name}")

# COMMAND ----------

silver_rows = t("silver_wine").count()
quarantine_rows = t("silver_wine_quarantine").count()
quarantine_ratio = quarantine_rows / max(silver_rows + quarantine_rows, 1)
wine_types = {r.wine_type for r in t("silver_wine").select("wine_type").distinct().collect()}

failures = []
if silver_rows == 0:
    failures.append("silver_wine jest pusta")
if quarantine_ratio > max_quarantine_ratio:
    failures.append(f"kwarantanna {quarantine_ratio:.2%} > limit {max_quarantine_ratio:.2%}")
if wine_types != {"red", "white"}:
    failures.append(f"oczekiwano win czerwonych i białych, są: {sorted(wine_types)}")
for gold in ("gold_quality_by_type", "gold_alcohol_bands"):
    if t(gold).count() == 0:
        failures.append(f"{gold} jest pusta")

print(f"silver={silver_rows}, kwarantanna={quarantine_rows} ({quarantine_ratio:.2%}), typy={sorted(wine_types)}")
assert not failures, "Data quality FAILED:\n- " + "\n- ".join(failures)
print("Data quality OK")
