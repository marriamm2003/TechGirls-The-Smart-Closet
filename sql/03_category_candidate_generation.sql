-- ============================================================
-- 03_CATEGORY_CANDIDATE_GENERATION.SQL
-- Project: The Smart Closet
-- Engine: DuckDB
-- Run from the project root.
--
-- This produces a PRE-REVIEW candidate shortlist. It is not the
-- final quality-checked export. The final export is produced by
-- 04_FINAL_RECOMMENDATION_EXPORTS.SQL after loading visual reviews.
-- ============================================================

CREATE OR REPLACE TEMP VIEW items AS
SELECT
    CAST(item_id AS VARCHAR) AS item_id,
    semantic_category,
    title,
    url_name
FROM read_parquet('data/processed/cleaned/items_clean.parquet');

CREATE OR REPLACE TEMP VIEW outfits AS
SELECT
    CAST(outfit_id AS VARCHAR) AS outfit_id,
    split
FROM read_parquet('data/processed/cleaned/outfits_clean.parquet');

CREATE OR REPLACE TEMP VIEW outfit_items AS
SELECT
    CAST(outfit_id AS VARCHAR) AS outfit_id,
    CAST(item_id AS VARCHAR) AS item_id,
    split
FROM read_parquet('data/processed/cleaned/outfit_items_clean.parquet');

CREATE OR REPLACE TEMP VIEW train_item_presence AS
SELECT DISTINCT
    oi.outfit_id,
    oi.item_id
FROM outfit_items oi
JOIN outfits o
    ON oi.outfit_id = o.outfit_id
WHERE oi.split = 'train'
  AND o.split = 'train'
  AND oi.item_id IS NOT NULL;

CREATE OR REPLACE TEMP VIEW train_item_frequency AS
SELECT
    item_id,
    COUNT(DISTINCT outfit_id) AS item_frequency
FROM train_item_presence
GROUP BY item_id;

CREATE OR REPLACE TEMP VIEW train_category_presence AS
SELECT DISTINCT
    oi.outfit_id,
    i.semantic_category
FROM outfit_items oi
JOIN items i
    ON oi.item_id = i.item_id
JOIN outfits o
    ON oi.outfit_id = o.outfit_id
WHERE oi.split = 'train'
  AND o.split = 'train'
  AND i.semantic_category IS NOT NULL;

CREATE OR REPLACE TEMP VIEW train_category_frequency AS
SELECT
    semantic_category,
    COUNT(DISTINCT outfit_id) AS category_frequency
FROM train_category_presence
GROUP BY semantic_category;

CREATE OR REPLACE TEMP VIEW train_category_pair_frequency AS
SELECT
    a.semantic_category AS category_a,
    b.semantic_category AS category_b,
    COUNT(DISTINCT a.outfit_id) AS pair_frequency
FROM train_category_presence a
JOIN train_category_presence b
    ON a.outfit_id = b.outfit_id
   AND a.semantic_category < b.semantic_category
GROUP BY a.semantic_category, b.semantic_category;

CREATE OR REPLACE TEMP VIEW category_association AS
WITH train_total AS (
    SELECT COUNT(DISTINCT outfit_id) AS total_train_outfits
    FROM outfits
    WHERE split = 'train'
)
SELECT
    p.category_a,
    p.category_b,
    p.pair_frequency,
    ROUND(100.0 * p.pair_frequency / t.total_train_outfits, 2)
        AS pair_support_pct,
    ROUND(100.0 * p.pair_frequency / ca.category_frequency, 2)
        AS confidence_a_to_b_pct,
    ROUND(100.0 * p.pair_frequency / cb.category_frequency, 2)
        AS confidence_b_to_a_pct,
    ROUND(
        1.0 * p.pair_frequency * t.total_train_outfits
        / (ca.category_frequency * cb.category_frequency),
        3
    ) AS lift
FROM train_category_pair_frequency p
JOIN train_category_frequency ca
    ON p.category_a = ca.semantic_category
JOIN train_category_frequency cb
    ON p.category_b = cb.semantic_category
CROSS JOIN train_total t;

