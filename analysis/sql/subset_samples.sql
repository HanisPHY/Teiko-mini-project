-- Every sample in the subset (see subset.sql), one row each.

SELECT sample_id, subject_id, project_id, response, sex
FROM subset
ORDER BY sample_id;
