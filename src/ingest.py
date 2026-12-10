"""
Load F1 race data from FastF1 into DuckDB (raw layer).

Usage (from the repo root, with the virtual environment active):
    python -m src.ingest --seasons 2025          # one season, to test
    python -m src.ingest                         # all seasons in config.SEASONS
    python -m src.ingest --seasons 2026 --force  # reload races already loaded

Design choices:
- Idempotent: races already marked 'ok' in ingest_log are skipped, so the
  script can be stopped and rerun at any time.
- One failed race never stops the run; it is logged and retried next run.
- FastF1 allows 500 requests/hour (~55 races). When the limit is hit, the
  script pauses for an hour and continues on its own.
- Raw tables are never edited. All cleaning happens later in the core layer.
"""
import argparse
import logging
import time
import warnings
from datetime import datetime

import duckdb
import fastf1
import pandas as pd
from fastf1.exceptions import RateLimitExceededError

from src.config import CACHE_DIR, DATA_DIR, DB_PATH, ROOT, SEASONS, SESSION

log = logging.getLogger("ingest")

# FastF1 allows 500 requests per hour; each race needs about 9.
RATE_LIMIT_WAIT_S = 61 * 60
MAX_WAITS = 6

RAW_TABLES = ["raw_events", "raw_laps", "raw_weather", "raw_track_status", "raw_results"]


# ---------- small helpers ----------

def col(df: pd.DataFrame, name: str) -> pd.Series:
    """Return a column, or an all-missing column if FastF1 didn't provide it."""
    if name in df.columns:
        return df[name]
    return pd.Series(pd.NA, index=df.index)


def secs(s: pd.Series) -> pd.Series:
    """Timedelta -> float seconds (NaT becomes NaN)."""
    return pd.to_timedelta(s, errors="coerce").dt.total_seconds()


