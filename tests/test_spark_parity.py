"""Spark runs of the SQL models and the Databricks notebooks, compared with DuckDB.

Skipped unless pyspark (the ``spark`` extra) and a Java runtime are available.
"""

import shutil

import numpy as np
import pandas as pd
import pytest

from pipeline import run
from pipeline.spark_local import build_with_spark, local_session, run_databricks_notebooks
from supply_chain.raw import raw_tables

MART_KEYS = {
    "mart_supplier_lead_times": ["supplier_id"],
    "mart_monthly_lead_times": ["supplier_id", "order_month"],
    "mart_bullwhip_variance": ["tier_level"],
    "mart_tier_inventory": ["tier_level", "period"],
    "mart_backlog_ratios": ["fiscal_year"],
}


pyspark = pytest.importorskip("pyspark", reason="install the spark extra to run Spark parity tests")
if shutil.which("java") is None:
    pytest.skip("Java is not installed", allow_module_level=True)


@pytest.fixture(scope="module")
def spark(tmp_path_factory):
    session = local_session(tmp_path_factory.mktemp("warehouse"))
    session.sparkContext.setLogLevel("ERROR")
    yield session
    session.stop()


@pytest.fixture(scope="module")
def duckdb_marts():
    con = run.connect()
    run.build(con, raw_tables(seed=42))
    marts = {name: con.execute(f"SELECT * FROM {name}").df() for name in MART_KEYS}
    con.close()
    return marts


def assert_same(name, duck, spark_frame):
    keys = MART_KEYS[name]
    assert sorted(duck.columns) == sorted(spark_frame.columns), name
    assert len(duck) == len(spark_frame), name
    duck = duck.sort_values(keys).reset_index(drop=True)
    spark_frame = spark_frame[duck.columns].sort_values(keys).reset_index(drop=True)
    for column in duck.columns:
        left, right = duck[column], spark_frame[column]
        if pd.api.types.is_numeric_dtype(left) and not pd.api.types.is_bool_dtype(left):
            np.testing.assert_allclose(
                left.astype(float),
                right.astype(float),
                rtol=1e-9,
                atol=1e-9,
                equal_nan=True,
                err_msg=f"{name}.{column}",
            )
        else:
            assert left.astype(str).tolist() == right.astype(str).tolist(), f"{name}.{column}"


def test_sql_files_on_spark_match_duckdb(spark, duckdb_marts):
    build_with_spark(spark, raw_tables(seed=42))
    for name in MART_KEYS:
        assert_same(name, duckdb_marts[name], spark.table(name).toPandas())


def test_tiny_inputs_on_spark_match_duckdb(spark, tiny_raw):
    con = run.connect()
    run.build(con, tiny_raw)
    build_with_spark(spark, tiny_raw)
    for name in MART_KEYS:
        assert_same(name, con.execute(f"SELECT * FROM {name}").df(), spark.table(name).toPandas())
    con.close()


def test_databricks_notebooks_match_duckdb(spark, duckdb_marts):
    session = run_databricks_notebooks(spark, schema="supply_chain_test")
    for name in MART_KEYS:
        assert_same(name, duckdb_marts[name], session.table(f"supply_chain_test.{name}").toPandas())
