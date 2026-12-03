# Airport Trip Economics: Team Analytical Decision Log

## Business question and segment

**Business question:** Do airport pickup trips generate higher gross fares and lower unit revenue than non-airport pickup trips, and does pickup at an airport change cancellation risk?

- Completed-trip segment: `status = 'completed'`, `n = 16,827`.
- Cancellation segment: all trips, `n = 20,000`.
- Resolved-trip sensitivity: exclude `status = 'in_progress'`, `n = 19,793`.
- Primary treatment: pickup zone type is `airport`.
- Sensitivity treatment: either pickup or dropoff zone type is `airport`.

## Baseline reproduction

The required baseline is confirmed: 16,827 completed trips, mean fare $35.93, and sample SD $26.44.

## Cleaning and join audit

- Base join from trips to pickup and dropoff locations, then cancellations and payments, preserves 20,000 rows.
- Unique trip IDs remain 20,000; observed join fan-out is zero.
- The completed-trip filter drops 3,173 rows (20,000 to 16,827).
- The resolved-trip sensitivity filter drops 207 in-progress rows (20,000 to 19,793).
- `fare_per_km` is total fare divided by distance.
- `request_hour` is extracted from `requested_at`.
- `is_cancelled` equals 1 for cancelled trips and 0 otherwise.

## Anti-leakage decisions

Branches 4 and 5 use only pickup zone type, dropoff zone type, and request hour. Post-trip variables such as distance, duration, and surge multiplier are excluded.

## Branch decisions

### Branch 1: gross completed fare

Welch's independent-samples t-test is used because the two pickup groups have unequal sizes and the benchmark specifies Welch results.

- Airport mean: $51.6174
- Non-airport mean: $32.48
- Difference: +$19.14
- Welch t = 37.60; p = 5.35e-269

### Branch 2: unit revenue

Airport trips have lower mean fare per kilometer.

- Airport: $1.9751/km
- Non-airport: $2.33/km
- Difference: -$0.36/km
- Welch t = -18.05; p = 3.26e-71

The unit-rate gap is negative across all four cities. See `outputs/figures/city_breakdown.png`.

### Branch 3: cancellation risk

Pearson chi-squared testing is performed across the airport pickup indicator and cancelled status.

- All trips: airport 14.3416%, non-airport 14.94%; chi-squared = 0.8226, p = 0.3644
- Resolved trips: airport 14.47%, non-airport 15.10%; chi-squared = 0.8956, p = 0.3440

The evidence does not support a statistically significant airport cancellation-risk difference.

### Branch 4: completed-fare regression

The residential zone is the reference category for both pickup and dropoff zone types.

- Model 4A with numeric request hour: R-squared 0.209; 80/20 test R-squared 0.224; test RMSE $22.28.
- Model 4B with categorical request hour: R-squared 0.345; 80/20 test R-squared 0.350; test RMSE $20.39.
- Both models use `random_state=42`.

Categorical hours capture predictable rush-hour fare variation and explain substantially more training and test variation than numeric hour.

### Branch 5: cancellation logistic regression

All 20,000 trips are used for cancellation analysis, with `in_progress` coded as not cancelled.

- Numeric-hour model test AUC: 0.514.
- Categorical-hour model test AUC: 0.511.
- The split is 80/20 stratified with `random_state=42`.

The modest AUC and non-significant chi-squared evidence indicate weak operational predictability from booking-time zone and hour features alone.
