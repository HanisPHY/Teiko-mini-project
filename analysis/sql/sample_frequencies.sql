-- The Part 2 frequency table with each sample's subject and sample fields attached,
-- so the dashboard can filter and split it (by condition, treatment, day, ...).
-- Row order is set in analysis/frequencies.py, which knows the CSV column order.

SELECT
    f.sample                        AS sample,
    su.subject_id                   AS subject_id,
    su.project_id                   AS project_id,
    su.condition                    AS condition,
    su.treatment                    AS treatment,
    su.response                     AS response,
    su.sex                          AS sex,
    sa.sample_type                  AS sample_type,
    sa.time_from_treatment_start    AS day,
    f.total_count                   AS total_count,
    f.population                    AS population,
    f.count                         AS count,
    f.percentage                    AS percentage
FROM population_frequencies AS f
JOIN samples  AS sa ON sa.sample_id = f.sample
JOIN subjects AS su ON su.subject_id = sa.subject_id;
