"""Compatibility model helpers for The Smart Closet.

The trained model (models/best_multimodal_mlp.pkl) expects 1028 features:
4 outfit-level metadata features + 512 CLIP mean + 512 CLIP std.

The original training code for these features was NOT found in the project,
so this module does NOT trust any single formula. Instead it tries a small
grid of plausible definitions (std ddof, which items the metadata is computed
over, which category column, re-normalisation) and checks each one against the
4,000 stored test predictions (outputs/compatibility_test_predictions.csv).

Live scoring in the app is enabled ONLY if one definition reproduces the stored
probabilities. Run:

    python compat.py --verify

The result is saved to outputs/compat_verification.json.
"""
from __future__ import annotations

import argparse
import itertools
import json
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "best_multimodal_mlp.pkl"
FEATURES_PATH = BASE_DIR / "models" / "feature_columns.pkl"
EMB_PATH = BASE_DIR / "outputs" / "clip_embeddings" / "item_clip_embeddings.npy"
EMB_IDS_PATH = BASE_DIR / "outputs" / "clip_embeddings" / "item_clip_ids.csv"
PRED_PATH = BASE_DIR / "outputs" / "compatibility_test_predictions.csv"
VERIFY_PATH = BASE_DIR / "outputs" / "compat_verification.json"

META_NAMES = ["item_count", "unique_categories", "avg_category_depth", "avg_related_tags"]


def find_processed_dir() -> Path:
    for cand in (BASE_DIR / "data" / "data" / "processed", BASE_DIR / "data" / "processed"):
        if (cand / "staging" / "items.csv").exists():
            return cand
    return BASE_DIR / "data" / "data" / "processed"


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------
def load_model():
    import joblib

    return joblib.load(MODEL_PATH)


def load_feature_columns() -> list[str]:
    import pickle

    with open(FEATURES_PATH, "rb") as f:
        cols = pickle.load(f)
    return [str(c) for c in list(cols)]


class EmbeddingStore:
    """Item CLIP vectors, memory-mapped (68k x 512 float32)."""

    def __init__(self, emb_path: Path = EMB_PATH, ids_path: Path = EMB_IDS_PATH):
        self.matrix = np.load(emb_path, mmap_mode="r")
        ids = pd.read_csv(ids_path, dtype={"item_id": str})["item_id"].astype(str).tolist()
        if len(ids) != self.matrix.shape[0]:
            raise ValueError(
                f"Embedding rows ({self.matrix.shape[0]}) != ids ({len(ids)})."
            )
        self.index = {item_id: row for row, item_id in enumerate(ids)}

    def has(self, item_id) -> bool:
        return str(item_id) in self.index

    def ids(self):
        return self.index.keys()


def load_item_meta(processed_dir: Path | None = None) -> pd.DataFrame:
    processed_dir = processed_dir or find_processed_dir()
    df = pd.read_csv(
        processed_dir / "staging" / "items.csv",
        usecols=["item_id", "category_id", "semantic_category",
                 "category_path_depth", "related_tag_count"],
        dtype={"item_id": str},
    )
    return df.drop_duplicates("item_id").set_index("item_id")


# --------------------------------------------------------------------------
# Feature construction (candidate definitions)
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Variant:
    ddof: int = 0                      # std: population (0) or sample (1)
    scope: str = "all"                 # metadata over "all" items or only "embedded" ones
    cat_col: str = "semantic_category"  # what "unique_categories" counts
    renorm: bool = False               # re-L2-normalise vectors before mean/std


ALL_VARIANTS = [
    Variant(d, s, c, r)
    for d, s, c, r in itertools.product(
        (0, 1), ("all", "embedded"), ("semantic_category", "category_id"), (False, True)
    )
]


def map_feature_columns(columns: list[str]):
    """Turn column names into ('meta', name) / ('mean'|'std', index) specs."""
    spec, seen = [], set()
    for name in columns:
        if name in META_NAMES:
            spec.append(("meta", name))
            continue
        low = name.lower()
        nums = re.findall(r"\d+", name)
        stat = "mean" if "mean" in low else "std" if "std" in low else None
        if "clip" in low and stat and len(nums) == 1:
            spec.append((stat, int(nums[0])))
            continue
        raise ValueError(f"Unrecognised feature column name: {name!r}")
    for kind in ("mean", "std"):
        idx = sorted(i for k, i in spec if k == kind)
        seen.add((kind, tuple(idx) == tuple(range(512))))
    if (("mean", True) not in seen) or (("std", True) not in seen):
        raise ValueError("CLIP mean/std columns do not cover indices 0..511.")
    return spec


def build_feature_vector(item_ids, meta: pd.DataFrame, store: EmbeddingStore,
                         spec, variant: Variant):
    """Return a (1028,) vector in the model's column order, or None if no embeddings."""
    ids = [str(i) for i in item_ids]
    avail = [i for i in ids if i in store.index]
    if not avail:
        return None
    vecs = np.asarray(store.matrix[[store.index[i] for i in avail]], dtype=np.float64)
    if variant.renorm:
        vecs = vecs / np.clip(np.linalg.norm(vecs, axis=1, keepdims=True), 1e-12, None)
    mean = vecs.mean(axis=0)
    n = len(vecs)
    std = vecs.std(axis=0, ddof=variant.ddof) if n - variant.ddof > 0 else np.zeros(vecs.shape[1])

    meta_ids = avail if variant.scope == "embedded" else ids
    m = meta.reindex(meta_ids)
    meta_vals = {
        "item_count": float(len(meta_ids)),
        "unique_categories": float(m[variant.cat_col].nunique()),
        "avg_category_depth": float(m["category_path_depth"].mean()),
        "avg_related_tags": float(m["related_tag_count"].mean()),
    }
    out = np.empty(len(spec), dtype=np.float64)
    for k, (kind, key) in enumerate(spec):
        out[k] = meta_vals[key] if kind == "meta" else (mean if kind == "mean" else std)[key]
    return np.nan_to_num(out)


