-- One row per timetable event (arrival or departure): the unnested bronze data.
WITH u AS (
    SELECT sk_train, trainNumber AS train_number, departureDate AS departure_date,
           unnest(timeTableRows) AS r, generate_subscripts(timeTableRows, 1) AS seq
    FROM {{ ref('rata_trains') }}
    WHERE NOT coalesce(cancelled, false)
)
SELECT
    {{ dbt_utils.generate_surrogate_key(['sk_train', 'seq']) }} AS sk_timetable,
    sk_train, train_number, departure_date, seq,
    r.stationShortCode AS station_code,
    r."type" AS event_type,
    r.trainStopping AS is_stopping,
    nullif(r.commercialTrack, '') AS track,
    r.scheduledTime AS scheduled_at,
    r.actualTime AS actual_at,
    r.differenceInMinutes AS delay_min,
    json_extract_string(r.causes, '$[0].detailedCategoryCode') AS cause_code
FROM u
WHERE NOT coalesce(r.cancelled, false)
