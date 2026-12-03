-- Baseline and completed-trip fare distribution.
SELECT
    COUNT(*) AS completed_trip_count,
    AVG(total_fare) AS mean_completed_fare,
    (COUNT(*) * SUM(total_fare * total_fare) - SUM(total_fare) * SUM(total_fare))
        / (COUNT(*) * (COUNT(*) - 1)) AS completed_fare_variance_sample
FROM trips
WHERE status = 'completed';
