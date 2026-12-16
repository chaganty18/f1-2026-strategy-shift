"""
Load seed files and create (or refresh) every view in sql/marts/ inside data/f1.duckdb.

Usage (repo root, venv active):
    python -m src.build_marts

Seeds: each CSV in sql/seeds/ becomes a table named seed_<file name>.
Marts: each .sql file in sql/marts/ creates a view of the same name.
"""
import duckdb

from src.config import DB_PATH, ROOT

SEEDS_DIR = ROOT / "sql" / "seeds"
MARTS_DIR = ROOT / "sql" / "marts"


def main() -> None:
    con = duckdb.connect(str(DB_PATH))

    for path in sorted(SEEDS_DIR.glob("*.csv")):
        table = f"seed_{path.stem}"
        con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM read_csv(?, header = true)",
                    [str(path)])
        rows = con.execute(f"SELECT COUNT(*) FROM {table}").fetchall()[0][0]
        print(f"loaded {table}: {rows:,} rows")

    for path in sorted(MARTS_DIR.glob("*.sql")):
        con.execute(path.read_text(encoding="utf-8"))
        name = path.stem
        rows = con.execute(f"SELECT COUNT(*) FROM {name}").fetchall()[0][0]
        print(f"built {name}: {rows:,} rows")

    con.close()


if __name__ == "__main__":
    main()
