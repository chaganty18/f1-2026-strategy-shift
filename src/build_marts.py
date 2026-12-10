"""
Create (or refresh) every view in sql/marts/ inside data/f1.duckdb.

Usage (repo root, venv active, notebook connection closed):
    python -m src.build_marts
"""
import duckdb

from src.config import DB_PATH, ROOT

MARTS_DIR = ROOT / "sql" / "marts"


def main() -> None:
    con = duckdb.connect(str(DB_PATH))
    for path in sorted(MARTS_DIR.glob("*.sql")):
        con.execute(path.read_text(encoding="utf-8"))
        name = path.stem
        rows = con.execute(f"SELECT COUNT(*) FROM {name}").fetchall()[0][0]
        print(f"built {name}: {rows:,} rows")
    con.close()


if __name__ == "__main__":
    main()
