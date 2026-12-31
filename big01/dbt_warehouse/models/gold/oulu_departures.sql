-- One big table: one row per departure from Oulu asema.
WITH station AS (
    SELECT stationShortCode AS code, stationName AS name FROM {{ ref('rata_stations') }}
),
anchors AS (
    SELECT code, CASE name WHEN 'Liminka' THEN 'south' WHEN 'Haukipudas' THEN 'north' ELSE 'east' END AS corridor
    FROM station WHERE name IN ('Liminka', 'Haukipudas', 'Muhos')
),
oulu AS (
    SELECT * FROM {{ ref('f_stop') }}
    WHERE station_code = (SELECT code FROM station WHERE name = 'Oulu asema')
),
route AS (
    SELECT o.sk_stop,
        arg_max(a.corridor, t.seq) FILTER (t.seq < o.visit_seq) AS from_dir,
        arg_min(a.corridor, t.seq) FILTER (t.seq > o.visit_seq + 1) AS to_dir
    FROM oulu o
    JOIN {{ ref('train_timetable') }} t USING (sk_train)
    JOIN anchors a ON a.code = t.station_code
    GROUP BY o.sk_stop
),
visits AS (
    SELECT o.*, d.train_type, d.train_category, d.operator,
        coalesce(r.from_dir, 'starts/local') AS from_dir,
        coalesce(r.to_dir, 'ends/local') AS to_dir
    FROM oulu o
    JOIN {{ ref('d_train') }} d USING (train_number)
    LEFT JOIN route r USING (sk_stop)
),
-- latest train from the opposite side, near the departure (real) or 2-3 h before it (placebo)
partner AS (
    SELECT a.sk_stop,
        max(b.arrival_lateness) FILTER (b.scheduled_arrival BETWEEN a.scheduled_departure - INTERVAL 20 MINUTE
            AND a.scheduled_departure + INTERVAL 5 MINUTE) AS real_late,
        max(b.arrival_lateness) FILTER (b.scheduled_arrival BETWEEN a.scheduled_departure - INTERVAL 180 MINUTE
            AND a.scheduled_departure - INTERVAL 120 MINUTE) AS placebo_late
    FROM visits a
    JOIN visits b
      ON b.sk_train <> a.sk_train
     AND b.from_dir = CASE a.to_dir WHEN 'south' THEN 'north' WHEN 'north' THEN 'south' END
     AND b.scheduled_arrival BETWEEN a.scheduled_departure - INTERVAL 180 MINUTE
                                 AND a.scheduled_departure + INTERVAL 5 MINUTE
    GROUP BY a.sk_stop
),
local AS (
    SELECT *, timezone('Europe/Helsinki', scheduled_departure) AS dep_local
    FROM visits
    WHERE scheduled_departure IS NOT NULL AND departure_lateness IS NOT NULL
)
SELECT
    v.sk_stop, v.train_number, v.train_type, v.train_category, v.operator,
    CASE
        WHEN v.train_category = 'Long-distance' AND 'south' IN (v.from_dir, v.to_dir) THEN 'main'
        WHEN v.train_category IN ('Long-distance', 'Commuter') THEN 'minor passenger'
        WHEN v.train_category = 'Cargo' AND v.is_stopping THEN 'cargo stopping'
        WHEN v.train_category = 'Cargo' THEN 'cargo passing'
        ELSE 'other'
    END AS train_group,
    v.from_dir, v.to_dir, v.from_dir || ' -> ' || v.to_dir AS direction, v.track,
    CAST(v.dep_local AS DATE) AS departure_day,
    CAST(date_trunc('week', v.dep_local) AS DATE) AS week_monday,
    hour(v.dep_local) AS departure_hour,
    strftime(v.dep_local, '%Y-%m-%d %H:%M:%S') AS scheduled_departure_local,
    v.arrival_lateness, v.departure_lateness,
    CASE WHEN v.scheduled_arrival IS NULL THEN v.departure_lateness
         ELSE v.departure_lateness - v.arrival_lateness END AS added_at_oulu,
    CASE WHEN p.real_late IS NULL THEN 'no train' WHEN p.real_late >= 5 THEN 'late' ELSE 'on time' END AS other_train,
    CASE WHEN p.placebo_late IS NULL THEN 'no train' WHEN p.placebo_late >= 5 THEN 'late' ELSE 'on time' END AS other_train_placebo,
    v.departure_cause_code AS cause_code,
    c.detailedCategoryName AS cause_name
FROM local v
LEFT JOIN partner p USING (sk_stop)
LEFT JOIN {{ ref('rata_causes') }} c ON c.detailedCategoryCode = v.departure_cause_code
