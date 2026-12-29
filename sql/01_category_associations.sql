-- ============================================================
-- 01_CATEGORY_ASSOCIATIONS.SQL
-- Project: The Smart Closet
-- Engine: DuckDB
-- Run from the project root:
--   D:\Mariam\TechGirls-The-Smart-Closet
--
-- Source tables:
--   data/processed/cleaned/items_clean.parquet
--   data/processed/cleaned/outfits_clean.parquet
--   data/processed/cleaned/outfit_items_clean.parquet
--
-- This script measures category co-occurrence and association.
-- It uses TRAIN outfits only, matching the recommendation notebook.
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
    split,
    item_index
FROM read_parquet('data/processed/cleaned/outfit_items_clean.parquet');

-- 1) Category presence: a category is counted once per outfit.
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

-- 2) Category frequency.
CREATE OR REPLACE TEMP VIEW train_category_frequency AS
SELECT
    semantic_category,
    COUNT(DISTINCT outfit_id) AS category_frequency
FROM train_category_presence
GROUP BY semantic_category;

-- 3) Unique, unordered category pairs.
CREATE OR REPLACE TEMP VIEW train_category_pair_frequency AS
SELECT
    a.semantic_category AS category_a,
    b.semantic_category AS category_b,
    COUNT(DISTINCT a.outfit_id) AS pair_frequency
FROM train_category_presence a
JOIN train_category_presence b
    ON a.outfit_id = b.outfit_id
   AND a.semantic_category < b.semantic_category
GROUP BY
    a.semantic_category,
    b.semantic_category;

-- 4) Category association metrics.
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
    ca.category_frequency AS category_a_frequency,
    cb.category_frequency AS category_b_frequency,
    ROUND(100.0 * ca.category_frequency / t.total_train_outfits, 2)
        AS category_a_support_pct,
    ROUND(100.0 * cb.category_frequency / t.total_train_outfits, 2)
        AS category_b_support_pct,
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

-- 5) Directional rules: A -> B and B -> A are separate recommendations.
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

-- RESULT A: most frequently co-occurring categories.
SELECT
    category_a,
    category_b,
    pair_frequency,
    pair_support_pct
FROM category_association
ORDER BY pair_frequency DESC
LIMIT 20;

-- RESULT B: strongest category associations by Lift.
SELECT
    category_a,
    category_b,
    pair_frequency,
    pair_support_pct,
    confidence_a_to_b_pct,
    confidence_b_to_a_pct,
    lift
FROM category_association
ORDER BY lift DESC, pair_frequency DESC
LIMIT 20;

-- RESULT C: directional recommendation rules with positive association.
SELECT
    source_category,
    recommended_category,
    pair_frequency,
    pair_support_pct,
    confidence_pct,
    lift
FROM directional_category_rules
WHERE lift > 1
ORDER BY source_category, lift DESC, pair_frequency DESC;
