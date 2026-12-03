-- Independent SQL verification for the three core poster metrics.
WITH base AS (
    SELECT t.*, pu.zone_type AS pu_zone_type
    FROM trips AS t
    LEFT JOIN locations AS pu ON pu.location_id = t.pickup_location_id
)
SELECT
    (SELECT AVG(total_fare)
     FROM base
     WHERE status = 'completed' AND pu_zone_type = 'airport') AS airport_mean_fare,
    (SELECT AVG(total_fare / distance_km)
     FROM base
     WHERE status = 'completed' AND pu_zone_type = 'airport') AS airport_fare_per_km,
    (SELECT 100.0 * AVG(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END)
     FROM base
     WHERE pu_zone_type = 'airport') AS airport_cancellation_rate_pct;
