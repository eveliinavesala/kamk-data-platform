-- One row per train visit to a station: arrival and departure side by side.
WITH t AS (
    SELECT *, CASE WHEN event_type = 'DEPARTURE' THEN seq - 1 ELSE seq END AS visit_seq
    FROM {{ ref('train_timetable') }}
)
SELECT
    {{ dbt_utils.generate_surrogate_key(['sk_train', 'station_code', 'visit_seq']) }} AS sk_stop,
    sk_train, train_number, departure_date, station_code, visit_seq,
    bool_or(is_stopping) AS is_stopping,
    max(track) AS track,
    max(scheduled_at) FILTER (event_type = 'ARRIVAL')   AS scheduled_arrival,
    max(actual_at)    FILTER (event_type = 'ARRIVAL')   AS actual_arrival,
    max(delay_min)    FILTER (event_type = 'ARRIVAL')   AS arrival_lateness,
    max(scheduled_at) FILTER (event_type = 'DEPARTURE') AS scheduled_departure,
    max(actual_at)    FILTER (event_type = 'DEPARTURE') AS actual_departure,
    max(delay_min)    FILTER (event_type = 'DEPARTURE') AS departure_lateness,
    max(cause_code)   FILTER (event_type = 'DEPARTURE') AS departure_cause_code
FROM t
GROUP BY sk_train, train_number, departure_date, station_code, visit_seq
