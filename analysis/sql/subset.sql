-- The samples of one cohort (condition + treatment + sample type) at one timepoint,
-- with the subject fields Part 4 counts by.
--
-- This is the body of a `subset` CTE, not a statement on its own: analysis/subsets.py
-- puts it inside WITH subset AS (...) in front of subset_samples.sql and
-- subset_counts.sql, so the filter is written once and both queries describe the
-- same samples. That's also why it has no trailing semicolon.

SELECT
    sa.sample_id                  AS sample_id,
    su.subject_id                 AS subject_id,
    su.project_id                 AS project_id,
    su.response                   AS response,
    su.sex                        AS sex
FROM samples  AS sa
JOIN subjects AS su ON su.subject_id = sa.subject_id
WHERE su.condition                  = :condition
  AND su.treatment                  = :treatment
  AND sa.sample_type                = :sample_type
  AND sa.time_from_treatment_start  = :day
