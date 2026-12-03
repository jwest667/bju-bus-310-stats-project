-- Verify the canonical two-location join preserves all trips without fan-out.
SELECT
    COUNT(*) AS joined_rows,
    COUNT(DISTINCT t.trip_id) AS unique_trip_ids
FROM trips AS t
LEFT JOIN locations AS pu ON pu.location_id = t.pickup_location_id
LEFT JOIN locations AS do_loc ON do_loc.location_id = t.dropoff_location_id
LEFT JOIN cancellations AS c ON c.trip_id = t.trip_id
LEFT JOIN payments AS p ON p.trip_id = t.trip_id;
