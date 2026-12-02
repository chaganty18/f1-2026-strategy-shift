"""Project-wide paths and settings. Import from here instead of hardcoding."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "data"     # git-ignored
CACHE_DIR = ROOT / "cache"   # FastF1 download cache, git-ignored
DB_PATH = DATA_DIR / "f1.duckdb"

# 2022-2025 = ground-effect era (training + within-era test)
# 2026      = new regulations (transfer test)
SEASONS = [2022, 2023, 2024, 2025, 2026]

SESSION = "R"  # main Grand Prix race only (no sprints in v1)