def positive_index(model) -> int:
    return list(model.classes_).index(1)


# --------------------------------------------------------------------------
# Verification against stored test predictions
# --------------------------------------------------------------------------
def verify(n_samples: int = 600, seed: int = 42, tol: float = 1e-3, verbose: bool = True):
    t0 = time.time()
    processed = find_processed_dir()
    model, columns = load_model(), load_feature_columns()
    spec = map_feature_columns(columns)
    store, meta = EmbeddingStore(), load_item_meta(processed)
    preds = pd.read_csv(PRED_PATH)

    sample_ids = set(preds["sample_id"].astype(str))
    rows = pd.read_csv(
        processed / "staging" / "compatibility_sample_items.csv",
        usecols=["sample_id", "position", "item_id"], dtype={"item_id": str, "sample_id": str},
    )
    rows = rows[rows["sample_id"].isin(sample_ids)].sort_values(["sample_id", "position"])
    groups = rows.groupby("sample_id")["item_id"].apply(list)

    chosen = preds[preds["sample_id"].astype(str).isin(groups.index)].sample(
        n=min(n_samples, len(preds)), random_state=seed
    )
    pos = positive_index(model)
    results = []
    for variant in ALL_VARIANTS:
        X, ref = [], []
        for _, r in chosen.iterrows():
            vec = build_feature_vector(groups[str(r["sample_id"])], meta, store, spec, variant)
            if vec is not None:
                X.append(vec)
                ref.append(r["compatibility_probability"])
        if not X:
            continue
        p = model.predict_proba(np.vstack(X))[:, pos]
        ref = np.asarray(ref)
        diff = np.abs(p - ref)
        results.append({
            "variant": asdict(variant),
            "n_checked": int(len(ref)),
            "frac_within_tol": float((diff < tol).mean()),
            "max_abs_diff": float(diff.max()),
            "mean_abs_diff": float(diff.mean()),
            "label_agreement": float(((p >= 0.5) == (ref >= 0.5)).mean()),
        })
        if verbose:
            print(variant, f"-> within tol: {results[-1]['frac_within_tol']:.1%}, "
                           f"mean |diff|: {results[-1]['mean_abs_diff']:.2e}")

    results.sort(key=lambda r: (-r["frac_within_tol"], r["mean_abs_diff"]))
    best = results[0]
    verified = best["frac_within_tol"] >= 0.99 and best["label_agreement"] >= 0.99
    report = {
        "verified": bool(verified),
        "tolerance": tol,
        "n_requested": int(n_samples),
        "best": best,
        "top_candidates": results[:4],
        "n_features": len(columns),
        "first_columns": columns[:6],
        "seconds": round(time.time() - t0, 1),
    }
    VERIFY_PATH.parent.mkdir(parents=True, exist_ok=True)
    VERIFY_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if verbose:
        print("\nVERIFIED" if verified else "\nNOT VERIFIED - live scoring stays disabled")
        print(json.dumps(best, indent=2))
        print("Saved:", VERIFY_PATH)
    return report


def load_verification():
    if not VERIFY_PATH.exists():
        return None
    try:
        return json.loads(VERIFY_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


# --------------------------------------------------------------------------
# Live scoring (only usable after a successful verification)
# --------------------------------------------------------------------------
class MissingEmbeddings(Exception):
    def __init__(self, missing):
        super().__init__("Some items have no CLIP embedding.")
        self.missing = missing


class CompatScorer:
    def __init__(self, model, columns, store, meta, variant: Variant):
        self.model, self.store, self.meta, self.variant = model, store, meta, variant
        self.spec = map_feature_columns(columns)
        self.pos = positive_index(model)

    def score(self, item_ids) -> dict:
        ids = [str(i) for i in item_ids]
        if len(ids) < 2:
            raise ValueError("An outfit needs at least 2 items.")
        missing = [i for i in ids if i not in self.store.index]
        if missing:
            raise MissingEmbeddings(missing)
        vec = build_feature_vector(ids, self.meta, self.store, self.spec, self.variant)
        prob = float(self.model.predict_proba(vec.reshape(1, -1))[0, self.pos])
        return {"probability": prob, "label": int(prob >= 0.5), "n_items": len(ids)}


def build_scorer(meta: pd.DataFrame | None = None):
    """Return (scorer, report). scorer is None unless verification passed."""
    report = load_verification()
    if not report or not report.get("verified"):
        return None, report
    variant = Variant(**report["best"]["variant"])
    meta = meta if meta is not None else load_item_meta()
    return CompatScorer(load_model(), load_feature_columns(), EmbeddingStore(), meta, variant), report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true", help="check feature pipeline vs stored predictions")
    ap.add_argument("--n", type=int, default=600)
    args = ap.parse_args()
    if args.verify:
        verify(n_samples=args.n)
    else:
        ap.print_help()
