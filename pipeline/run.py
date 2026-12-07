"""Build the DuckDB warehouse: raw tables from the seeded generators, then the
staging and mart models in ``sql/``, then the data checks in ``sql/checks``.

    python -m pipeline.run
    python -m pipeline.run --database :memory: --export-dir data/marts
"""

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import duckdb

from supply_chain.raw import raw_tables

ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = ROOT / "sql"
LAYERS = ("staging", "marts")
DEFAULT_DATABASE = ROOT / "data" / "warehouse" / "supply_chain.duckdb"

# The models use Spark's two-argument datediff(end, start). DuckDB's datediff
# takes a unit first, so this session-scoped macro maps one onto the other.
DUCKDB_COMPAT = "CREATE OR REPLACE TEMP MACRO datediff(end_date, start_date) AS date_diff('day', start_date, end_date)"


@dataclass(frozen=True)
class Model:
    name: str
    layer: str
    sql: str


def _read(path):
    return path.read_text().strip().rstrip(";")


def load_models(sql_dir=SQL_DIR):
    """Staging models first, then marts, each layer in file-name order."""
    return [
        Model(path.stem, layer, _read(path))
        for layer in LAYERS
        for path in sorted((Path(sql_dir) / layer).glob("*.sql"))
    ]


def load_checks(sql_dir=SQL_DIR):
    """Queries that return the rows violating a rule; an empty result passes."""
    return [Model(path.stem, "checks", _read(path)) for path in sorted((Path(sql_dir) / "checks").glob("*.sql"))]


def connect(database=":memory:"):
    if database != ":memory:":
        Path(database).parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(database))
    con.execute(DUCKDB_COMPAT)
    return con


def build(con, raw, sql_dir=SQL_DIR):
    """Load raw frames, materialise every model as a table, return row counts."""
    counts = {}
    for name, frame in raw.items():
        con.register("incoming_frame", frame)
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM incoming_frame")
        con.unregister("incoming_frame")
        counts[name] = len(frame)
    for model in load_models(sql_dir):
        con.execute(f"CREATE OR REPLACE TABLE {model.name} AS\n{model.sql}")
        counts[model.name] = con.execute(f"SELECT COUNT(*) FROM {model.name}").fetchall()[0][0]
    return counts


def run_checks(con, sql_dir=SQL_DIR):
    """Return ``{check_name: failing_row_count}`` for every check."""
    return {check.name: len(con.execute(check.sql).fetchall()) for check in load_checks(sql_dir)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--database", default=str(DEFAULT_DATABASE), help="DuckDB file, or :memory:")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--export-dir", help="Also write every mart to CSV in this folder")
    args = parser.parse_args(argv)

    con = connect(args.database)
    counts = build(con, raw_tables(args.seed))
    for name, rows in counts.items():
        print(f"{name:<32} {rows:>6} rows")

    if args.export_dir:
        out = Path(args.export_dir)
        out.mkdir(parents=True, exist_ok=True)
        for model in load_models():
            if model.layer == "marts":
                con.execute(f"SELECT * FROM {model.name}").df().to_csv(out / f"{model.name}.csv", index=False)
        print(f"Marts written to {out}")

    results = run_checks(con)
    for name, failing in results.items():
        print(f"check {name:<40} {'ok' if failing == 0 else f'FAIL ({failing} rows)'}")
    con.close()
    return 1 if any(results.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
