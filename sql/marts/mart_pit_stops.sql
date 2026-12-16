-- mart_pit_stops
-- One row per pit stop: an in-lap followed by an out-lap for the same driver.
--
-- Two ways to measure the time a stop costs:
--   vs own pace : (in-lap + out-lap) - 2 x the driver's average clean lap within 5 laps of the stop.
--                 Best for green-flag stops (removes car speed, fuel and tyre effects).
--   vs field    : (in-lap + out-lap) - the median time of cars that did NOT pit on those same two laps.
--                 Needed under SC/VSC: every car is slow then, so comparing with normal racing pace
--                 would count the Safety Car's slowness as pit loss.
-- pit_loss_s uses "vs field" for SC/VSC stops and "vs own pace" otherwise.
-- Races excluded from mart_clean_laps (wet, Austria 2022) drop out automatically.

CREATE OR REPLACE VIEW mart_pit_stops AS

WITH

in_laps AS (
    SELECT season, round, driver, team,
           lap_number    AS in_lap,
           lap_time_s    AS in_lap_s,
           pit_in_time_s,
           track_status  AS in_status,
           compound      AS compound_before,
           tyre_life     AS tyre_age_at_stop
    FROM raw_laps
    WHERE pit_in_time_s IS NOT NULL
),

out_laps AS (
    SELECT season, round, driver,
           lap_number    AS out_lap,
           lap_time_s    AS out_lap_s,
           pit_out_time_s,
           track_status  AS out_status,
           compound      AS compound_after,
           fresh_tyre    AS fresh_after
    FROM raw_laps
    WHERE pit_out_time_s IS NOT NULL
),

-- a stop = an in-lap immediately followed by an out-lap
stops AS (
    SELECT i.*, o.out_lap, o.out_lap_s, o.pit_out_time_s, o.out_status,
           o.compound_after, o.fresh_after
    FROM in_laps i
    JOIN out_laps o
      ON  o.season = i.season AND o.round = i.round AND o.driver = i.driver
      AND o.out_lap = i.in_lap + 1
),

-- median lap time of cars that did not pit, per lap of each race
field AS (
    SELECT season, round, lap_number,
           MEDIAN(lap_time_s) AS field_lap_s,
           COUNT(*)           AS field_n
    FROM raw_laps
    WHERE pit_in_time_s IS NULL AND pit_out_time_s IS NULL AND lap_time_s IS NOT NULL
    GROUP BY season, round, lap_number
),

-- the driver's normal racing pace around the stop
reference AS (
    SELECT s.season, s.round, s.driver, s.in_lap,
           AVG(c.lap_time_s)   AS ref_lap_s,
           COUNT(c.lap_time_s) AS ref_laps,
           MIN(c.circuit)      AS circuit
    FROM stops s
    JOIN mart_clean_laps c
      ON  c.season = s.season AND c.round = s.round AND c.driver = s.driver
      AND c.lap_number BETWEEN s.in_lap - 5 AND s.out_lap + 5
    GROUP BY s.season, s.round, s.driver, s.in_lap
)

SELECT
    s.season,
    s.round,
    r.circuit,
    s.driver,
    s.team,
    s.in_lap,
    s.out_lap,
    s.compound_before,
    s.compound_after,
    s.fresh_after,
    s.tyre_age_at_stop,
    s.in_lap_s,
    s.out_lap_s,
    s.in_status,
    s.out_status,
    fi.field_n                                             AS field_n_in,    -- non-pitting cars on the in-lap
    fo.field_n                                             AS field_n_out,   -- and on the out-lap
    r.ref_lap_s,
    r.ref_laps,
    s.pit_out_time_s - s.pit_in_time_s                     AS pit_lane_s,   -- time from pit entry to pit exit
    s.in_lap_s + s.out_lap_s - 2 * r.ref_lap_s             AS loss_vs_own_pace_s,
    s.in_lap_s + s.out_lap_s - (fi.field_lap_s + fo.field_lap_s) AS loss_vs_field_s,
    CASE WHEN regexp_matches(COALESCE(s.in_status, '') || COALESCE(s.out_status, ''), '[467]')
         THEN s.in_lap_s + s.out_lap_s - (fi.field_lap_s + fo.field_lap_s)
         ELSE s.in_lap_s + s.out_lap_s - 2 * r.ref_lap_s
    END                                                    AS pit_loss_s,
    regexp_matches(COALESCE(s.in_status, '') || COALESCE(s.out_status, ''), '4')    AS under_sc,
    regexp_matches(COALESCE(s.in_status, '') || COALESCE(s.out_status, ''), '[67]') AS under_vsc,
    regexp_matches(COALESCE(s.in_status, '') || COALESCE(s.out_status, ''), '5')    AS red_flag   -- free tyre change
FROM stops s
JOIN reference r USING (season, round, driver, in_lap)
LEFT JOIN field fi ON fi.season = s.season AND fi.round = s.round AND fi.lap_number = s.in_lap
LEFT JOIN field fo ON fo.season = s.season AND fo.round = s.round AND fo.lap_number = s.out_lap
WHERE s.in_lap_s IS NOT NULL
  AND s.out_lap_s IS NOT NULL
  AND r.ref_laps >= 3;
