-- Every combination of condition, treatment and sample type that has samples.
-- The dashboard builds its cohort dropdowns from these, so it never offers a
-- combination with no data (for example healthy subjects on miraclib).

SELECT DISTINCT su.condition, su.treatment, sa.sample_type
FROM samples  AS sa
JOIN subjects AS su ON su.subject_id = sa.subject_id
ORDER BY su.condition, su.treatment, sa.sample_type;