CREATE OR REPLACE TEMP VIEW directional_category_rules AS
SELECT
    category_a AS source_category,
    category_b AS recommended_category,
    pair_frequency,
    pair_support_pct,
    confidence_a_to_b_pct AS confidence_pct,
    lift
FROM category_association
UNION ALL
SELECT
    category_b AS source_category,
    category_a AS recommended_category,
    pair_frequency,
    pair_support_pct,
    confidence_b_to_a_pct AS confidence_pct,
    lift
FROM category_association;

-- Positive association rules only (Lift > 1).
CREATE OR REPLACE TEMP VIEW positive_category_rules AS
SELECT *
FROM directional_category_rules
WHERE lift > 1;

-- Number of available unique training items in each recommended category.
CREATE OR REPLACE TEMP VIEW category_candidate_availability AS
WITH train_item_catalog AS (
    SELECT DISTINCT
        i.item_id,
        i.semantic_category
    FROM items i
    JOIN train_item_frequency f
        ON i.item_id = f.item_id
    WHERE i.semantic_category IS NOT NULL
),
category_item_counts AS (
    SELECT
        semantic_category,
        COUNT(DISTINCT item_id) AS available_train_items
    FROM train_item_catalog
    GROUP BY semantic_category
)
SELECT
    r.source_category,
    r.recommended_category,
    r.pair_frequency,
    r.pair_support_pct,
    r.confidence_pct,
    r.lift,
    COALESCE(c.available_train_items, 0) AS available_train_items
FROM positive_category_rules r
LEFT JOIN category_item_counts c
    ON r.recommended_category = c.semantic_category;

-- Generate candidates from the train item catalog.
CREATE OR REPLACE TEMP VIEW category_item_candidates AS
WITH train_item_catalog AS (
    SELECT
        i.item_id,
        COALESCE(
            NULLIF(TRIM(i.title), ''),
            NULLIF(TRIM(i.url_name), ''),
            i.item_id
        ) AS candidate_item_name,
        i.semantic_category AS candidate_category,
        f.item_frequency
    FROM items i
    JOIN train_item_frequency f
        ON i.item_id = f.item_id
    WHERE i.semantic_category IS NOT NULL
)
SELECT
    r.source_category,
    r.recommended_category,
    c.item_id AS candidate_item_id,
    c.candidate_item_name,
    c.item_frequency,
    r.pair_frequency AS category_pair_frequency,
    r.pair_support_pct AS category_pair_support_pct,
    r.confidence_pct AS category_confidence_pct,
    r.lift AS category_lift
FROM positive_category_rules r
JOIN train_item_catalog c
    ON r.recommended_category = c.candidate_category;

-- Top 20 items per directional rule, before the visual review filters.
CREATE OR REPLACE TEMP VIEW preliminary_top20_candidates AS
WITH ranked AS (
    SELECT
        *,
        DENSE_RANK() OVER (
            PARTITION BY source_category
            ORDER BY
                category_lift DESC,
                category_pair_frequency DESC,
                category_confidence_pct DESC
        ) AS category_rule_rank,
        ROW_NUMBER() OVER (
            PARTITION BY source_category, recommended_category
            ORDER BY item_frequency DESC, candidate_item_id
        ) AS candidate_item_rank
    FROM category_item_candidates
)
SELECT *
FROM ranked
WHERE candidate_item_rank <= 20;

-- RESULT A: positive category rules and available item pools.
SELECT *
FROM category_candidate_availability
ORDER BY source_category, lift DESC, pair_frequency DESC;

-- RESULT B: preliminary top-20 candidate list (not the final audited list).
SELECT *
FROM preliminary_top20_candidates
ORDER BY source_category, category_rule_rank, candidate_item_rank;

-- RESULT C: candidate counts by source/recommended category.
SELECT
    source_category,
    recommended_category,
    COUNT(*) AS candidate_rows,
    COUNT(DISTINCT candidate_item_id) AS unique_candidates
FROM category_item_candidates
GROUP BY source_category, recommended_category
ORDER BY source_category, recommended_category;
