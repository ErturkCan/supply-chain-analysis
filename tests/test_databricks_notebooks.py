"""The Databricks notebooks must contain the same SQL as sql/. No Spark needed."""

import re

from pipeline import run
from pipeline.spark_local import DATABRICKS_DIR, NOTEBOOKS, split_cells, sql_statements


def normalise(sql):
    code = "\n".join(line for line in sql.splitlines() if not line.strip().startswith("--"))
    return " ".join(code.split())


def notebook_sql():
    """``{object_name: select_sql}`` for every CREATE statement in the notebooks."""
    found = {}
    pattern = re.compile(r"CREATE OR REPLACE (?:VIEW|TABLE) (\w+) AS\s+(.*)", re.DOTALL)
    for name in NOTEBOOKS:
        for kind, body in split_cells((DATABRICKS_DIR / name).read_text()):
            if kind != "sql":
                continue
            for statement in sql_statements(body):
                match = pattern.search(normalise(statement))
                if match:
                    found[match.group(1)] = match.group(2)
    return found


def test_notebooks_mirror_sql_files():
    in_notebooks = notebook_sql()
    models = run.load_models()
    assert set(in_notebooks) == {model.name for model in models}
    for model in models:
        assert in_notebooks[model.name] == normalise(model.sql), model.name
    marts = (DATABRICKS_DIR / "03_marts.py").read_text()
    for check in run.load_checks():
        assert check.sql in marts, check.name


def test_notebook_cells_parse():
    for name in NOTEBOOKS:
        cells = split_cells((DATABRICKS_DIR / name).read_text())
        assert cells[0][0] == "md"
        assert {kind for kind, _ in cells} <= {"md", "sql", "python"}
