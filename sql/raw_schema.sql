-- Raw layer: data exactly as FastF1 returns it (times converted to seconds).
-- Never edited by hand. Cleaning happens in the core layer.

CREATE TABLE IF NOT EXISTS raw_events (
    season          INTEGER,
    round           INTEGER,
    event_name      VARCHAR,
    country         VARCHAR,
    location        VARCHAR,
    event_date      DATE,
    event_format    VARCHAR      -- 'conventional', 'sprint_qualifying', ...
);

CREATE TABLE IF NOT EXISTS raw_laps (
    season            INTEGER,
    round             INTEGER,
    driver            VARCHAR,   -- three-letter code, e.g. 'VER'
    driver_number     VARCHAR,
    team              VARCHAR,
    lap_number        INTEGER,
    lap_time_s        DOUBLE,    -- NULL when timing is missing
    stint             INTEGER,
    compound          VARCHAR,   -- SOFT / MEDIUM / HARD / INTERMEDIATE / WET
    tyre_life         DOUBLE,    -- laps on this set, including laps from earlier sessions
    fresh_tyre        BOOLEAN,
    pit_in_time_s     DOUBLE,    -- session time; set only on in-laps
    pit_out_time_s    DOUBLE,    -- session time; set only on out-laps
    sector1_s         DOUBLE,
    sector2_s         DOUBLE,
    sector3_s         DOUBLE,
    lap_start_time_s  DOUBLE,    -- session time at lap start
    lap_end_time_s    DOUBLE,    -- session time at lap end
    track_status      VARCHAR,   -- codes seen during the lap: 1 green, 2 yellow, 4 SC, 5 red, 6/7 VSC
    position          DOUBLE,
    deleted           BOOLEAN,
    deleted_reason    VARCHAR,
    is_accurate       BOOLEAN,   -- FastF1's own timing-quality flag
    fastf1_generated  BOOLEAN    -- lap was interpolated by FastF1, not timed
);

CREATE TABLE IF NOT EXISTS raw_weather (
    season          INTEGER,
    round           INTEGER,
    time_s          DOUBLE,
    air_temp        DOUBLE,
    track_temp      DOUBLE,
    humidity        DOUBLE,
    pressure        DOUBLE,
    rainfall        BOOLEAN,
    wind_speed      DOUBLE,
    wind_direction  DOUBLE
);

CREATE TABLE IF NOT EXISTS raw_track_status (
    season    INTEGER,
    round     INTEGER,
    time_s    DOUBLE,
    status    VARCHAR,
    message   VARCHAR
);

CREATE TABLE IF NOT EXISTS raw_results (
    season               INTEGER,
    round                INTEGER,
    driver               VARCHAR,
    driver_number        VARCHAR,
    team                 VARCHAR,
    grid_position        DOUBLE,
    position             DOUBLE,
    classified_position  VARCHAR,   -- 'R' retired, 'D' disqualified, etc.
    status               VARCHAR,
    points               DOUBLE
);

CREATE TABLE IF NOT EXISTS ingest_log (
    season     INTEGER,
    round      INTEGER,
    status     VARCHAR,   -- 'ok' or 'failed'
    message    VARCHAR,
    loaded_at  TIMESTAMP
);
