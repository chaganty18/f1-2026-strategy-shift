-- mart_race_status
-- One row per lap of every dry race (the races in mart_clean_laps), with the race neutralisation status.
-- Status comes from the race leader's lap (position 1), because the leader's lap is the race lap;
-- lapped cars reach "lap N" later, so their flags would land on the wrong lap.
-- If no leader row exists for a lap, all cars' statuses for that lap are used instead.
--
-- track_status codes: 1 green, 2 yellow, 4 Safety Car, 5 red flag, 6 VSC deployed, 7 VSC ending.

CREATE OR REPLACE VIEW mart_race_status AS

WITH

dry_races AS (
    SELECT DISTINCT season, round, circuit, race_laps
    FROM mart_clean_laps
),

lap_status AS (
    SELECT l.season, l.round, l.lap_number,
           MAX(CASE WHEN l.position = 1 THEN l.track_status END) AS leader_status,
           STRING_AGG(l.track_status, '')                        AS all_status
    FROM raw_laps l
    JOIN dry_races d USING (season, round)
    WHERE l.lap_number IS NOT NULL
    GROUP BY l.season, l.round, l.lap_number
),

flags AS (
    SELECT season, round, lap_number,
           COALESCE(leader_status, all_status, '')               AS status_used
    FROM lap_status
),

typed AS (
    SELECT season, round, lap_number, status_used,
           regexp_matches(status_used, '4')                      AS sc,
           regexp_matches(status_used, '[67]')
               AND NOT regexp_matches(status_used, '4')          AS vsc,
           regexp_matches(status_used, '5')                      AS red_flag
    FROM flags
)

SELECT
    t.season,
    t.round,
    d.circuit,
    d.race_laps,
    t.lap_number,
    t.status_used,
    t.sc,
    t.vsc,
    t.red_flag,
    -- a new deployment = flag active on this lap but not on the previous lap
    t.sc  AND NOT COALESCE(LAG(t.sc)  OVER w, FALSE)             AS sc_start,
    t.vsc AND NOT COALESCE(LAG(t.vsc) OVER w, FALSE)             AS vsc_start
FROM typed t
JOIN dry_races d USING (season, round)
WINDOW w AS (PARTITION BY t.season, t.round ORDER BY t.lap_number);
