import pytest
from pyspark.sql import Row

from wine_pipeline.transformations import (
    NUMERIC_COLUMNS,
    add_quality_label,
    apply_quality_rules,
    cast_types,
    clean_column_name,
    deduplicate,
    normalize_column_names,
    quality_by_alcohol_band,
    quality_by_type,
)


def wine(wine_type="red", quality=6, alcohol=10.5, ph=3.3, density=0.997, **overrides):
    """Jeden wiersz w postaci „silver” – wszystkie kolumny liczbowe wypełnione sensownymi wartościami."""
    values = {c: 1.0 for c in NUMERIC_COLUMNS}
    values.update(alcohol=alcohol, ph=ph, density=density, **overrides)
    return Row(wine_type=wine_type, quality=quality, **values)


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("fixed acidity", "fixed_acidity"),
        ('"free sulfur dioxide"', "free_sulfur_dioxide"),
        ("pH", "ph"),
        ("quality", "quality"),
    ],
)
def test_clean_column_name(raw, expected):
    assert clean_column_name(raw) == expected


def test_normalize_column_names_on_raw_csv_header(spark):
    raw = spark.createDataFrame([("7.4", "3.51", "5")], ["fixed acidity", "pH", "quality"])

    assert normalize_column_names(raw).columns == ["fixed_acidity", "ph", "quality"]


def test_cast_types_turns_strings_into_numbers(spark):
    raw_values = {c: "1.5" for c in NUMERIC_COLUMNS} | {"ph": "3.51", "alcohol": "9.4", "quality": "5"}
    df = spark.createDataFrame([Row(**raw_values)])

    row = cast_types(df).first()

    assert row.ph == pytest.approx(3.51)
    assert row.alcohol == pytest.approx(9.4)
    assert row.quality == 5
    assert dict(cast_types(df).dtypes)["quality"] == "int"


def test_deduplicate_removes_repeated_measurements(spark):
    df = spark.createDataFrame([wine(), wine(), wine(wine_type="white")])

    assert deduplicate(df).count() == 2


def test_quality_rules_send_bad_rows_to_quarantine(spark):
    df = spark.createDataFrame(
        [
            wine(),                       # poprawne
            wine(ph=15.0),                # pH poza skalą
            wine(quality=11),             # ocena poza skalą 0-10
            wine(alcohol=0.0, ph=-1.0),   # dwie reguły naraz
            wine(wine_type="rose"),       # nieznany typ
        ]
    )

    valid, quarantine = apply_quality_rules(df)

    assert valid.count() == 1
    failed = sorted(tuple(sorted(r.failed_rules)) for r in quarantine.collect())
    assert failed == [
        ("alcohol_in_range", "ph_in_range"),
        ("known_wine_type",),
        ("ph_in_range",),
        ("quality_in_range",),
    ]


def test_null_values_are_treated_as_rule_violations(spark):
    df = spark.createDataFrame([wine(ph=None)], schema=spark.createDataFrame([wine()]).schema)

    valid, quarantine = apply_quality_rules(df)

    assert valid.count() == 0
    assert quarantine.first().failed_rules == ["ph_in_range"]


def test_quality_label(spark):
    df = spark.createDataFrame([wine(quality=q) for q in (3, 5, 7)])

    labels = [r.quality_label for r in add_quality_label(df).orderBy("quality").collect()]

    assert labels == ["poor", "average", "good"]


def test_quality_by_type_aggregates(spark):
    df = spark.createDataFrame(
        [wine(quality=6, alcohol=10.0), wine(quality=6, alcohol=12.0), wine(wine_type="white", quality=5)]
    )

    rows = {(r.wine_type, r.quality): r for r in quality_by_type(df).collect()}

    assert rows[("red", 6)].wines == 2
    assert rows[("red", 6)].avg_alcohol == 11.0
    assert rows[("white", 5)].wines == 1


def test_alcohol_bands_share_of_good_wines(spark):
    df = spark.createDataFrame(
        [
            wine(alcohol=9.5, quality=5),
            wine(alcohol=13.2, quality=8),
            wine(alcohol=13.5, quality=6),
        ]
    )

    rows = {r.alcohol_band: r for r in quality_by_alcohol_band(df).collect()}

    assert rows["a: <10%"].share_good == 0.0
    assert rows["e: >=13%"].wines == 2
    assert rows["e: >=13%"].share_good == 0.5
    assert rows["e: >=13%"].avg_quality == 7.0


def test_negative_residual_sugar_goes_to_quarantine(spark):
    df = spark.createDataFrame([wine(), wine(residual_sugar=-1.0)])

    valid, quarantine = apply_quality_rules(df)

    assert valid.count() == 1
    assert quarantine.first().failed_rules == ["residual_sugar_non_negative"]
