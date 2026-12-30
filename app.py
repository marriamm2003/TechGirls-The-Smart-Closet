"""The Smart Closet - TechGirls fashion discovery MVP (Streamlit)."""
import base64
import html
import math
import threading
import zipfile
from io import BytesIO
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
from PIL import Image
from remotezip import RemoteZip, RemoteZipError

import compat
from theme import PALETTE, inject_css

# =========================================================
# PAGE + THEME
# =========================================================
st.set_page_config(
    page_title="The Smart Closet",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_css(st)

# =========================================================
# PATHS (all relative to the project root)
# =========================================================
BASE_DIR = Path(__file__).resolve().parent
PROCESSED = compat.find_processed_dir()
ITEMS_PATH = PROCESSED / "staging" / "items.csv"
SAMPLE_ITEMS_PATH = PROCESSED / "staging" / "compatibility_sample_items.csv"
# The final candidates export is the single source of truth for the recommendation explorer.
# Rule-level metrics are included on every candidate row, so no separate rules/curated file is needed.
CANDIDATES_PATH = PROCESSED / "recommendations" / "final" / "final_recommendation_candidates.csv"
IMAGE_INDEX_PATH = PROCESSED / "image_audit" / "image_index.csv"
IMAGES_ZIP_PATH = BASE_DIR / "data" / "raw" / "polyvore" / "images.zip"
REMOTE_IMAGES_URL = "https://huggingface.co/datasets/Stylique/Polyvore/resolve/main/images.zip"
PRED_PATH = compat.PRED_PATH

MAX_OUTFIT = 8
PAGES = [
    "Overview",
    "Explore Closet",
    "Smart Recommendations",
    "Build Your Outfit",
    "Compatibility Model",
]
# Verified figures recorded in the project notes (used only if the predictions file is missing).
NOTED_METRICS = {"Accuracy": 0.76975, "Precision": 0.7893, "Recall": 0.7360,
                 "F1 score": 0.7617, "ROC-AUC": 0.8453}

esc = html.escape


# =========================================================
# DATA LOADING (cached; large read-only objects use cache_resource = no copies)
# =========================================================
@st.cache_resource(show_spinner=False)
def get_image_map() -> dict:
    """Return indexed image members for local or remote image retrieval."""
    if not IMAGE_INDEX_PATH.exists():
        return {}
    df = pd.read_csv(IMAGE_INDEX_PATH, dtype={"item_id": str})
    df = df.dropna(subset=["item_id", "zip_member"]).drop_duplicates("item_id")
    return dict(zip(df["item_id"].astype(str), df["zip_member"].astype(str)))


@st.cache_resource(show_spinner=False)
def get_embedded_ids() -> frozenset:
    if not compat.EMB_IDS_PATH.exists():
        return frozenset()
    ids = pd.read_csv(compat.EMB_IDS_PATH, dtype={"item_id": str})["item_id"]
    return frozenset(ids.astype(str))


@st.cache_resource(show_spinner="Loading the catalog…")
def get_catalog() -> pd.DataFrame:
    df = pd.read_csv(ITEMS_PATH, dtype={"item_id": str})
    df["item_id"] = df["item_id"].astype(str)
    df["semantic_category"] = df["semantic_category"].fillna("other").astype(str).str.lower()
    df["title"] = df["title"].fillna("").astype(str).str.strip()
    df["description"] = df["description"].fillna("").astype(str).str.strip()
    url_name = df["url_name"].fillna("").astype(str).str.strip()
    fallback = url_name.str.title()
    df["display_name"] = np.where(
        df["title"] != "", df["title"],
        np.where(fallback != "", fallback, "Item " + df["item_id"]),
    )
    df["search_blob"] = (
        df["display_name"] + " " + url_name + " " + df["description"]
    ).str.lower()
    df["has_image"] = df["item_id"].isin(set(get_image_map()))
    df["has_embedding"] = df["item_id"].isin(get_embedded_ids())
    df = df.set_index("item_id", drop=False)
    df.index.name = None
    return df


@st.cache_resource(show_spinner=False)
def get_zip_and_lock():
    """Reuse one archive connection and serialize access across sessions."""
    lock = threading.Lock()

    if IMAGES_ZIP_PATH.exists():
        archive = zipfile.ZipFile(IMAGES_ZIP_PATH, "r")
    else:
        archive = RemoteZip(REMOTE_IMAGES_URL, timeout=60)

    return archive, lock


@st.cache_data(max_entries=4000, show_spinner=False)
def thumb_data_uri(member: str, width: int = 360):
    """Read one image from the local or remote archive and return a resized data URI."""
    try:
        archive, lock = get_zip_and_lock()
        with lock:
            raw = archive.read(member)
        img = Image.open(BytesIO(raw)).convert("RGB")
        img.thumbnail((width, int(width * 1.25)))
        buf = BytesIO()
        img.save(buf, "JPEG", quality=82)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except (KeyError, OSError, ValueError, zipfile.BadZipFile, RemoteZipError):
        return None


@st.cache_data(show_spinner=False)
def filter_positions(category: str, query: str, only_image: bool, only_embedded: bool):
    """Row positions in the catalog matching the filters (cached, small int array)."""
    items = get_catalog()
    mask = np.ones(len(items), dtype=bool)
    if category != "All":
        mask &= (items["semantic_category"] == category).to_numpy()
    if only_image:
        mask &= items["has_image"].to_numpy()
    if only_embedded:
        mask &= items["has_embedding"].to_numpy()
    for token in query.lower().split():
        mask &= items["search_blob"].str.contains(token, regex=False).to_numpy()
    return np.flatnonzero(mask).astype(np.int32)


@st.cache_data(show_spinner=False)
def load_recommendation_candidates():
    """Load the 20 ranked candidate items for each directional rule."""
    return pd.read_csv(CANDIDATES_PATH, dtype={"candidate_item_id": str})


@st.cache_data(show_spinner=False)
def load_predictions():
    return pd.read_csv(PRED_PATH)


@st.cache_resource(show_spinner=False)
def load_test_outfits() -> dict:
    ids = set(load_predictions()["sample_id"].astype(str))
    rows = pd.read_csv(SAMPLE_ITEMS_PATH, usecols=["sample_id", "position", "item_id"],
                       dtype={"sample_id": str, "item_id": str})
    rows = rows[rows["sample_id"].isin(ids)].sort_values(["sample_id", "position"])
    return rows.groupby("sample_id")["item_id"].apply(list).to_dict()


@st.cache_resource(show_spinner="Loading the compatibility model…")
def get_scorer():
    """(scorer or None, verification report or None, error text or None)."""
    report = compat.load_verification()
    if not report or not report.get("verified"):
        return None, report, None
    try:
        meta = get_catalog()[["category_id", "semantic_category",
                              "category_path_depth", "related_tag_count"]]
        scorer, report = compat.build_scorer(meta)
        return scorer, report, None
    except Exception as exc:  # model/embedding files missing, version mismatch, ...
        return None, report, f"{type(exc).__name__}: {exc}"


@st.cache_data(show_spinner=False)
def compute_metrics():
    from sklearn.metrics import (accuracy_score, f1_score, precision_score,
                                 recall_score, roc_auc_score)
    p = load_predictions()
    y, yhat, prob = p["actual_label"], p["predicted_label"], p["compatibility_probability"]
    return {
        "Accuracy": accuracy_score(y, yhat),
        "Precision": precision_score(y, yhat),
        "Recall": recall_score(y, yhat),
        "F1 score": f1_score(y, yhat),
        "ROC-AUC": roc_auc_score(y, prob),
    }


# =========================================================
# OUTFIT STATE
# =========================================================
st.session_state.setdefault("outfit", [])


def add_to_outfit(item_id):
    outfit = st.session_state.outfit
    if item_id not in outfit and len(outfit) < MAX_OUTFIT:
        outfit.append(item_id)


def remove_from_outfit(item_id):
    if item_id in st.session_state.outfit:
        st.session_state.outfit.remove(item_id)


def clear_outfit():
    st.session_state.outfit = []


# =========================================================
# UI HELPERS
# =========================================================
def header(eyebrow, title, subtitle):
    st.markdown(f'<div class="sc-eyebrow">{esc(eyebrow)}</div>', unsafe_allow_html=True)
    st.title(title)
    st.markdown(f'<div class="sc-subtitle">{subtitle}</div>', unsafe_allow_html=True)


def kpi(col, label, value, note, accent, small=False):
    size = ' style="font-size:1.45rem"' if small else ""
    col.markdown(
        f'<div class="sc-kpi" style="--kpi-accent:{accent}">'
        f'<div class="sc-kpi-label">{esc(label)}</div>'
        f'<div class="sc-kpi-value"{size}>{esc(str(value))}</div>'
        f'<div class="sc-kpi-note">{esc(note)}</div></div>',
        unsafe_allow_html=True,
    )


def thumb_html(item_id, small=False):
    member = get_image_map().get(str(item_id))
    uri = thumb_data_uri(member) if member else None
    cls = "sc-thumb sc-thumb-sm" if small else "sc-thumb"
    if uri:
        return f'<div class="{cls}"><img src="{uri}" alt=""></div>'
    return f'<div class="{cls}"><div class="sc-thumb-empty">Image unavailable</div></div>'


def item_info(item_id):
    items = get_catalog()
    if item_id in items.index:
        row = items.loc[item_id]
        return row["display_name"], row["semantic_category"], row["description"]
    return f"Item {item_id}", "", ""


def product_card(item_id, key_prefix, name=None, extra_lines=(), add_button=True):
    item_id = str(item_id)
    base_name, category, description = item_info(item_id)
    name = name or base_name
    short = (name[:68] + "…") if len(name) > 69 else name
    desc = (description[:90] + "…") if len(description) > 91 else description
    in_outfit = item_id in st.session_state.outfit
    with st.container(border=True):
        badge = f'<span class="sc-badge">{esc(category.capitalize())}</span>' if category else ""
        st.markdown(
            thumb_html(item_id)
            + f'<div class="sc-product-name">{esc(short)}</div>{badge}'
            + f'<div class="sc-meta">ID {esc(item_id)}</div>'
            + (f'<div class="sc-meta">{esc(desc)}</div>' if desc else
               '<div class="sc-meta"><i>No description available</i></div>'),
            unsafe_allow_html=True,
        )
        for line in extra_lines:
            st.caption(line)
        if add_button:
            full = len(st.session_state.outfit) >= MAX_OUTFIT
            st.button(
                "✓ In your outfit" if in_outfit else ("Outfit is full" if full else "+ Add to outfit"),
                key=f"{key_prefix}_add_{item_id}",
                on_click=add_to_outfit, args=(item_id,),
                disabled=in_outfit or full, type="secondary",
            )


def product_grid(item_ids, key_prefix, per_row=4, names=None, extras=None):
    ids = list(item_ids)
    for start in range(0, len(ids), per_row):
        cols = st.columns(per_row, gap="medium")
        for col, item_id in zip(cols, ids[start:start + per_row]):
            with col:
                product_card(item_id, key_prefix,
                             name=(names or {}).get(item_id),
                             extra_lines=(extras or {}).get(item_id, ()))


def _shift_page(key, delta, total):
    st.session_state[key] = min(max(1, st.session_state[key] + delta), total)


def pager(key, n_items, page_size, signature):
    """Prev / page-number / Next controls. Returns the current 1-based page."""
    total = max(1, math.ceil(n_items / page_size))
    if st.session_state.get(f"{key}_sig") != signature:
        st.session_state[f"{key}_sig"] = signature
        st.session_state[key] = 1
    st.session_state[key] = min(max(1, st.session_state.get(key, 1)), total)
    c1, c2, c3 = st.columns([1, 1.4, 1], vertical_alignment="bottom")
    c1.button("← Previous", key=f"{key}_prev", on_click=_shift_page,
              args=(key, -1, total), disabled=st.session_state[key] <= 1)
    c2.number_input(f"Page (of {total:,})", min_value=1, max_value=total, key=key, step=1)
    c3.button("Next →", key=f"{key}_next", on_click=_shift_page,
              args=(key, 1, total), disabled=st.session_state[key] >= total)
    return st.session_state[key]


def category_options():
    cats = sorted(get_catalog()["semantic_category"].unique().tolist())
    return ["All"] + cats


# =========================================================
# VALIDATE REQUIRED INPUTS
# =========================================================
# The item catalog is essential. Product images are optional because the
# original Polyvore image archive is not redistributed with this repository.
if not ITEMS_PATH.exists():
    st.error("The required item catalog is missing:")
    st.code(str(ITEMS_PATH))
    st.info("See README.md for the expected local data layout.")
    st.stop()

try:
    ITEMS = get_catalog()
    image_map = get_image_map()
    if not image_map:
        st.info(
            "Product images are not configured locally. The catalog and other app "
            "features remain available; add the authorized Polyvore images archive "
            "at `data/raw/polyvore/images.zip` to enable thumbnails."
        )
except Exception as exc:
    st.error(f"Could not load the item catalog or optional image index: {exc}")
    st.stop()

# =========================================================
# SIDEBAR NAVIGATION
# =========================================================
st.sidebar.markdown('<div class="sc-eyebrow">THE SMART CLOSET</div>', unsafe_allow_html=True)
st.sidebar.title("Navigate")
page = st.sidebar.radio("Page", PAGES, label_visibility="collapsed")
st.sidebar.markdown("---")
st.sidebar.caption(f"Your outfit · {len(st.session_state.outfit)} / {MAX_OUTFIT} pieces")


# =========================================================
# PAGE 1 - OVERVIEW
# =========================================================
def page_overview():
    header("TECHGIRLS · AI FASHION EXPERIENCE", "The Smart Closet",
           "A considered space for discovering pieces that work beautifully together. "
           "Explore the fashion catalog, discover category relationships, and build outfits.")

    k1, k2, k3, k4 = st.columns(4)
    kpi(k1, "Products", f"{len(ITEMS):,}", "In the catalog", PALETTE["pink"])
    kpi(k2, "Categories", ITEMS["semantic_category"].nunique(), "Semantic categories", PALETTE["purple"])
    kpi(k3, "Product images", f"{int(ITEMS['has_image'].sum()):,}", "With indexed image references", PALETTE["lavender"])
    kpi(k4, "Model-ready pieces", f"{int(ITEMS['has_embedding'].sum()):,}", "With CLIP embeddings", PALETTE["coral"])

    st.markdown("---")
    st.markdown('<div class="sc-section-kicker">THE CATALOG</div>', unsafe_allow_html=True)
    st.header("Category distribution")
    dist = (ITEMS["semantic_category"].value_counts().rename_axis("category")
            .reset_index(name="items"))
    dist["category"] = dist["category"].str.capitalize()
    chart = (
        alt.Chart(dist)
        .mark_bar(cornerRadiusEnd=6, color=PALETTE["pink"])
        .encode(
            x=alt.X("items:Q", title=None),
            y=alt.Y("category:N", sort="-x", title=None),
            tooltip=["category", alt.Tooltip("items:Q", format=",")],
        )
        .properties(height=340)
        .configure(background="transparent")
        .configure_view(strokeWidth=0)
        .configure_axis(grid=False, labelColor=PALETTE["axis"], titleColor=PALETTE["axis"],
                        domainColor=PALETTE["tint_deep"], tickColor=PALETTE["tint_deep"])
    )
    st.altair_chart(chart)

    st.markdown("---")
    st.markdown('<div class="sc-section-kicker">THREE DIFFERENT THINGS</div>', unsafe_allow_html=True)
    st.header("What each part of the app is")
    c1, c2, c3 = st.columns(3, gap="medium")
    c1.markdown('<div class="sc-layer"><b>Discovery</b><br><span>Browsing, searching and filtering the '
                'catalog. This is exploration, not a recommendation.</span></div>', unsafe_allow_html=True)
    c2.markdown('<div class="sc-layer"><b>Smart recommendations</b><br><span>Explore 64 directional '
                'category rules and 1,280 ranked candidate items from one integrated explorer.</span></div>', unsafe_allow_html=True)
    c3.markdown('<div class="sc-layer"><b>ML compatibility</b><br><span>A trained multimodal model that '
                'rates whether a set of pieces belongs together.</span></div>', unsafe_allow_html=True)

    st.markdown("---")
    st.markdown('<div class="sc-section-kicker">A GLIMPSE</div>', unsafe_allow_html=True)
    st.header("From the closet")
    pool = ITEMS[ITEMS["has_image"] & (ITEMS["title"] != "")]
    picks = pool.sample(4, random_state=7)["item_id"].tolist() if len(pool) >= 4 else []
    product_grid(picks, "ov")


# =========================================================
# PAGE 2 - EXPLORE CLOSET
# =========================================================
def page_explore():
    header("DISCOVER", "Explore Closet",
           "Browse the full catalog by category, or search titles and descriptions.")

    f1, f2, f3 = st.columns([3, 1.6, 1.2], vertical_alignment="bottom")
    query = f1.text_input("Search", placeholder="e.g. silk scarf, leather boots, floral dress",
                          key="explore_q").strip()
    category = f2.selectbox("Category", category_options(), key="explore_cat",
                            format_func=lambda c: c.capitalize())
    page_size = f3.selectbox("Per page", [12, 24, 40], key="explore_ps")
    only_image = st.checkbox("Only show pieces with a product image", value=True, key="explore_img")

    positions = filter_positions(category, query, only_image, False)
    st.caption(f"{len(positions):,} pieces match")
    if len(positions) == 0:
        st.info("Nothing matched. Try a different word or switch the category to All.")
        return

    page_no = pager("explore_page", len(positions), page_size,
                    (category, query, only_image, page_size))
    start = (page_no - 1) * page_size
    ids = ITEMS.iloc[positions[start:start + page_size]]["item_id"].tolist()
    st.caption(f"Showing {start + 1:,}–{start + len(ids):,} of {len(positions):,}")
    product_grid(ids, "ex")


# =========================================================
# PAGE 3 - SMART RECOMMENDATIONS
# =========================================================
def _render_recommendation_explorer():
    """Explore all directional rules and ranked candidates from one final CSV."""
    if not CANDIDATES_PATH.exists():
        st.error("The final recommendation candidates file is missing:")
        st.code(str(CANDIDATES_PATH))
        st.info("Expected: data/processed/recommendations/final/final_recommendation_candidates.csv")
        return

    candidates = load_recommendation_candidates().copy()
    required = {
        "source_category", "recommended_category", "candidate_item_id",
        "candidate_item_name", "item_frequency", "category_pair_frequency",
        "category_pair_support_pct", "category_confidence_pct", "category_lift",
        "category_rule_rank", "candidate_item_rank",
    }
    missing_columns = required - set(candidates.columns)
    if missing_columns:
        st.error(f"The final candidates file is missing columns: {sorted(missing_columns)}")
        return

    # Normalize only the category labels used for filtering. Keep the original
    # descriptive and review columns in the source file, but do not expose review provenance in the UI.
    candidates["source_category"] = (
        candidates["source_category"].fillna("").astype(str).str.strip().str.lower()
    )
    candidates["recommended_category"] = (
        candidates["recommended_category"].fillna("").astype(str).str.strip().str.lower()
    )
    candidates["candidate_item_id"] = candidates["candidate_item_id"].astype(str).str.strip()
    candidates["candidate_item_rank"] = pd.to_numeric(
        candidates["candidate_item_rank"], errors="coerce"
    )

    # Each category pair has repeated rule-level metrics across its candidate rows.
    rule_columns = [
        "source_category", "recommended_category", "category_pair_frequency",
        "category_pair_support_pct", "category_confidence_pct", "category_lift",
        "category_rule_rank",
    ]
    rules = candidates[rule_columns].drop_duplicates(
        ["source_category", "recommended_category"]
    ).copy()
    rules = rules.sort_values(
        ["source_category", "category_rule_rank", "recommended_category"],
        kind="stable",
    )

    category_count = len(
        set(rules["source_category"].dropna())
        | set(rules["recommended_category"].dropna())
    )
    rule_count = len(rules)
    candidate_count = len(candidates)

    st.caption(
        "Explore category-level associations and their ranked candidate items. "
        "Each rule is directional: A → B does not imply that B → A has the same strength."
    )

    # Project totals are calculated from the final candidate export, not hardcoded.
    m1, m2, m3 = st.columns(3)
    kpi(m1, "Directional rules", f"{rule_count:,}", "Unique source → recommended category pairs", PALETTE["pink"])
    kpi(m2, "Fashion categories", f"{category_count:,}", "Categories represented in the rules", PALETTE["purple"])
    kpi(m3, "Candidate items", f"{candidate_count:,}", "Rows in the final candidates export", PALETTE["coral"])

    st.markdown("---")
    st.subheader("Explore a recommendation")
    source_options = sorted(rules["source_category"].dropna().unique().tolist())
    if not source_options:
        st.warning("No source categories were found in the final candidates export.")
        return

    f1, f2 = st.columns(2)
    source = f1.selectbox(
        "I have a…", source_options,
        format_func=lambda value: value.capitalize(),
        key="recommendation_source_category",
    )
    target_options = sorted(
        rules.loc[rules["source_category"].eq(source), "recommended_category"]
        .dropna().unique().tolist()
    )
    if not target_options:
        st.info("No recommended categories are available for this source category.")
        return
    target = f2.selectbox(
        "Explore recommendations for…", target_options,
        format_func=lambda value: value.capitalize(),
        key=f"recommendation_target_category_{source}",
    )

    selected_rule = rules[
        rules["source_category"].eq(source)
        & rules["recommended_category"].eq(target)
    ]
    if selected_rule.empty:
        st.warning("The selected category pair was not found in the final candidates export.")
        return
    rule = selected_rule.iloc[0]

    pair_candidates = candidates[
        candidates["source_category"].eq(source)
        & candidates["recommended_category"].eq(target)
    ].copy()
    pair_candidates = pair_candidates.sort_values(
        "candidate_item_rank", na_position="last", kind="stable"
    )

    pair_frequency = pd.to_numeric(rule["category_pair_frequency"], errors="coerce")
    support = pd.to_numeric(rule["category_pair_support_pct"], errors="coerce")
    confidence = pd.to_numeric(rule["category_confidence_pct"], errors="coerce")
    lift = pd.to_numeric(rule["category_lift"], errors="coerce")
    rule_rank = pd.to_numeric(rule["category_rule_rank"], errors="coerce")

    st.markdown("---")
    st.subheader(f"{source.capitalize()}  →  {target.capitalize()}")
    k1, k2, k3, k4 = st.columns(4)
    kpi(k1, "Pair frequency", f"{pair_frequency:,.0f}" if pd.notna(pair_frequency) else "—",
        "Outfits containing both categories", PALETTE["pink"])
    kpi(k2, "Pair support", f"{support:.2f}%" if pd.notna(support) else "—",
        "Share of analyzed outfits", PALETTE["purple"])
    kpi(k3, "Directional confidence", f"{confidence:.2f}%" if pd.notna(confidence) else "—",
        f"Given {source.capitalize()}", PALETTE["coral"])
    kpi(k4, "Category lift", f"{lift:.3f}" if pd.notna(lift) else "—",
        "Association strength vs. expected co-occurrence", PALETTE["lavender"])

    if pd.notna(rule_rank):
        st.caption(f"Category rule rank: {rule_rank:.0f}")

    st.markdown("---")
    st.subheader("Ranked candidate items")
    st.caption(
        f"Showing {len(pair_candidates):,} candidate items. "
        "The displayed order follows the candidate rank saved in the final export."
    )
    if pair_candidates.empty:
        st.info("No candidate items were found for this category pair.")
        return

    names, extras = {}, {}
    for _, row in pair_candidates.iterrows():
        item_id = str(row["candidate_item_id"])
        catalog_name = item_info(item_id)[0] if item_id in ITEMS.index else ""
        candidate_name = str(row.get("candidate_item_name", "")).strip()
        names[item_id] = catalog_name or candidate_name or f"Item {item_id}"

        rank = pd.to_numeric(row.get("candidate_item_rank", np.nan), errors="coerce")
        frequency = pd.to_numeric(row.get("item_frequency", np.nan), errors="coerce")
        extras[item_id] = (
            f"Candidate rank · {rank:.0f}" if pd.notna(rank) else "Candidate rank · —",
            f"Item frequency · {frequency:,.0f}" if pd.notna(frequency) else "Item frequency · —",
        )

    product_grid(
        pair_candidates["candidate_item_id"].astype(str).tolist(),
        "recommendation_candidates",
        names=names,
        extras=extras,
    )

    with st.expander("View all category rules"):
        overview = rules.copy()
        overview["rule"] = (
            overview["source_category"].str.capitalize()
            + " → " + overview["recommended_category"].str.capitalize()
        )
        overview = overview.rename(columns={
            "category_pair_frequency": "Pair frequency",
            "category_pair_support_pct": "Support (%)",
            "category_confidence_pct": "Confidence (%)",
            "category_lift": "Lift",
            "category_rule_rank": "Rule rank",
        })
        st.dataframe(
            overview[["rule", "Pair frequency", "Support (%)", "Confidence (%)", "Lift", "Rule rank"]],
            width="stretch",
            hide_index=True,
        )


def page_recommendations():
    header(
        "CATEGORY-LEVEL ANALYTICS", "Smart Recommendations",
        "Explore all directional category relationships and their ranked candidate items. "
        "These category-level analytics are separate from the ML compatibility prediction model."
    )
    _render_recommendation_explorer()


# =========================================================
# PAGE 4 - BUILD YOUR OUTFIT
# =========================================================
def score_block(prob):
    pct = prob * 100
    verdict = "Likely a compatible outfit" if prob >= 0.5 else "Likely not a compatible outfit"
    return (
        '<div class="sc-score-wrap"><div class="sc-section-kicker">COMPATIBILITY SCORE</div>'
        f'<div class="sc-score-num">{pct:.0f}%</div>'
        f'<div class="sc-bar"><div style="width:{pct:.1f}%"></div></div>'
        f'<div class="sc-meta">{verdict} · a model estimate, not a guarantee</div></div>'
    )


def page_builder():
    header("COMPOSE", "Build Your Outfit",
           "Pick pieces from the catalog, see them together, and remove what doesn't fit.")
    scorer, report, scorer_error = get_scorer()
    outfit = st.session_state.outfit

    # ---- current outfit
    st.markdown('<div class="sc-section-kicker">YOUR OUTFIT</div>', unsafe_allow_html=True)
    if not outfit:
        st.info("Your outfit is empty. Search below and add up to "
                f"{MAX_OUTFIT} pieces.")
    else:
        for start in range(0, len(outfit), 4):
            cols = st.columns(4, gap="medium")
            for col, item_id in zip(cols, outfit[start:start + 4]):
                name, category, _ = item_info(item_id)
                with col, st.container(border=True):
                    st.markdown(
                        thumb_html(item_id, small=True)
                        + f'<div class="sc-product-name">{esc(name[:60])}</div>'
                        + (f'<span class="sc-badge">{esc(category.capitalize())}</span>' if category else ""),
                        unsafe_allow_html=True)
                    st.button("Remove", key=f"rm_{item_id}", on_click=remove_from_outfit,
                              args=(item_id,), type="secondary")
        st.button("Clear outfit", key="clear_outfit", on_click=clear_outfit, type="secondary")

        # ---- compatibility
        if scorer is not None:
            if len(outfit) < 2:
                st.caption("Add at least 2 pieces to see a compatibility score.")
            else:
                try:
                    result = scorer.score(outfit)
                    st.markdown(score_block(result["probability"]), unsafe_allow_html=True)
                except compat.MissingEmbeddings as exc:
                    names = ", ".join(item_info(i)[0][:30] for i in exc.missing)
                    st.warning("The model can only score pieces that have CLIP embeddings. "
                               f"Not scorable: {names}. Tick “Only pieces the model can score” below.")
        else:
            st.markdown('<span class="sc-pill-off">Live compatibility scoring: not enabled</span>',
                        unsafe_allow_html=True)
            st.caption("This is a visual outfit composer for now. See the Compatibility Model page for why.")
            if scorer_error:
                st.caption(f"Loader message: {scorer_error}")

    st.markdown("---")
    st.markdown('<div class="sc-section-kicker">ADD PIECES</div>', unsafe_allow_html=True)
    f1, f2 = st.columns([3, 1.6], vertical_alignment="bottom")
    query = f1.text_input("Search", placeholder="e.g. black boots, denim jacket", key="ob_q").strip()
    category = f2.selectbox("Category", category_options(), key="ob_cat",
                            format_func=lambda c: c.capitalize())
    only_embedded = st.checkbox("Only pieces the model can score", value=scorer is not None,
                                key="ob_emb",
                                help="Only ~68k catalog pieces have CLIP embeddings, which live scoring needs.")

    positions = filter_positions(category, query, True, only_embedded)
    st.caption(f"{len(positions):,} pieces match")
    if len(positions) == 0:
        st.info("Nothing matched these filters.")
        return
    page_no = pager("ob_page", len(positions), 8, (category, query, only_embedded))
    start = (page_no - 1) * 8
    ids = ITEMS.iloc[positions[start:start + 8]]["item_id"].tolist()
    product_grid(ids, "ob")


# =========================================================
# PAGE 5 - COMPATIBILITY MODEL
# =========================================================
def page_model():
    header("MODEL EXPERIENCE", "Compatibility Model",
           "A multimodal classifier that estimates whether a set of fashion pieces belongs together, "
           "using outfit-level metadata plus CLIP image embeddings.")

    # ---- metrics
    if PRED_PATH.exists():
        metrics, source_note = compute_metrics(), f"Computed from {len(load_predictions()):,} held-out test predictions"
    else:
        metrics, source_note = NOTED_METRICS, "As recorded in the project notes (predictions file not found)"
    accents = [PALETTE["pink"], PALETTE["purple"], PALETTE["lavender"], PALETTE["coral"], PALETTE["pink"]]
    for col, (label, value), accent in zip(st.columns(5), metrics.items(), accents):
        kpi(col, label, f"{value * 100:.1f}%", "Test set", accent)
    st.caption(source_note)

    st.markdown("---")
    left, right = st.columns([1.1, 1], gap="large")
    with left:
        st.markdown('<div class="sc-section-kicker">HOW IT WORKS</div>', unsafe_allow_html=True)
        st.header("Inputs and architecture")
        st.markdown(
            "- **1,028 input features** per outfit: 4 outfit-level metadata values "
            "(item count, unique categories, average category depth, average related tags), "
            "plus the **mean** and **standard deviation** of the 512-dim CLIP vectors "
            "(`openai/clip-vit-base-patch32`) of its pieces.\n"
            "- **Pipeline:** StandardScaler → MLP (512 → 256 → 128).\n"
            "- **Limitation:** the official source split is not item- or outfit-disjoint, so these "
            "scores should not be read as generalisation to unseen items."
        )
    with right:
        st.markdown('<div class="sc-section-kicker">LIVE SCORING STATUS</div>', unsafe_allow_html=True)
        st.header("Outfit scoring")
        scorer, report, scorer_error = get_scorer()
        if scorer is not None:
            best = report["best"]
            st.markdown('<span class="sc-pill-ok">Live scoring: enabled</span>', unsafe_allow_html=True)
            st.markdown(
                f"The feature pipeline was checked against the stored test predictions: "
                f"**{best['frac_within_tol']:.1%}** of {best['n_checked']} outfits reproduced the "
                f"saved probability (max difference {best['max_abs_diff']:.1e}). "
                "Use **Build Your Outfit** to score your own combinations."
            )
        else:
            st.markdown('<span class="sc-pill-off">Live scoring: disabled</span>', unsafe_allow_html=True)
            if report and not report.get("verified"):
                best = report["best"]
                st.markdown(
                    "The original feature-generation code was not found, and none of the candidate "
                    f"definitions reproduced the stored predictions (best match: "
                    f"{best['frac_within_tol']:.1%}). No score is shown rather than an unreliable one."
                )
            elif scorer_error:
                st.markdown(f"Verification passed but the model could not be loaded: `{scorer_error}`")
            else:
                st.markdown(
                    "The feature pipeline has not been verified yet. Run this once from the project "
                    "folder, then refresh:")
                st.code(".\\.venv\\Scripts\\python.exe compat.py --verify", language="powershell")

    # ---- distribution + test explorer (real stored predictions)
    if not PRED_PATH.exists():
        return
    preds = load_predictions()
    st.markdown("---")
    st.markdown('<div class="sc-section-kicker">EVIDENCE</div>', unsafe_allow_html=True)
    st.header("How the model separates the classes")
    plot = preds.assign(Actual=preds["actual_label"].map({1: "Compatible", 0: "Not compatible"}))
    hist = (
        alt.Chart(plot)
        .mark_bar(opacity=0.7)
        .encode(
            x=alt.X("compatibility_probability:Q", bin=alt.Bin(maxbins=25), title="Predicted compatibility probability"),
            y=alt.Y("count()", title="Outfits", stack=None),
            color=alt.Color("Actual:N", scale=alt.Scale(domain=["Compatible", "Not compatible"],
                                                         range=[PALETTE["pink"], PALETTE["purple"]]),
                            legend=alt.Legend(title=None, orient="top")),
        )
        .properties(height=280)
        .configure(background="transparent")
        .configure_view(strokeWidth=0)
        .configure_axis(labelColor=PALETTE["axis"], titleColor=PALETTE["axis"],
                        gridColor=PALETTE["tint_deep"], domainColor=PALETTE["tint_deep"],
                        tickColor=PALETTE["tint_deep"])
        .configure_legend(labelColor=PALETTE["axis"], titleColor=PALETTE["axis"])
    )
    st.altair_chart(hist)

    st.markdown('<div class="sc-section-kicker">TEST OUTFIT EXPLORER</div>', unsafe_allow_html=True)
    st.header("Browse real test predictions")
    st.caption("These are the model's stored predictions on held-out test outfits, not live scores.")
    if not SAMPLE_ITEMS_PATH.exists():
        st.info("compatibility_sample_items.csv not found, so outfit pieces can't be shown.")
        return
    outfits = load_test_outfits()
    choice = st.radio("Show", ["All", "Correct", "Incorrect"], horizontal=True, key="mx_filter")
    pool = preds if choice == "All" else preds[preds["prediction_result"] == choice]
    pool = pool[pool["sample_id"].astype(str).isin(outfits.keys())].reset_index(drop=True)
    if pool.empty:
        st.info("No test outfits match.")
        return

    def _shuffle():
        st.session_state.mx_idx = int(np.random.randint(1, len(pool) + 1))

    st.session_state.setdefault("mx_idx", 1)
    st.session_state.mx_idx = min(max(1, st.session_state.mx_idx), len(pool))
    c1, c2 = st.columns([1, 3], vertical_alignment="bottom")
    c1.button("Shuffle", key="mx_shuffle", on_click=_shuffle)
    c2.number_input(f"Outfit number (1–{len(pool):,})", min_value=1, max_value=len(pool),
                    key="mx_idx", step=1)
    row = pool.iloc[st.session_state.mx_idx - 1]
    ids = outfits[str(row["sample_id"])]
    actual = "Compatible" if row["actual_label"] == 1 else "Not compatible"
    predicted = "Compatible" if row["predicted_label"] == 1 else "Not compatible"
    k1, k2, k3 = st.columns(3)
    kpi(k1, "Actual label", actual, str(row["sample_id"]), PALETTE["purple"], small=True)
    kpi(k2, "Model probability", f"{row['compatibility_probability'] * 100:.1f}%",
        f"Predicted: {predicted}", PALETTE["pink"])
    kpi(k3, "Result", str(row["prediction_result"]), f"{len(ids)} pieces", PALETTE["coral"], small=True)
    st.write("")
    for start in range(0, len(ids), 6):
        cols = st.columns(6, gap="small")
        for col, item_id in zip(cols, ids[start:start + 6]):
            name, category, _ = item_info(item_id)
            col.markdown(thumb_html(item_id, small=True)
                         + f'<div class="sc-meta">{esc(name[:36])}</div>', unsafe_allow_html=True)


# =========================================================
# ROUTER
# =========================================================
{
    "Overview": page_overview,
    "Explore Closet": page_explore,
    "Smart Recommendations": page_recommendations,
    "Build Your Outfit": page_builder,
    "Compatibility Model": page_model,
}[page]()
