-- One row per week, direction and train group.
SELECT
    week_monday, direction, train_group,
    count(DISTINCT departure_day) AS days_with_departures,
    count(*) AS departures,
    sum(greatest(departure_lateness, 0)) AS total_departure_lateness,
    median(departure_lateness) AS p50_departure_lateness,
    quantile_cont(departure_lateness, 0.9) AS p90_departure_lateness,
    sum(added_at_oulu) AS total_added_at_oulu,
    median(added_at_oulu) AS p50_added_at_oulu,
    quantile_cont(added_at_oulu, 0.9) AS p90_added_at_oulu
FROM {{ ref('oulu_departures') }}
GROUP BY week_monday, direction, train_group
