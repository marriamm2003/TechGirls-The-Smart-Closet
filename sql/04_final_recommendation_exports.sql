-- ============================================================
-- 04_FINAL_RECOMMENDATION_EXPORTS.SQL
-- Project: The Smart Closet
-- Engine: DuckDB
-- Run from the project root.
--
-- Required inputs:
--   data/processed/cleaned/items_clean.parquet
--   data/processed/cleaned/outfits_clean.parquet
--   data/processed/cleaned/outfit_items_clean.parquet
--   data/processed/recommendations/manual_review/manual_item_review.csv
--   data/processed/recommendations/manual_review/ai_batch_review/ai_visual_audit.csv
--
-- Exports:
--   data/processed/recommendations/final/final_recommendation_candidates.csv
--   data/processed/recommendations/final/final_recommendation_rules.csv
--   data/processed/recommendations/final/final_recommendation_category_summary.csv
--
-- This mirrors the final filtering/ranking/export stage in the notebook.
-- Make sure the output folder already exists before running COPY statements.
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

-- Load the two visual-review files created by the recommendation notebook.
CREATE OR REPLACE TEMP VIEW manual_item_review AS
SELECT
    CAST(item_id AS VARCHAR) AS item_id,
    LOWER(TRIM(review_status)) AS review_status,
    visual_category,
    review_reason
FROM read_csv_auto(
    'data/processed/recommendations/manual_review/manual_item_review.csv',
    header = true,
    all_varchar = true
);

CREATE OR REPLACE TEMP VIEW ai_visual_audit AS
SELECT
    CAST(item_id AS VARCHAR) AS item_id,
    LOWER(TRIM(recommended_category)) AS recommended_category,
    LOWER(TRIM(review_status)) AS review_status,
    visual_category,
    review_reason,
    review_source
FROM read_csv_auto(
    'data/processed/recommendations/manual_review/ai_batch_review/ai_visual_audit.csv',
    header = true,
    all_varchar = true
);

-- Rebuild item/category frequencies from the cleaned training data.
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

CREATE OR REPLACE TEMP VIEW positive_category_rules AS
SELECT *
FROM directional_category_rules
WHERE lift > 1;

-- Build the full category-to-item candidate pool.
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

-- Apply the notebook's scarf-specific manual review filter.
-- The manual file contains the item-level decisions for scarves.
CREATE OR REPLACE TEMP VIEW category_item_candidates_reviewed AS
SELECT c.*
FROM category_item_candidates c
LEFT JOIN manual_item_review r
    ON c.candidate_item_id = r.item_id
   AND LOWER(TRIM(c.recommended_category)) = 'scarves'
WHERE COALESCE(r.review_status, 'unreviewed') <> 'exclude';

-- Apply AI visual review to other category candidates and remove
-- any item marked exclude or uncertain.
CREATE OR REPLACE TEMP VIEW category_item_candidates_quality_filtered AS
SELECT c.*
FROM category_item_candidates_reviewed c
LEFT JOIN ai_visual_audit a
    ON c.candidate_item_id = a.item_id
   AND LOWER(TRIM(c.recommended_category)) = a.recommended_category
WHERE COALESCE(a.review_status, 'unreviewed')
      NOT IN ('exclude', 'uncertain');

-- Re-rank after the review filters, keeping 20 candidates per rule.
CREATE OR REPLACE TEMP VIEW final_recommendation_candidates_quality_checked AS
WITH ranked_rules AS (
    SELECT
        *,
        DENSE_RANK() OVER (
            PARTITION BY source_category
            ORDER BY
                category_lift DESC,
                category_pair_frequency DESC,
                category_confidence_pct DESC
        ) AS category_rule_rank
    FROM category_item_candidates_quality_filtered
),
ranked_candidates AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY source_category, recommended_category
            ORDER BY item_frequency DESC, candidate_item_id
        ) AS candidate_item_rank
    FROM ranked_rules
)
SELECT *
FROM ranked_candidates
WHERE candidate_item_rank <= 20;

-- Enrich the final candidate export with the visual-review evidence.
CREATE OR REPLACE TEMP VIEW final_recommendation_candidates AS
SELECT
    f.*,
    COALESCE(m.visual_category, a.visual_category) AS visual_category,
    COALESCE(m.review_status, a.review_status) AS visual_review_status,
    COALESCE(m.review_reason, a.review_reason) AS visual_review_reason,
    CASE
        WHEN m.item_id IS NOT NULL THEN 'Scarf Visual Review'
        WHEN a.item_id IS NOT NULL THEN COALESCE(a.review_source, 'AI Visual Review')
        ELSE 'Unreviewed'
    END AS review_source
FROM final_recommendation_candidates_quality_checked f
LEFT JOIN manual_item_review m
    ON f.candidate_item_id = m.item_id
   AND LOWER(TRIM(f.recommended_category)) = 'scarves'
LEFT JOIN ai_visual_audit a
    ON f.candidate_item_id = a.item_id
   AND LOWER(TRIM(f.recommended_category)) = a.recommended_category;

CREATE OR REPLACE TEMP VIEW final_recommendation_rules AS
SELECT
    source_category,
    recommended_category,
    MAX(category_pair_frequency) AS category_pair_frequency,
    MAX(category_pair_support_pct) AS category_pair_support_pct,
    MAX(category_confidence_pct) AS category_confidence_pct,
    MAX(category_lift) AS category_lift,
    MAX(category_rule_rank) AS category_rule_rank,
    COUNT(DISTINCT candidate_item_id) AS selected_candidates
FROM final_recommendation_candidates
GROUP BY source_category, recommended_category;

CREATE OR REPLACE TEMP VIEW final_recommendation_category_summary AS
SELECT
    recommended_category,
    COUNT(candidate_item_id) AS recommendation_rows,
    COUNT(DISTINCT candidate_item_id) AS unique_candidates,
    COUNT(DISTINCT source_category) AS source_categories
FROM final_recommendation_candidates
GROUP BY recommended_category;

-- Export the same three deliverables used by the dashboard/app.
COPY (
    SELECT *
    FROM final_recommendation_candidates
    ORDER BY source_category, recommended_category, candidate_item_rank
)
TO 'data/processed/recommendations/final/final_recommendation_candidates.csv'
(HEADER, DELIMITER ',');

COPY (
    SELECT *
    FROM final_recommendation_rules
    ORDER BY source_category, recommended_category
)
TO 'data/processed/recommendations/final/final_recommendation_rules.csv'
(HEADER, DELIMITER ',');

COPY (
    SELECT *
    FROM final_recommendation_category_summary
    ORDER BY recommended_category
)
TO 'data/processed/recommendations/final/final_recommendation_category_summary.csv'
(HEADER, DELIMITER ',');

-- Validation queries. Expected values from the notebook:
-- candidates = 1,280 rows; rules = 64 rows; categories = 11;
-- visual_review_status should be "keep" for all 1,280 rows.
SELECT
    (SELECT COUNT(*) FROM final_recommendation_candidates)
        AS candidate_rows,
    (SELECT COUNT(*) FROM final_recommendation_rules)
        AS rule_rows,
    (SELECT COUNT(*) FROM final_recommendation_category_summary)
        AS recommended_categories,
    (SELECT COUNT(*) FROM final_recommendation_candidates
     WHERE LOWER(TRIM(COALESCE(visual_review_status, ''))) <> 'keep')
        AS rows_not_marked_keep;
