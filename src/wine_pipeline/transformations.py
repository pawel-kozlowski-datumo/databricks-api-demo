"""Logika pipeline'u Wine Quality jako czyste funkcje DataFrame -> DataFrame.

Notebooki tylko czytają parametry, wołają te funkcje i zapisują tabele.
Dzięki temu całą logikę da się przetestować lokalnie w CI, zanim trafi do workspace'u.
"""

import re

from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F

WINE_TYPES = ("red", "white")

NUMERIC_COLUMNS = [
    "fixed_acidity",
    "volatile_acidity",
    "citric_acid",
    "residual_sugar",
    "chlorides",
    "free_sulfur_dioxide",
    "total_sulfur_dioxide",
    "density",
    "ph",
    "sulphates",
    "alcohol",
]

# Reguły jakości danych: nazwa -> wyrażenie SQL, które musi być PRAWDZIWE dla poprawnego wiersza.
QUALITY_RULES = {
    "quality_in_range": "quality BETWEEN 0 AND 10",
    "ph_in_range": "ph BETWEEN 0 AND 14",
    "alcohol_in_range": "alcohol > 0 AND alcohol < 25",
    "density_positive": "density > 0",
    "known_wine_type": "wine_type IN ('red', 'white')",
    "residual_sugar_non_negative": "residual_sugar >= 0",
}

GOOD_WINE_THRESHOLD = 7


# --- bronze ---------------------------------------------------------------


def clean_column_name(name: str) -> str:
    """'fixed acidity' -> 'fixed_acidity', 'pH' -> 'ph'. Delta nie lubi spacji w nazwach kolumn."""
    return re.sub(r"[^0-9a-z]+", "_", name.strip().strip('"').lower()).strip("_")


def normalize_column_names(df: DataFrame) -> DataFrame:
    return df.toDF(*[clean_column_name(c) for c in df.columns])


# --- silver ---------------------------------------------------------------


def cast_types(df: DataFrame) -> DataFrame:
    """Bronze trzyma surowe stringi; w silver dostajemy właściwe typy."""
    casts = {c: F.col(c).cast("double") for c in NUMERIC_COLUMNS}
    casts["quality"] = F.col("quality").cast("int")
    return df.withColumns(casts)


def deduplicate(df: DataFrame) -> DataFrame:
    """Zbiór UCI zawiera powtórzone pomiary – zostawiamy jeden egzemplarz."""
    return df.dropDuplicates(["wine_type", *NUMERIC_COLUMNS, "quality"])


def apply_quality_rules(df: DataFrame, rules: dict[str, str] = QUALITY_RULES) -> tuple[DataFrame, DataFrame]:
    """Zwraca (poprawne, kwarantanna). Kwarantanna ma kolumnę failed_rules z nazwami złamanych reguł.

    NULL w którejkolwiek kolumnie reguły traktujemy jak złamanie reguły.
    """
    checks = [
        F.when(~F.coalesce(F.expr(expr), F.lit(False)), F.lit(name)) for name, expr in rules.items()
    ]
    flagged = df.withColumn("failed_rules", F.array_compact(F.array(*checks)))
    valid = flagged.where(F.size("failed_rules") == 0).drop("failed_rules")
    quarantine = flagged.where(F.size("failed_rules") > 0)
    return valid, quarantine


def add_quality_label(df: DataFrame) -> DataFrame:
    return df.withColumn(
        "quality_label",
        F.when(F.col("quality") >= GOOD_WINE_THRESHOLD, "good")
        .when(F.col("quality") >= 5, "average")
        .otherwise("poor"),
    )


# --- gold -----------------------------------------------------------------


def alcohol_band(alcohol: Column) -> Column:
    return (
        F.when(alcohol < 10, "a: <10%")
        .when(alcohol < 11, "b: 10-11%")
        .when(alcohol < 12, "c: 11-12%")
        .when(alcohol < 13, "d: 12-13%")
        .otherwise("e: >=13%")
    )


def quality_by_type(wines: DataFrame) -> DataFrame:
    """Profil chemiczny win dla każdej oceny, osobno dla czerwonych i białych."""
    return (
        wines.groupBy("wine_type", "quality")
        .agg(
            F.count("*").alias("wines"),
            F.round(F.avg("alcohol"), 2).alias("avg_alcohol"),
            F.round(F.avg("residual_sugar"), 2).alias("avg_residual_sugar"),
            F.round(F.avg("volatile_acidity"), 3).alias("avg_volatile_acidity"),
        )
        .orderBy("wine_type", "quality")
    )


def quality_by_alcohol_band(wines: DataFrame) -> DataFrame:
    """Czy mocniejsze wino dostaje lepsze oceny? Średnia ocena i odsetek „dobrych” win w przedziałach alkoholu."""
    return (
        wines.withColumn("alcohol_band", alcohol_band(F.col("alcohol")))
        .groupBy("wine_type", "alcohol_band")
        .agg(
            F.count("*").alias("wines"),
            F.round(F.avg("quality"), 2).alias("avg_quality"),
            F.round(
                F.avg(F.when(F.col("quality") >= GOOD_WINE_THRESHOLD, 1).otherwise(0)), 3
            ).alias("share_good"),
        )
        .orderBy("wine_type", "alcohol_band")
    )
