-- Canonical base analytic join used by the Python pipeline.
SELECT
    t.trip_id,
    t.requested_at,
    t.status,
    t.distance_km,
    t.duration_mins,
    t.surge_multiplier,
    t.total_fare,
    pu.zone_type AS pu_zone_type,
    pu.city AS pu_city,
    do_loc.zone_type AS do_zone_type,
    do_loc.city AS do_city,
    c.cancelled_by,
    c.reason AS cancellation_reason,
    p.amount AS paid_amount,
    p.status AS payment_status
FROM trips AS t
LEFT JOIN locations AS pu ON pu.location_id = t.pickup_location_id
LEFT JOIN locations AS do_loc ON do_loc.location_id = t.dropoff_location_id
LEFT JOIN cancellations AS c ON c.trip_id = t.trip_id
LEFT JOIN payments AS p ON p.trip_id = t.trip_id;
