# The Smart Closet — Your Style, Smarter

**TechGirls** · Fashion analytics, recommendation analytics and outfit compatibility

The Smart Closet explores the Polyvore Nondisjoint fashion dataset: how outfits are composed, which categories appear together, and whether a set of items is classified as compatible. It includes data preparation notebooks, SQL analysis, three BI dashboards, a multimodal model with its evaluation outputs, and a Streamlit app.

## Scope and key results

| Area | Result |
|---|---:|
| Outfits | 68,306 |
| Fashion items | 251,008 |
| Outfit-item records | 365,054 |
| Semantic categories | 11 |
| Directional category association rules | 64 |
| Recommendation candidates | 1,280 (20 per rule) |

## Recommendation analytics

The workflow finds directional associations between categories and lists candidate items for each rule.

- **Support** is how often a category pair occurs.
- **Confidence** is how often the recommended category appears given the source category.
- **Lift** compares the observed co-occurrence with what the two categories' separate frequencies would predict.

These measures describe **category-level patterns**. Candidate items are ranked by **item frequency**. The candidates are not personalized recommendations, item-level compatibility predictions or guaranteed outfit matches.

The final exports are in [`data/processed/recommendations/final/`](data/processed/recommendations/final/).

## Compatibility model

A multimodal MLP classifier that uses CLIP image features and outfit-level metadata.

| Metric | Reported result |
|---|---:|
| Accuracy | 76.98% |
| Precision | 78.93% |
| Recall | 73.60% |
| F1-score | 76.17% |
| ROC-AUC | 84.53% |

The reported test set contains 4,000 predictions.

**Split limitation:** in the Nondisjoint split, the same items may appear in the train, validation and test sets. These metrics do not show that the model generalizes to unseen items or outfits.

The trained model and evaluation outputs are included. The full ML Part 2 training notebook or script is not, so model training cannot yet be reproduced from this repository.

## Dashboards and app

| Component | Contents | Current status |
|---|---|---|
| Excel — Fashion Landscape (Dashboard 1) | Catalog and outfit overview | Data connections repaired; static checks passed. Not yet refreshed or viewed in Excel Desktop. |
| Power BI — Outfit Composition & Compatibility (Dashboard 2) | Category pairs, outfit size, compatibility metrics | Repaired and manually tested in Power BI Desktop: data loads, visuals and slicers work after refresh. |
| Tableau — Smart Recommendations (Dashboard 3) | Category-rule analysis across all rules | Static XML, path and dependency checks passed. Not tested in Tableau Desktop. |
| Streamlit app | Overview, catalog, recommendations, outfit builder, model page | Launched successfully from this workspace. Not deployed publicly. |

The app's Smart Recommendations page reads `data/processed/recommendations/final/final_recommendation_candidates.csv`.

## Repository structure

```text
.
├── app.py, compat.py, theme.py   # Streamlit app
├── .streamlit/                   # app theme and server settings
├── data/processed/               # staging, cleaned, audit, evaluation, recommendations
├── models/                       # trained model and feature columns
├── outputs/                      # predictions, verification report, CLIP embeddings
├── notebooks/  sql/  scripts/    # analysis workflow and image audit
├── dashboards/                   # Excel, Power BI, Tableau
└── reports/                      # reports, presentation, demo video
```

See [REPOSITORY_STRUCTURE.md](REPOSITORY_STRUCTURE.md) for the file-level reference and [data/README.md](data/README.md) for the data.

## Clone with Git LFS

Large files are stored with [Git LFS](https://git-lfs.com). Install it before cloning; otherwise those files arrive as small pointer files and will not open.

```bash
git lfs install
git clone <repository-url>
cd <repository-folder>
git lfs pull
```

## Run the Streamlit app

Tested with Python 3.13.17. From the repository root, in Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

For the notebooks, also install `requirements-analytics.txt`. Versions are pinned. `pip check` passed in the tested environment; a fresh clean-environment installation has not been tested.

Live compatibility scoring is enabled only when `outputs/compat_verification.json` reports a successful check. To run the check again (this overwrites that file):

```powershell
python compat.py --verify
```

## Data requirements

`data/processed/staging/items.csv` is required to start the app. Other app features use further processed files and model outputs, listed in [data/README.md](data/README.md).

The original image archive, `data/raw/polyvore/images.zip`, is not in the repository. **The app runs without it, but product thumbnails are unavailable.** If you are authorized to use the archive, place it at that path.

## Dashboard portability

**Excel and Power BI: set your own `ProjectRoot` before refreshing.** It is a Power Query parameter holding the full path of your clone, for example `C:\Projects\The-Smart-Closet`.

- **Excel:** Data > Queries & Connections > `ProjectRoot`. Then run Refresh All, and run it a second time so the Data Model and PivotTables pick up the new data.
- **Power BI Desktop:** Transform data > Edit parameters > `ProjectRoot`, apply, then refresh.

**Tableau:** two versions are in `dashboards/Smart_Recommendations Dashboard/workbook/`.

- `.twbx` (recommended for opening and sharing) packages the images and a snapshot of its CSV data. Rebuild it if the source CSVs change.
- `.twb` is the editable workbook. Tableau Desktop may ask you to reconnect the CSVs.

## Known limitations and outstanding work

- The full ML Part 2 training workflow is missing.
- Notebook 4 and `test.ipynb` are kept as currently supplied, pending an updated version. Their completeness and portability are not verified.
- Excel Desktop and Tableau Desktop testing are outstanding.
- Public deployment, and the final behaviour for the optional image archive, are deferred.
- A clean-environment installation, the Git LFS upload and LFS storage quota have not been tested.
- No license file is included.

## Team

| Member | Responsibilities |
|---|---|
| Mariam Hegazy | Database structure, SQL queries, recommendation analytics, Tableau Smart Recommendations dashboard, project integration |
| Gehad | Python data cleaning and EDA, Notebook 2, Python notebook report |
| Rawda | ML model, Streamlit application, CLIP embeddings, ML data preparation |
| Mariam Alaa | Descriptive and diagnostic dashboards |

## Dataset and third-party content

> **Citation placeholder:** add the exact citation and acknowledgment for the Polyvore Nondisjoint dataset.

Public redistribution of third-party imagery and dataset-derived assets (including contact sheets and images embedded in notebooks or dashboards) remains subject to the applicable dataset terms and permissions.
