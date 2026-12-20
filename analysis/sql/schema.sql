-- SQLite schema for the cell-count clinical trial data.
--
-- Normalized to the grain each fact lives at:
--   subjects     one row per patient (project, demographics, condition, treatment arm, response)
--   samples      one row per biological sample (sample type, timepoint)
--   cell_counts  one row per (sample, population): long format, so a new
--                population is a new row, not a schema change
--
-- Projects and cell populations are plain text columns, not lookup tables: neither
-- has attributes of its own, and the loader only writes populations from
-- analysis/config.py, so a lookup table would add a join without adding information.
--
-- analysis/db.py (create_schema) runs this file against a fresh database.
-- Foreign keys are switched on in analysis/db.py (connect), not here: SQLite
-- keeps that setting per connection, so a PRAGMA in this file would only cover
-- the connection that created the schema.

CREATE TABLE subjects (
    subject_id  TEXT PRIMARY KEY,
    project_id  TEXT NOT NULL,
    condition   TEXT NOT NULL,                       -- indication, e.g. melanoma, carcinoma, healthy
    age         INTEGER CHECK (age >= 0),
    sex         TEXT CHECK (sex IN ('M', 'F')),
    treatment   TEXT NOT NULL,                       -- e.g. miraclib, phauximab, none
    response    TEXT CHECK (response IN ('yes', 'no'))  -- NULL when not applicable (healthy)
);

CREATE TABLE samples (
    sample_id                  TEXT PRIMARY KEY,
    subject_id                 TEXT NOT NULL REFERENCES subjects (subject_id),
    sample_type                TEXT NOT NULL,        -- e.g. PBMC, WB
    time_from_treatment_start  INTEGER NOT NULL
);

CREATE TABLE cell_counts (
    sample_id   TEXT NOT NULL REFERENCES samples (sample_id) ON DELETE CASCADE,
    population  TEXT NOT NULL,                       -- e.g. b_cell, cd8_t_cell
    count       INTEGER NOT NULL CHECK (count >= 0),
    PRIMARY KEY (sample_id, population)
);

-- Indexes for the filters the analysis uses most.
CREATE INDEX idx_subjects_project            ON subjects (project_id);
CREATE INDEX idx_subjects_condition_treatment ON subjects (condition, treatment);
CREATE INDEX idx_samples_subject             ON samples (subject_id);
CREATE INDEX idx_samples_type_time           ON samples (sample_type, time_from_treatment_start);

-- Relative frequency of each population in each sample: count / sample total * 100.
-- Defined once here so every analysis (the Part 2 table, the Part 3 cohort comparison,
-- the dashboard) uses the same calculation.
CREATE VIEW population_frequencies AS
WITH sample_totals AS (
    SELECT sample_id, SUM(count) AS total_count
    FROM cell_counts
    GROUP BY sample_id
)
SELECT
    c.sample_id   AS sample,
    t.total_count AS total_count,
    c.population  AS population,
    c.count       AS count,
    -- NULLIF turns a 0 total into NULL, so an all-zero sample gives a NULL
    -- percentage instead of a division error.
    100.0 * c.count / NULLIF(t.total_count, 0) AS percentage
FROM cell_counts AS c
JOIN sample_totals AS t USING (sample_id);