def as_int(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce").round().astype("Int64")


def as_float(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce").astype("float64")


def as_bool(s: pd.Series) -> pd.Series:
    return s.astype("boolean")


def as_str(s: pd.Series) -> pd.Series:
    return s.astype("string")


def with_keys(df: pd.DataFrame, season: int, rnd: int) -> pd.DataFrame:
    df.insert(0, "round", rnd)
    df.insert(0, "season", season)
    return df


# ---------- turn FastF1 objects into tidy DataFrames ----------

def build_laps(laps: pd.DataFrame, season: int, rnd: int) -> pd.DataFrame:
    out = pd.DataFrame({
        "driver": as_str(col(laps, "Driver")),
        "driver_number": as_str(col(laps, "DriverNumber")),
        "team": as_str(col(laps, "Team")),
        "lap_number": as_int(col(laps, "LapNumber")),
        "lap_time_s": secs(col(laps, "LapTime")),
        "stint": as_int(col(laps, "Stint")),
        "compound": as_str(col(laps, "Compound")),
        "tyre_life": as_float(col(laps, "TyreLife")),
        "fresh_tyre": as_bool(col(laps, "FreshTyre")),
        "pit_in_time_s": secs(col(laps, "PitInTime")),
        "pit_out_time_s": secs(col(laps, "PitOutTime")),
        "sector1_s": secs(col(laps, "Sector1Time")),
        "sector2_s": secs(col(laps, "Sector2Time")),
        "sector3_s": secs(col(laps, "Sector3Time")),
        "lap_start_time_s": secs(col(laps, "LapStartTime")),
        "lap_end_time_s": secs(col(laps, "Time")),
        "track_status": as_str(col(laps, "TrackStatus")),
        "position": as_float(col(laps, "Position")),
        "deleted": as_bool(col(laps, "Deleted")),
        "deleted_reason": as_str(col(laps, "DeletedReason")),
        "is_accurate": as_bool(col(laps, "IsAccurate")),
        "fastf1_generated": as_bool(col(laps, "FastF1Generated")),
    })
    return with_keys(out, season, rnd)


def build_weather(w: pd.DataFrame, season: int, rnd: int) -> pd.DataFrame:
    out = pd.DataFrame({
        "time_s": secs(col(w, "Time")),
        "air_temp": as_float(col(w, "AirTemp")),
        "track_temp": as_float(col(w, "TrackTemp")),
        "humidity": as_float(col(w, "Humidity")),
        "pressure": as_float(col(w, "Pressure")),
        "rainfall": as_bool(col(w, "Rainfall")),
        "wind_speed": as_float(col(w, "WindSpeed")),
        "wind_direction": as_float(col(w, "WindDirection")),
    })
    return with_keys(out, season, rnd)


def build_track_status(ts: pd.DataFrame, season: int, rnd: int) -> pd.DataFrame:
    out = pd.DataFrame({
        "time_s": secs(col(ts, "Time")),
        "status": as_str(col(ts, "Status")),
        "message": as_str(col(ts, "Message")),
    })
    return with_keys(out, season, rnd)


def build_results(r: pd.DataFrame, season: int, rnd: int) -> pd.DataFrame:
    out = pd.DataFrame({
        "driver": as_str(col(r, "Abbreviation")),
        "driver_number": as_str(col(r, "DriverNumber")),
        "team": as_str(col(r, "TeamName")),
        "grid_position": as_float(col(r, "GridPosition")),
        "position": as_float(col(r, "Position")),
        "classified_position": as_str(col(r, "ClassifiedPosition")),
        "status": as_str(col(r, "Status")),
        "points": as_float(col(r, "Points")),
    })
    return with_keys(out, season, rnd)


def build_event(ev: pd.Series, season: int) -> pd.DataFrame:
    return pd.DataFrame([{
        "season": season,
        "round": int(ev["RoundNumber"]),
        "event_name": ev["EventName"],
        "country": ev["Country"],
        "location": ev["Location"],
        "event_date": pd.Timestamp(ev["EventDate"]).date(),
        "event_format": ev["EventFormat"],
    }])


# ---------- database ----------

def connect() -> duckdb.DuckDBPyConnection:
    DATA_DIR.mkdir(exist_ok=True)
    con = duckdb.connect(str(DB_PATH))
    con.execute((ROOT / "sql" / "raw_schema.sql").read_text(encoding="utf-8"))
    return con


def already_loaded(con, season: int, rnd: int) -> bool:
    rows = con.execute(
        "SELECT count(*) FROM ingest_log WHERE season = ? AND round = ? AND status = 'ok'",
        [season, rnd],
    ).fetchall()
    return rows[0][0] > 0


def write_race(con, season: int, rnd: int, frames: dict[str, pd.DataFrame]) -> None:
    """Replace one race's rows in every raw table, all-or-nothing."""
    con.execute("BEGIN")
    try:
        for table in RAW_TABLES:
            con.execute(f"DELETE FROM {table} WHERE season = ? AND round = ?", [season, rnd])
        for table, df in frames.items():
            if df.empty:
                continue
            con.register("incoming", df)
            con.execute(f"INSERT INTO {table} BY NAME SELECT * FROM incoming")
            con.unregister("incoming")
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def log_result(con, season: int, rnd: int, status: str, message: str = "") -> None:
    con.execute("DELETE FROM ingest_log WHERE season = ? AND round = ?", [season, rnd])
    con.execute(
        "INSERT INTO ingest_log VALUES (?, ?, ?, ?, ?)",
        [season, rnd, status, message[:500], datetime.now()],
    )


# ---------- main loop ----------

def completed_races(season: int) -> pd.DataFrame:
    """Season schedule, limited to races that have already happened."""
    sched = fastf1.get_event_schedule(season, include_testing=False)
    now_utc = pd.Timestamp.now(tz="UTC").tz_localize(None)
    # The Grand Prix is always the last session (Session5) of the weekend.
    race_time = pd.to_datetime(sched["Session5DateUtc"])
    return sched[race_time < now_utc - pd.Timedelta(hours=6)]


def ingest_race(con, season: int, ev: pd.Series) -> int:
    rnd = int(ev["RoundNumber"])
    session = fastf1.get_session(season, rnd, SESSION)
    session.load(laps=True, telemetry=False, weather=True, messages=True)

    frames = {
        "raw_events": build_event(ev, season),
        "raw_laps": build_laps(session.laps, season, rnd),
        "raw_weather": build_weather(session.weather_data, season, rnd),
        "raw_track_status": build_track_status(session.track_status, season, rnd),
        "raw_results": build_results(session.results, season, rnd),
    }
    if frames["raw_laps"].empty:
        raise ValueError("no laps returned")
    write_race(con, season, rnd, frames)
    return len(frames["raw_laps"])


def wait_for_rate_limit(waits: int) -> None:
    if waits >= MAX_WAITS:
        raise SystemExit("Hit the rate limit too many times; rerun later to continue.")
    resume = datetime.fromtimestamp(time.time() + RATE_LIMIT_WAIT_S).strftime("%H:%M")
    log.info(f"FastF1 rate limit reached (500 requests/hour). Pausing until ~{resume}, then continuing.")
    time.sleep(RATE_LIMIT_WAIT_S)


def main() -> None:
    parser = argparse.ArgumentParser(description="Load F1 race data into DuckDB.")
    parser.add_argument("--seasons", type=int, nargs="+", default=SEASONS)
    parser.add_argument("--force", action="store_true", help="reload races already loaded")
    args = parser.parse_args()

    # Show our own progress lines; keep FastF1's chatter to warnings only.
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")
    log.setLevel(logging.INFO)
    fastf1.set_log_level("WARNING")
    logging.getLogger("fastf1").setLevel(logging.WARNING)
    warnings.filterwarnings("ignore", message=".*enable_cache.*", category=FutureWarning)

    CACHE_DIR.mkdir(exist_ok=True)
    fastf1.Cache.enable_cache(str(CACHE_DIR))

    con = connect()
    loaded, skipped, failed, waits = 0, 0, 0, 0

    for season in args.seasons:
        while True:
            try:
                races = completed_races(season)
                break
            except RateLimitExceededError:
                wait_for_rate_limit(waits)
                waits += 1

        for _, ev in races.iterrows():
            rnd, name = int(ev["RoundNumber"]), ev["EventName"]
            if not args.force and already_loaded(con, season, rnd):
                skipped += 1
                continue
            while True:
                try:
                    n = ingest_race(con, season, ev)
                    log_result(con, season, rnd, "ok")
                    loaded += 1
                    log.info(f"{season} R{rnd:02d} {name}: {n} laps")
                    break
                except RateLimitExceededError:
                    # Not the race's fault: wait for the hourly limit to reset, then retry it.
                    wait_for_rate_limit(waits)
                    waits += 1
                except Exception as e:  # keep going; one bad race shouldn't stop the run
                    log_result(con, season, rnd, "failed", repr(e))
                    failed += 1
                    log.warning(f"{season} R{rnd:02d} {name}: FAILED ({e})")
                    break

    log.info(f"Done. loaded={loaded} skipped={skipped} failed={failed}")
    if failed:
        log.info("Rerun the same command to retry failed races.")
    con.close()


if __name__ == "__main__":
    main()
