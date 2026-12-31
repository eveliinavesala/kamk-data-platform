-- One row per train per departure date, nested timetable kept as is.
SELECT
    {{ dbt_utils.generate_surrogate_key(['trainNumber', 'departureDate']) }} AS sk_train,
    *
FROM read_json(
    '../data/lake/staging/rata/trains/*.json',
    format = 'array',
    maximum_object_size = 100000000,
    filename = true,
    columns = {
        trainNumber: 'INTEGER', departureDate: 'DATE', operatorShortCode: 'VARCHAR',
        trainType: 'VARCHAR', trainCategory: 'VARCHAR', cancelled: 'BOOLEAN',
        timeTableRows: 'STRUCT(stationShortCode VARCHAR, "type" VARCHAR, trainStopping BOOLEAN, cancelled BOOLEAN, commercialTrack VARCHAR, scheduledTime TIMESTAMPTZ, actualTime TIMESTAMPTZ, differenceInMinutes INTEGER, causes JSON)[]'
    }
)
