-- Part 2: the relative frequency table, one row per (sample, population).
-- Row order is set in analysis/frequencies.py, which knows the CSV column order.

SELECT sample, total_count, population, count, percentage
FROM population_frequencies;
