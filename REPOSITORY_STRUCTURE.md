# Repository Structure

Reference for the files in The Smart Closet. Data details are in [data/README.md](data/README.md).

## Root

```text
.
├── README.md
├── REPOSITORY_STRUCTURE.md
├── app.py                          # Streamlit entry point
├── compat.py                       # compatibility feature pipeline and scoring
├── theme.py                        # app styling
├── requirements.txt                # app dependencies
├── requirements-analytics.txt      # notebook and analytics dependencies
├── test.ipynb                      # kept as supplied, update pending
├── .gitignore
├── .gitattributes                  # Git LFS rules
├── .streamlit/
│   └── config.toml
├── dashboards/
├── data/
├── models/
├── notebooks/
├── outputs/
├── reports/
├── scripts/
└── sql/
```

`app.py`, `compat.py` and `theme.py` stay in the root; the app resolves its file paths from the project location.

## Models and outputs

```text
models/
├── best_multimodal_mlp.pkl
└── feature_columns.pkl
outputs/
├── compatibility_test_predictions.csv
├── compat_verification.json
└── clip_embeddings/
    ├── item_clip_embeddings.npy
    └── item_clip_ids.csv
```

## Data

```text
data/
├── README.md
└── processed/
    ├── staging/
    │   ├── categories.csv
    │   ├── compatibility_samples.csv
    │   ├── compatibility_sample_items.csv
    │   ├── fitb_candidates.csv
    │   ├── fitb_context_items.csv
    │   ├── fitb_questions.csv
    │   ├── items.csv
    │   ├── outfits.csv
    │   └── outfit_items.csv
    ├── cleaned/
    │   ├── items_clean.parquet
    │   ├── outfits_clean.parquet
    │   ├── outfit_items_clean.parquet
    │   └── csv exports/
    │       ├── items_clean.csv
    │       ├── outfits_clean.csv
    │       └── outfit_items_clean.csv
    ├── image_audit/
    │   ├── image_audit_report.txt
    │   ├── image_contact_sheet.jpg
    │   └── image_index.csv
    ├── model_evaluation/
    │   └── Model_Performance_for_PowerBI.xlsx
    └── recommendations/
        ├── analysis_output/
        │   ├── category_association.csv
        │   ├── category_candidate_summary.csv
        │   ├── category_recommendation_rules.csv
        │   ├── item_associations_3plus.csv
        │   ├── item_associations_repeated.csv
        │   └── item_frequency.csv
        ├── final/
        │   ├── final_recommendation_candidates.csv
        │   ├── final_recommendation_category_summary.csv
        │   └── final_recommendation_rules.csv
        └── manual_review/
            ├── manual_item_review.csv
            ├── ai_batch_review/
            │   └── ai_visual_audit.csv
            └── contact sheets/          # 12 .jpg review sheets
```

The review sheets are: `accessories`, `all-body`, `bags`, `bottoms`, `hats`, `jewellery`, `outerwear`, `shoes`, `sunglasses` and `tops` (each `<name>_ai_review.jpg`), plus `final_replacement_candidates.jpg` and `last_accessory_candidate.jpg`.

## Dashboards

```text
dashboards/
├── Fashion_Landscape Dashboard/
│   └── Dashboard 1.xlsx
├── Outfit_Composition_Compatibility Dasboard/
│   └── Dashboard 2.pbix
└── Smart_Recommendations Dashboard/
    ├── assets/
    │   ├── kpi1_rules.png
    │   ├── kpi2_categories.png
    │   ├── kpi3_candidates.png
    │   ├── kpi4_reviewed.png
    │   └── smart_closet_icon.png
    ├── data/                            # dashboard-local CSV copies
    │   ├── final_recommendation_candidates.csv
    │   ├── final_recommendation_category_summary.csv
    │   └── final_recommendation_rules.csv
    ├── exports/
    │   └── Dashboard 3 - Smart Recommendations.png
    └── workbook/
        ├── Smart_Closet_Dashboard_3_v4.twb
        └── Smart_Closet_Dashboard_3_v4.twbx
```

Folder names are exact, including the spelling `Dasboard`. The central files in `data/processed/recommendations/final/` are the canonical recommendation data.

## Notebooks, SQL and scripts

```text
notebooks/
├── 1- data_profiling.ipynb
├── 2- data_cleaning_eda.ipynb
├── 3- recommendation_analytics.ipynb
└── 4- ML_Data_Preparation_and_CLIP_Embeddings.ipynb
sql/
├── 01_category_associations.sql
├── 02_item_associations.sql
├── 03_category_candidate_generation.sql
└── 04_final_recommendation_exports.sql
scripts/
└── audit_polyvore_images_fixed.py
```

- Notebook 4 covers ML data preparation and CLIP embeddings. It is not the missing ML Part 2 training workflow, and is kept as supplied pending an update.
- Start Jupyter from the repository root or `notebooks/` for Notebook 3.
- The image audit runs with `python scripts/audit_polyvore_images_fixed.py` and needs locally supplied raw files.

## Reports and presentations

```text
reports/
├── Demo.mp4
├── ML_Smart_Closet_Presentation.pdf
├── Smart_Closet_Python_Notebook_Report.xlsx
└── data profiling/
    └── 01_Data_Profiling_Report.xlsx
```

## Intentionally not committed

| Path | Note |
|---|---|
| `data/raw/polyvore/images.zip` | Original image archive; optional for the app |
| `data/raw/polyvore/nondisjoint/` | Original source data; not included without separate authorization |

`.gitignore` also excludes virtual environments, caches, IDE and OS files, secrets, logs, temporary Office files, transfer archives, local backups and superseded folder layouts.

## Git LFS

`.gitattributes` tracks these with Git LFS:

- `*.npy`, `*.pkl`, `*.pbix`, `*.xlsx`, `*.parquet`
- `data/processed/staging/items.csv`
- `data/processed/staging/compatibility_sample_items.csv`
- `data/processed/cleaned/csv exports/items_clean.csv`

Three files are larger than 50 MB, all covered by these rules:

- `outputs/clip_embeddings/item_clip_embeddings.npy`
- `dashboards/Fashion_Landscape Dashboard/Dashboard 1.xlsx`
- `data/processed/cleaned/csv exports/items_clean.csv`
