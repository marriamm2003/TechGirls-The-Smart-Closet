# Data

The repository holds processed data. All paths below are relative to the repository root. The dataset is Polyvore Nondisjoint; items may overlap across its train, validation and test splits.

## Processed data areas

| Folder | Contents |
|---|---|
| `data/processed/staging/` | Structured tables: `categories`, `items`, `outfits`, `outfit_items`, `compatibility_samples`, `compatibility_sample_items` and the fill-in-the-blank files (`fitb_questions`, `fitb_candidates`, `fitb_context_items`), all CSV |
| `data/processed/cleaned/` | Parquet: `items_clean`, `outfits_clean`, `outfit_items_clean` |
| `data/processed/cleaned/csv exports/` | CSV exports of the same three cleaned tables |
| `data/processed/image_audit/` | `image_index.csv`, `image_audit_report.txt`, `image_contact_sheet.jpg` |
| `data/processed/model_evaluation/` | `Model_Performance_for_PowerBI.xlsx` |
| `data/processed/recommendations/analysis_output/` | Intermediate category and item association tables |
| `data/processed/recommendations/final/` | Final recommendation exports |
| `data/processed/recommendations/manual_review/` | Visual review records (`manual_item_review.csv`, `ai_batch_review/ai_visual_audit.csv`) and `contact sheets/` |

## Final recommendation exports

In `data/processed/recommendations/final/`:

- `final_recommendation_rules.csv`: 64 directional category rules.
- `final_recommendation_candidates.csv`: 1,280 candidate rows, 20 per rule, with rule metrics.
- `final_recommendation_category_summary.csv`: summary by category.

The rules are category-level associations and candidates are ranked by item frequency. They are not personalized or item-level compatibility predictions.

## Files used by the Streamlit app

| File | Need |
|---|---|
| `data/processed/staging/items.csv` | **Required** to start |
| `data/processed/recommendations/final/final_recommendation_candidates.csv` | Smart Recommendations page |
| `data/processed/staging/compatibility_sample_items.csv` | Test-outfit explorer and `compat.py --verify` |
| `outputs/compatibility_test_predictions.csv` | Model evaluation views and verification |
| `models/best_multimodal_mlp.pkl`, `models/feature_columns.pkl` | Live scoring and verification |
| `outputs/clip_embeddings/item_clip_embeddings.npy`, `item_clip_ids.csv` | Live scoring and verification |
| `outputs/compat_verification.json` | Controls whether live scoring is enabled |
| `data/processed/image_audit/image_index.csv` | Thumbnails, together with `images.zip` |

## Files used by the dashboards

| Dashboard | Sources |
|---|---|
| Excel (Dashboard 1) | `cleaned/csv exports/outfits_clean.csv`, `cleaned/csv exports/outfit_items_clean.csv`, `image_audit/image_index.csv` |
| Power BI (Dashboard 2) | `cleaned/csv exports/items_clean.csv`, `outfits_clean.csv` and `outfit_items_clean.csv`; `staging/compatibility_samples.csv`; `model_evaluation/Model_Performance_for_PowerBI.xlsx` |
| Tableau (Dashboard 3) | `recommendations/final/final_recommendation_rules.csv` and `final_recommendation_candidates.csv` |

Paths in this table are under `data/processed/`.

- Excel and Power BI users must set the `ProjectRoot` parameter to their own clone folder before refreshing.
- The Tableau `.twbx` contains a snapshot of its two CSV sources. Rebuild it if they change.
- The Excel workbook also has a static `items_clean` sheet, which is not refreshed from these files.

## Raw data not in the repository

| Path | Why |
|---|---|
| `data/raw/polyvore/images.zip` | The original image archive is deliberately excluded from GitHub |
| `data/raw/polyvore/nondisjoint/` | The original source data is not included without separate authorization |

`images.zip` is optional. The app runs without it, but product thumbnails are unavailable. If you are authorized to use it, place it at the path above. The image audit script also needs the original raw files.

## Retained images and permissions

`image_contact_sheet.jpg` and the recommendation review contact sheets are kept in the repository. Public redistribution of third-party imagery and dataset-derived assets remains subject to applicable dataset terms and permissions.

## Git LFS

Parquet and Excel files, `staging/items.csv`, `staging/compatibility_sample_items.csv` and `cleaned/csv exports/items_clean.csv` are stored with Git LFS.

```bash
git lfs install
git lfs pull
```

If one of these files is only a few lines of text beginning with `version https://git-lfs`, it is still a pointer: run the commands above.
