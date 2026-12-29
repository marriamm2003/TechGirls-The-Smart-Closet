-- ============================================================
-- 02_ITEM_ASSOCIATIONS.SQL
-- Project: The Smart Closet
-- Engine: DuckDB
-- Run from the project root.
--
-- Item-level association is exploratory only. Item interactions
-- are sparse, so high Lift from very rare pairs is weak evidence.
-- This script mirrors the notebook's minimum pair_frequency of 2.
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

-- Each item is counted once per training outfit.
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

-- Frequency of each item across training outfits.
CREATE OR REPLACE TEMP VIEW train_item_frequency AS
SELECT
    item_id,
    COUNT(DISTINCT outfit_id) AS item_frequency
FROM train_item_presence
GROUP BY item_id;

-- Count how many training outfits contain each unordered item pair.
CREATE OR REPLACE TEMP VIEW train_item_pair_frequency AS
SELECT
    a.item_id AS item_id_a,
    b.item_id AS item_id_b,
    COUNT(DISTINCT a.outfit_id) AS pair_frequency
FROM train_item_presence a
JOIN train_item_presence b
    ON a.outfit_id = b.outfit_id
   AND a.item_id < b.item_id
GROUP BY
    a.item_id,
    b.item_id;

-- Item pairs are enriched with item names and categories.
CREATE OR REPLACE TEMP VIEW item_pairings AS
SELECT
    p.item_id_a,
    COALESCE(
        NULLIF(TRIM(ia.title), ''),
        NULLIF(TRIM(ia.url_name), ''),
        p.item_id_a
    ) AS item_a_name,
    ia.semantic_category AS category_a,
    p.item_id_b,
    COALESCE(
        NULLIF(TRIM(ib.title), ''),
        NULLIF(TRIM(ib.url_name), ''),
        p.item_id_b
    ) AS item_b_name,
    ib.semantic_category AS category_b,
    p.pair_frequency,
    ROUND(
        100.0 * p.pair_frequency
        / (SELECT COUNT(DISTINCT outfit_id)
           FROM outfits WHERE split = 'train'),
        2
    ) AS pair_support_pct
FROM train_item_pair_frequency p
LEFT JOIN items ia
    ON p.item_id_a = ia.item_id
LEFT JOIN items ib
    ON p.item_id_b = ib.item_id;

-- Match the notebook's minimum frequency filter (pair_frequency >= 2).
CREATE OR REPLACE TEMP VIEW item_association AS
WITH train_total AS (
    SELECT COUNT(DISTINCT outfit_id) AS total_train_outfits
    FROM outfits
    WHERE split = 'train'
)
SELECT
    p.item_id_a,
    p.item_a_name,
    p.category_a,
    p.item_id_b,
    p.item_b_name,
    p.category_b,
    fa.item_frequency AS item_a_frequency,
    fb.item_frequency AS item_b_frequency,
    p.pair_frequency,
    p.pair_support_pct,
    ROUND(100.0 * p.pair_frequency / fa.item_frequency, 2)
        AS confidence_a_to_b_pct,
    ROUND(100.0 * p.pair_frequency / fb.item_frequency, 2)
        AS confidence_b_to_a_pct,
    ROUND(
        1.0 * p.pair_frequency * t.total_train_outfits
        / (fa.item_frequency * fb.item_frequency),
        3
    ) AS lift
FROM item_pairings p
JOIN train_item_frequency fa
    ON p.item_id_a = fa.item_id
JOIN train_item_frequency fb
    ON p.item_id_b = fb.item_id
CROSS JOIN train_total t
WHERE p.pair_frequency >= 2;

-- RESULT A: most common items by training outfit frequency.
SELECT
    item_id,
    item_frequency
FROM train_item_frequency
ORDER BY item_frequency DESC, item_id
LIMIT 20;

-- RESULT B: most frequent item pairs.
SELECT *
FROM item_pairings
ORDER BY pair_frequency DESC, item_id_a, item_id_b
LIMIT 20;

-- RESULT C: item associations with the strongest Lift.
-- Interpret carefully: low-frequency pairs can produce extreme Lift.
SELECT *
FROM item_association
ORDER BY lift DESC, pair_frequency DESC
LIMIT 20;

-- RESULT D: robust-enough exploratory subset (pair appears >= 3 times).
SELECT *
FROM item_association
WHERE pair_frequency >= 3
ORDER BY lift DESC, pair_frequency DESC
LIMIT 20;
