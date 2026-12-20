-- Three breakdowns of the subset (see subset.sql), stacked into one long table:
--   project   number of samples per project
--   response  number of subjects per response (yes = responder, no = non-responder)
--   sex       number of subjects per sex
--
-- Responses and sexes count distinct subjects, not samples, because they describe
-- people. At one timepoint a subject usually has one sample, but counting subjects
-- keeps the numbers right if a subject ever has two.
-- A missing response or sex is shown as 'unknown' rather than dropped, so the
-- breakdown always adds up to the whole subset.
-- Groups with no samples don't appear: GROUP BY only sees rows that exist.

SELECT 'project' AS breakdown, project_id AS category,
       COUNT(*) AS count, 'samples' AS unit
FROM subset
GROUP BY project_id

UNION ALL

SELECT 'response', COALESCE(response, 'unknown'),
       COUNT(DISTINCT subject_id), 'subjects'
FROM subset
GROUP BY COALESCE(response, 'unknown')

UNION ALL

SELECT 'sex', COALESCE(sex, 'unknown'),
       COUNT(DISTINCT subject_id), 'subjects'
FROM subset
GROUP BY COALESCE(sex, 'unknown');
