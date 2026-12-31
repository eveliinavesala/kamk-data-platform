-- One row per train number, attributes from its latest run.
SELECT
    trainNumber AS train_number,
    arg_max(trainType, departureDate) AS train_type,
    arg_max(trainCategory, departureDate) AS train_category,
    arg_max(operatorShortCode, departureDate) AS operator
FROM {{ ref('rata_trains') }}
GROUP BY trainNumber
