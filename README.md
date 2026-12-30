
# The Smart Closet — Your Style, Smarter

**TechGirls | Best Project at NTI**

A data-driven fashion analytics project combining data analysis, recommendation analytics, business intelligence, and machine learning to explore outfit composition and fashion compatibility.

The Smart Closet explores the Polyvore Nondisjoint fashion dataset to understand how outfits are composed, which fashion categories appear together, and whether combinations of fashion items are classified as compatible.

The project integrates data preparation, exploratory data analysis, SQL, recommendation analytics, three BI dashboards, a multimodal machine learning model, and an interactive Streamlit application.

## Explore The Smart Closet

🌐 **Live Application:** [Try The Smart Closet](https://techgirls-the-smart-closet-jkczk65qwuyxqsmhmyesky.streamlit.app/)

💻 **GitHub Repository:** [Explore the Source Code](https://github.com/marriamm2003/TechGirls-The-Smart-Closet)

🏆 **Recognition:** Best Project — NTI

---

## Project Highlights

| Area | Result |
|---|---:|
| Outfits | 68,306 |
| Fashion Items | 251,008 |
| Outfit-Item Records | 365,054 |
| Semantic Categories | 11 |
| Directional Category Association Rules | 64 |
| Recommendation Candidates | 1,280 (20 per rule) |

## Recommendation Analytics

The recommendation workflow identifies directional associations between fashion categories and generates candidate items for each discovered rule.

It uses three key association metrics:

- **Support:** Measures how frequently a category combination occurs in the dataset.
- **Confidence:** Measures how often the target category appears when the source category is present.
- **Lift:** Compares the observed category co-occurrence against what would be expected from the individual category frequencies.

These metrics describe **category-level association patterns**. Candidate items are ranked by item frequency.

The recommendations are not personalized recommendations, item-level compatibility predictions, or guaranteed outfit matches.

The final recommendation exports are available in:

`data/processed/recommendations/final/`

The Streamlit Smart Recommendations page uses `final_recommendation_candidates.csv` as its single source of truth, providing one integrated explorer for all 64 directional rules and their 1,280 candidate records.

## Outfit Compatibility — Machine Learning

The project includes a **Multimodal MLP Classifier** that combines CLIP image features with outfit-level metadata to classify outfit compatibility.

### Model Evaluation

| Metric | Result |
|---|---:|
| Accuracy | 76.98% |
| Precision | 78.93% |
| Recall | 73.60% |
| F1-score | 76.17% |
| ROC-AUC | 84.53% |

The reported test evaluation contains 4,000 predictions.

**Evaluation Limitation:** The Polyvore Nondisjoint split can contain the same items across training, validation, and test sets. Therefore, these results do not establish that the model generalizes to entirely unseen items or outfits.

The trained model, feature columns, predictions, and evaluation outputs are included in the repository. However, the complete ML Part 2 training workflow is not included, so end-to-end model training is not currently reproducible from this repository alone.

## Dashboards & Interactive Application

The project includes three Business Intelligence dashboards and a deployed Streamlit application.

| Component | Focus | Status |
|---|---|---|
| **Excel — Fashion Landscape (Dashboard 1)** | Fashion catalog, product distribution, and outfit overview | Data connections repaired and statically checked. Excel Desktop refresh testing remains outstanding. |
| **Power BI — Outfit Composition & Compatibility (Dashboard 2)** | Outfit composition, category pairs, and compatibility metrics | Refreshed and manually tested in Power BI Desktop. Data loads, visuals, and slicers work. |
| **Tableau — Smart Recommendations (Dashboard 3)** | Category-level association analysis across all directional rules | Workbook paths and dependencies passed static checks. Tableau Desktop runtime testing remains outstanding. |
| **Streamlit Application** | Overview, catalog exploration, smart recommendations, outfit builder, and compatibility model | Deployed on Streamlit Community Cloud. Product images and the main application experience have been tested on the live deployment. |

### Live Demo

[**Launch The Smart Closet Application**](https://techgirls-the-smart-closet-jkczk65qwuyxqsmhmyesky.streamlit.app/)

The application brings the project's analytical outputs together in an interactive experience:

- Explore the fashion catalog and product categories.
- Discover directional category relationships.
- Browse ranked recommendation candidates.
- Build outfits using catalog items.
- Explore the compatibility model and its evaluation results.

## Product Image Retrieval

The original Polyvore image archive, `data/raw/polyvore/images.zip`, is not stored in this repository.

To keep the application deployable without committing or downloading the full image archive, the Streamlit application supports two image sources:

1. **Local Image Archive:** Used when the original archive is available locally.
2. **Remote Image Archive:** Used automatically when the local archive is unavailable.

The remote image workflow uses HTTP range requests through `RemoteZip` to retrieve individual images from the externally hosted archive, rather than downloading the entire ZIP file.

The archive connection and retrieved thumbnails are cached during the application's runtime to reduce repeated network requests.

The first image-loading session may take longer while the remote archive index is initialized. Subsequent image requests are faster because the connection and retrieved thumbnails are reused.

This approach allows the deployed application to display product images without requiring `images.zip` to be uploaded to GitHub or included in the deployment environment.

Remote image retrieval depends on an active internet connection and the availability of the external image archive.

## Repository Structure

```text
.
├── app.py, compat.py, theme.py   # Streamlit application
├── .streamlit/                   # Streamlit configuration
├── data/
│   └── processed/                # Staging, cleaned, audit, evaluation, recommendations
├── models/                       # Trained model and feature columns
├── outputs/                      # Predictions, verification report, CLIP embeddings
├── notebooks/                    # Data preparation and analysis notebooks
├── sql/                          # SQL analysis and queries
├── scripts/                      # Utility and image-audit scripts
├── dashboards/                   # Excel, Power BI, and Tableau dashboards
└── reports/                      # Reports, presentation, and demo video
```

For a detailed file-level overview, see [REPOSITORY_STRUCTURE.md](REPOSITORY_STRUCTURE.md).

For information about the project's datasets and processed data, see [data/README.md](data/README.md).

## Clone the Repository

Large files are managed using [Git LFS](https://git-lfs.com).

Install Git LFS before cloning so that large files are retrieved as their actual contents instead of small pointer files.

```bash
git lfs install

git clone https://github.com/marriamm2003/TechGirls-The-Smart-Closet.git

cd TechGirls-The-Smart-Closet

git lfs pull
```

## Run the Streamlit Application Locally

The application was tested with **Python 3.13.17**.

From the repository root, open Windows PowerShell:

```powershell
python -m venv .venv

.\.venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt

python -m streamlit run app.py
```

For the notebooks and additional analytics tools, install:

```powershell
python -m pip install -r requirements-analytics.txt
```

Package versions are pinned in the requirements files.

`pip check` passed in the development environment. A fresh installation in a separate clean environment has not yet been independently verified.

### Compatibility Verification

Live compatibility scoring is enabled only when `outputs/compat_verification.json` reports a successful verification.

To run the verification again:

```powershell
python compat.py --verify
```

This command overwrites the existing verification output file.

## Data Requirements

The Streamlit application requires:

`data/processed/staging/items.csv`

Other application features depend on additional processed datasets, model outputs, and evaluation files documented in [data/README.md](data/README.md).

The original image archive is optional. When it is absent, the application uses the remote image retrieval workflow described above.

## Dashboard Portability

### Excel and Power BI

Both dashboards use a Power Query parameter named `ProjectRoot`.

Before refreshing a dashboard on another computer, set `ProjectRoot` to the full path of your local repository clone.

For example:

`C:\Projects\The-Smart-Closet`

**Excel — Dashboard 1**

1. Open Data → Queries & Connections.
2. Locate the `ProjectRoot` parameter.
3. Set it to your repository path.
4. Run Refresh All.
5. Run Refresh All a second time so the Data Model and PivotTables can pick up the refreshed data.

**Power BI Desktop — Dashboard 2**

1. Open Transform data.
2. Select Edit parameters.
3. Update `ProjectRoot`.
4. Apply the changes.
5. Refresh the report.

### Tableau — Dashboard 3

Two workbook versions are available in:

`dashboards/Smart_Recommendations Dashboard/workbook/`

- **`.twbx`** — Recommended for opening and sharing. It packages the workbook assets and a snapshot of its CSV data. Rebuild the package if the source CSV files change.
- **`.twb`** — The editable workbook. Tableau Desktop may ask you to reconnect the CSV files.

## Known Limitations & Future Work

- The complete ML Part 2 training workflow is not included. The trained model and evaluation outputs are provided.
- Notebook 4 and `test.ipynb` are retained as currently supplied, pending an updated version. Their completeness and portability have not been fully verified.
- Excel Desktop refresh testing and Tableau Desktop runtime testing remain outstanding.
- A fresh clean-environment installation has not yet been independently verified.
- The remote image retrieval workflow depends on external archive availability and internet connectivity. Initial image loading can be slower while the archive index is initialized.
- The repository does not currently include a `LICENSE` file.

## Team

The Smart Closet was developed collaboratively by the TechGirls team.

| Member | Responsibilities |
|---|---|
| **Mariam Hegazy** | Database structure, SQL queries, recommendation analytics, Tableau Smart Recommendations dashboard, and project integration |
| **Gehad** | Python data cleaning and EDA, Notebook 2, and Python notebook report |
| **Rawda** | Machine learning model, Streamlit application, CLIP embeddings, and ML data preparation |
| **Mariam Alaa** | Descriptive and diagnostic dashboards |

## Acknowledgment

The Smart Closet was developed using the **Polyvore Nondisjoint fashion dataset**, building on the dataset's fashion imagery and outfit information for educational and analytical purposes.

The project acknowledges the original dataset and the work of its creators and contributors. The original dataset and associated fashion images remain third-party materials; this project does not claim ownership of them. Their respective creators and rights holders retain ownership.
