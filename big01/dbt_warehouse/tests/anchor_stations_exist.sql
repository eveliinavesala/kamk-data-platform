-- Fails if any station used for direction detection is missing.
SELECT count(*) AS found
FROM {{ ref('rata_stations') }}
WHERE stationName IN ('Oulu asema', 'Liminka', 'Haukipudas', 'Muhos')
HAVING count(*) <> 4
