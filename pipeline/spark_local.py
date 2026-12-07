"""Run the SQL models and the Databricks notebooks on a local Spark session.

    python -m pipeline.spark_local

Needs the ``spark`` extra and a Java runtime. The notebooks in ``databricks/``
are executed cell by cell: Python cells with ``exec``, ``%sql`` cells through
``spark.sql`` and ``%md`` cells are skipped. Two things differ from a
Databricks cluster and are handled here: ``dbutils.widgets`` is replaced by a
small stub, and ``CREATE OR REPLACE TABLE`` (Delta) becomes ``DROP TABLE`` plus
``CREATE TABLE`` because the local catalog writes Parquet.
"""

import contextlib
import os
import re
import sys
import tempfile
from pathlib import Path

from pipeline.run import SQL_DIR, load_models
from supply_chain.raw import raw_tables

ROOT = Path(__file__).resolve().parents[1]
DATABRICKS_DIR = ROOT / "databricks"
NOTEBOOKS = ("01_raw.py", "02_staging.py", "03_marts.py")
CELL_SEPARATOR = "# COMMAND ----------"
HEADER = "# Databricks notebook source"
REPLACE_TABLE = re.compile(r"^\s*CREATE\s+OR\s+REPLACE\s+TABLE\s+(\w+)", re.IGNORECASE)


def local_session(warehouse_dir):
    from pyspark.sql import SparkSession

    return (
        SparkSession.builder.master("local[2]")
        .appName("supply-chain-local")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.warehouse.dir", str(warehouse_dir))
        .getOrCreate()
    )


def build_with_spark(spark, raw, sql_dir=SQL_DIR):
    """Run the same SQL files as the DuckDB pipeline, as temporary views."""
    for name, frame in raw.items():
        spark.createDataFrame(frame).createOrReplaceTempView(name)
    for model in load_models(sql_dir):
        spark.sql(model.sql).createOrReplaceTempView(model.name)


def split_cells(source):
    """Split a Databricks source-format notebook into ``(kind, body)`` pairs.

    ``kind`` is ``python``, ``sql`` or ``md``.
    """
    if not source.startswith(HEADER):
        raise ValueError("Not a Databricks source notebook")
    cells = []
    for chunk in source[len(HEADER) :].split(CELL_SEPARATOR):
        lines = chunk.strip("\n").splitlines()
        if not lines:
            continue
        if all(line.startswith("# MAGIC") for line in lines):
            body = [line[len("# MAGIC ") :] if line.startswith("# MAGIC ") else "" for line in lines]
            magic, rest = body[0].strip(), body[1:]
            cells.append((magic.lstrip("%"), "\n".join(rest)))
        else:
            cells.append(("python", "\n".join(lines)))
    return cells


def sql_statements(body):
    """Statements in a ``%sql`` cell. Full-line ``--`` comments are dropped first."""
    code = "\n".join(line for line in body.splitlines() if not line.strip().startswith("--"))
    return [statement.strip() for statement in code.split(";") if statement.strip()]


class _Widgets:
    def __init__(self, overrides):
        self._values = {}
        self._overrides = overrides

    def text(self, name, default_value, label=None):
        self._values[name] = self._overrides.get(name, default_value)

    def get(self, name):
        return self._values[name]


class LocalDbutils:
    def __init__(self, widgets=None):
        self.widgets = _Widgets(widgets or {})


def _run_sql(spark, statement):
    match = REPLACE_TABLE.match(statement)
    if match:
        spark.sql(f"DROP TABLE IF EXISTS {match.group(1)}")
        statement = REPLACE_TABLE.sub(lambda m: f"CREATE TABLE {m.group(1)}", statement, count=1)
    return spark.sql(statement)


@contextlib.contextmanager
def _working_directory(path):
    previous = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(previous)


def run_notebook(path, spark, widgets=None, show=False):
    """Execute one notebook. The working directory is the notebook's folder, as in a Databricks Git folder."""
    path = Path(path)
    namespace = {
        "__name__": "__main__",
        "spark": spark,
        "dbutils": LocalDbutils(widgets),
        "display": (lambda df: df.show(truncate=False)) if show else (lambda df: None),
    }
    with _working_directory(path.parent):
        for index, (kind, body) in enumerate(split_cells(path.read_text())):
            if kind == "python":
                exec(compile(body, f"{path.name} cell {index}", "exec"), namespace)
            elif kind == "sql":
                for statement in sql_statements(body):
                    result = _run_sql(spark, statement)
                    if show and statement.lstrip().upper().startswith("SELECT"):
                        result.show(truncate=False)
            elif kind != "md":
                raise ValueError(f"Unsupported cell type %{kind} in {path.name}")
    return namespace


def run_databricks_notebooks(spark, schema="supply_chain", show=False):
    """Run the notebooks in order in a new session and return that session.

    A separate session keeps temporary views created elsewhere from shadowing
    the notebook tables.
    """
    session = spark.newSession()
    for name in NOTEBOOKS:
        run_notebook(DATABRICKS_DIR / name, session, widgets={"schema": schema}, show=show)
    return session


def main():
    with tempfile.TemporaryDirectory() as warehouse:
        spark = local_session(warehouse)
        spark.sparkContext.setLogLevel("ERROR")
        build_with_spark(spark, raw_tables())
        print("SQL models on Spark:", ", ".join(model.name for model in load_models()))
        run_databricks_notebooks(spark, show=True)
        spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
