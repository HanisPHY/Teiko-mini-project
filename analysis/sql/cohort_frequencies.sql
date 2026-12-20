-- Relative frequencies for one cohort (condition + treatment + sample type),
-- with each sample's subject, response and timepoint attached.
-- Subjects without a response (e.g. healthy controls) can't be compared, so they are left out.

SELECT
    su.subject_id                  AS subject_id,
    su.response                    AS response,
    sa.time_from_treatment_start   AS day,
    f.population                   AS population,
    f.percentage                   AS percentage
FROM population_frequencies AS f
JOIN samples  AS sa ON sa.sample_id = f.sample
JOIN subjects AS su ON su.subject_id = sa.subject_id
WHERE su.condition   = :condition
  AND su.treatment   = :treatment
  AND sa.sample_type = :sample_type
  AND su.response IS NOT NULL;
