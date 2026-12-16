-- mart_clean_laps
-- One row per clean, green-flag racing lap on dry tyres.
-- Every rule below traces back to a finding in notebooks/01_data_exploration.ipynb.
-- Models, charts and the app read from this view, never from raw_laps directly.

CREATE OR REPLACE VIEW mart_clean_laps AS

WITH

-- Step 1: races excluded from modeling
excluded_races AS (
    -- Wet or mixed races: more than 5% of laps on INTERMEDIATE/WET tyres (Q2)
    SELECT season, round
    FROM raw_laps
    GROUP BY season, round
    HAVING 100.0 * COUNT(*) FILTER (WHERE compound IN ('INTERMEDIATE', 'WET')) / COUNT(*) > 5

    UNION

    -- Austria 2022: ~23% of laps have no compound; stint data unreliable (Q2)
    SELECT 2022 AS season, 11 AS round
),

-- Step 2: race length (used for fuel-load and race-progress features)
race_info AS (
    SELECT season, round, MAX(lap_number) AS race_laps
    FROM raw_laps
    GROUP BY season, round
),

-- Step 3: attach race info and compute look-back columns on ALL laps
--         (before filtering, so LAG sees the real previous lap)
laps AS (
    SELECT
        l.*,
        e.event_name,
        -- circuit = the physical track. Event names are not identifiers: in 2026 the Spanish GP
        -- moved to Madrid, Barcelona became the "Barcelona GP", and the "Bahrain GP" ran at Sepang.
        -- FastF1 location names also vary by year (Miami/Miami Gardens, Monaco/Monte Carlo,
        -- Yas Island/Yas Marina).
        CASE e.location
            WHEN 'Miami'       THEN 'Miami Gardens'
            WHEN 'Monte Carlo' THEN 'Monaco'
            WHEN 'Yas Island'  THEN 'Yas Marina'
            ELSE e.location
        END AS circuit,
        r.race_laps,
        -- previous lap's flag status for the same driver (Q4, Q7: restart laps are slow)
        LAG(l.track_status) OVER (
            PARTITION BY l.season, l.round, l.driver
            ORDER BY l.lap_number
        ) AS prev_track_status,
        -- lap number within the stint: 1 = first lap on this set in this race
        l.lap_number - MIN(l.lap_number) OVER (
            PARTITION BY l.season, l.round, l.driver, l.stint
        ) + 1 AS stint_lap
    FROM raw_laps l
    JOIN raw_events e USING (season, round)
    JOIN race_info  r USING (season, round)
    WHERE NOT EXISTS (
        SELECT 1 FROM excluded_races x
        WHERE x.season = l.season AND x.round = l.round
    )
),

-- Step 4: lap-level filters
filtered AS (
    SELECT *
    FROM laps
    WHERE compound IN ('SOFT', 'MEDIUM', 'HARD')                               -- Q2: dry tyres, known compound
      AND lap_time_s IS NOT NULL                                               -- Q3: timed laps only
      AND track_status = '1'                                                   -- Q4: pure green flag
      AND NOT regexp_matches(COALESCE(prev_track_status, '1'), '[4567]')       -- Q4/Q7: not first lap after SC/VSC/red
      AND pit_in_time_s  IS NULL                                               -- Q5/Q7: not an in-lap
      AND pit_out_time_s IS NULL                                               --        not an out-lap
      AND lap_number > 1                                                       -- Q7: no standing-start lap
      AND COALESCE(deleted, FALSE) = FALSE                                     -- Q8: no track-limits laps
      AND is_accurate                                                          -- Q8: FastF1 timing check
),

-- Step 5: stint median, for the outlier rule
with_median AS (
    SELECT
        *,
        MEDIAN(lap_time_s) OVER (PARTITION BY season, round, driver, stint) AS stint_median_s
    FROM filtered
),

-- Step 6: Pirelli compound nominations (sql/seeds/pirelli_compounds.csv; 2025-2026 only)
compounds AS (
    SELECT season, round, hard_c, medium_c, soft_c
    FROM seed_pirelli_compounds
)

-- Step 7: final columns + 107% outlier rule (traffic, mistakes)
SELECT
    season,
    round,
    event_name,
    circuit,
    driver,
    team,
    lap_number,
    lap_time_s,
    stint,
    stint_lap,
    compound,
    -- Pirelli C-number behind the SOFT/MEDIUM/HARD label (C1 hardest). NULL before 2025.
    -- Note: the 2025 range ran C1-C6, 2026 C1-C5 on new tyres; numbers are "similarly positioned",
    -- not identical rubber across years.
    CASE compound
        WHEN 'HARD'   THEN c.hard_c
        WHEN 'MEDIUM' THEN c.medium_c
        WHEN 'SOFT'   THEN c.soft_c
    END                                          AS c_number,
    tyre_life,                                                  -- Q9: true age of the set, use this for degradation
    fresh_tyre,
    position,
    race_laps,
    race_laps - lap_number                       AS laps_remaining,      -- fuel-load proxy
    ROUND(lap_number * 1.0 / race_laps, 4)       AS race_lap_fraction,   -- race progress / track evolution
    stint_median_s,
    (season = 2024 AND round = 8)                AS is_atypical_race    -- Q6: Monaco 2024, managed pace
FROM with_median m
LEFT JOIN compounds c USING (season, round)
WHERE lap_time_s <= 1.07 * stint_median_s;
