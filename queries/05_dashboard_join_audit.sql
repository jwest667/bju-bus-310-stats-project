-- Report row counts after each left join used by the static dashboard export.
WITH source AS (
    SELECT trip_id, pickup_location_id, dropoff_location_id
    FROM trips
),
pickup_join AS (
    SELECT s.trip_id, s.dropoff_location_id, pu.zone_type AS pu_zone_type
    FROM source AS s
    LEFT JOIN locations AS pu ON pu.location_id = s.pickup_location_id
),
dropoff_join AS (
    SELECT p.trip_id, p.pu_zone_type, do_loc.zone_type AS do_zone_type
    FROM pickup_join AS p
    LEFT JOIN locations AS do_loc ON do_loc.location_id = p.dropoff_location_id
),
cancellation_join AS (
    SELECT d.trip_id, d.pu_zone_type, d.do_zone_type, c.trip_id AS cancellation_trip_id
    FROM dropoff_join AS d
    LEFT JOIN cancellations AS c ON c.trip_id = d.trip_id
),
payment_join AS (
    SELECT c.trip_id, c.pu_zone_type, c.do_zone_type, c.cancellation_trip_id,
           p.trip_id AS payment_trip_id
    FROM cancellation_join AS c
    LEFT JOIN payments AS p ON p.trip_id = c.trip_id
)
SELECT 'Source trips' AS stage, COUNT(*) AS row_count,
       COUNT(DISTINCT trip_id) AS unique_trip_ids, 0 AS stage_order
FROM source
UNION ALL
SELECT 'Pickup locations', COUNT(*), COUNT(DISTINCT trip_id), 1
FROM pickup_join
UNION ALL
SELECT 'Dropoff locations', COUNT(*), COUNT(DISTINCT trip_id), 2
FROM dropoff_join
UNION ALL
SELECT 'Cancellations', COUNT(*), COUNT(DISTINCT trip_id), 3
FROM cancellation_join
UNION ALL
SELECT 'Payments', COUNT(*), COUNT(DISTINCT trip_id), 4
FROM payment_join
ORDER BY stage_order;
