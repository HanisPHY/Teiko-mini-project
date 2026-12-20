-- Headline counts for the whole database: one row, four numbers.

SELECT
    (SELECT COUNT(*) FROM samples)                      AS samples,
    (SELECT COUNT(*) FROM subjects)                     AS subjects,
    (SELECT COUNT(DISTINCT project_id) FROM subjects)   AS projects,
    (SELECT COUNT(DISTINCT population) FROM cell_counts) AS populations;
