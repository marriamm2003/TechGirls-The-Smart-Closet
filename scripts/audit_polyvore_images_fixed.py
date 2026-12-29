"""
Smart Closet - audit of the Polyvore image archive (read-only, nothing is extracted).

Install once (Windows, Command Prompt):   py -m pip install pillow
Run from the project root:                 python scripts/audit_polyvore_images_fixed.py

The script must stay in the repository's scripts/ folder. The raw Polyvore files are not
committed to Git: copy them into data/raw/polyvore/ locally before running the audit.
Raw inputs are only read from data/raw/polyvore/.
Generated outputs are written to data/processed/image_audit/.

Expected layout:
  data/raw/polyvore/images.zip
  data/raw/polyvore/polyvore_item_metadata.json
  data/raw/polyvore/nondisjoint/{train,valid,test}.json
  data/raw/polyvore/nondisjoint/compatibility_{train,valid,test}.txt

Outputs (in data/processed/image_audit/):
  image_audit_report.txt    the report
  image_index.csv           item_id -> path inside the ZIP
  missing_item_ids.txt      used item IDs with no image
  image_contact_sheet.jpg   sample images grouped by category
"""
# ----------------------------- CONFIGURATION ---------------------------------
from pathlib import Path

# Repository root: the parent of the scripts/ folder that holds this file. It does not
# depend on the current working directory or on the (uncommitted) raw data.
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
_missing = [name for name in ("app.py", "README.md") if not (PROJECT_DIR / name).is_file()]
if SCRIPT_DIR.name != "scripts" or _missing:
    raise RuntimeError(
        f"Cannot confirm the repository root: {PROJECT_DIR}\n"
        f"Script folder: {SCRIPT_DIR} (expected a folder named 'scripts')\n"
        f"Missing at the root: {', '.join(_missing) or 'nothing'}\n"
        "Keep this script at <repository>/scripts/audit_polyvore_images_fixed.py, "
        "with app.py and README.md in <repository>."
    )
POLYVORE_DIR = PROJECT_DIR / "data" / "raw" / "polyvore"
SPLIT_DIR = POLYVORE_DIR / "nondisjoint"
METADATA_PATH = POLYVORE_DIR / "polyvore_item_metadata.json"
ZIP_PATH = POLYVORE_DIR / "images.zip"  # Change this if images.zip is stored elsewhere
OUTPUT_DIR = PROJECT_DIR / "data" / "processed" / "image_audit"
SAMPLE_SIZE = 500  # Random images to fully decode (minimum 200)
SEED = 42
# -----------------------------------------------------------------------------

import csv
import io
import json
import random
import re
import statistics
import sys
import zipfile
import zlib
from collections import Counter, defaultdict

try:
    from PIL import Image, ImageDraw, ImageOps
except ImportError:
    sys.exit("Pillow is not installed. Run:  py -m pip install pillow")

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tif", ".tiff"}
SPLITS = ["train", "valid", "test"]
LINES = []


def say(text=""):
    LINES.append(str(text))
    print(str(text).encode("ascii", "replace").decode())


def heading(text):
    say()
    say("=" * 72)
    say(text)
    say("=" * 72)


def pct(a, b):
    return f"{100 * a / b:.2f}%" if b else "n/a"


def mb(n):
    return f"{n / 1024**2:,.1f} MB"


def load_json(path):
    if not path.is_file():
        sys.exit(f"Missing file: {path}\nCheck the path settings at the top of the script.")
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        sys.exit(f"{path} is not valid JSON: {e}")


def map_names(images, known_ids, token):
    """Try explicit rules in order. Returns {zip_name: (item_id, rule)}."""
    result = {}
    for info in images:
        parts = info.filename.replace("\\", "/").split("/")
        stem = parts[-1].rsplit(".", 1)[0]
        parent = parts[-2] if len(parts) > 1 else ""
        if stem in known_ids:
            result[info.filename] = (stem, "R1: file name (without extension) = item_id")
        elif stem in token:
            result[info.filename] = (token[stem], "R2: file name = setid_index")
        elif f"{parent}_{stem}" in token:
            result[info.filename] = (token[f"{parent}_{stem}"], "R3: folder = set_id, name = index")
        # Ambiguous substring matches are deliberately NOT accepted automatically.
        # Review unmatched names and add a strict, evidence-based rule if needed.
    return result


def read_image(zf, info):
    """Decode one image fully. Returns (details, None) or (None, error)."""
    try:
        data = zf.read(info)                     # also checks the CRC
        with Image.open(io.BytesIO(data)) as im:
            details = {"format": im.format, "width": im.width, "height": im.height,
                       "mode": im.mode, "bytes": info.file_size}
            im.load()                            # catches truncated files
        return details, None
    except (zipfile.BadZipFile, zlib.error, OSError, ValueError, SyntaxError,
            RuntimeError, NotImplementedError, Image.DecompressionBombError) as e:
        return None, f"{type(e).__name__}: {e}"


def main():
    if not ZIP_PATH.is_file():
        sys.exit(f"ZIP not found: {ZIP_PATH}\nEdit ZIP_PATH at the top of the script.")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)

    print("Loading metadata and outfits...")
    meta = load_json(METADATA_PATH)
    outfits = {s: load_json(SPLIT_DIR / f"{s}.json") for s in SPLITS}
    split_ids = {s: {str(i["item_id"]) for o in outfits[s] for i in o["items"]} for s in SPLITS}
    used = set().union(*split_ids.values())
    known = set(meta) | used
    token = {f"{o['set_id']}_{i['index']}": str(i["item_id"])
             for s in SPLITS for o in outfits[s] for i in o["items"]}

    try:
        zf = zipfile.ZipFile(ZIP_PATH)
    except (zipfile.BadZipFile, OSError) as e:
        sys.exit(f"Cannot open the ZIP (incomplete download?): {e}")

    entries = zf.infolist()
    dirs = [e for e in entries if e.is_dir()]
    files = [e for e in entries if not e.is_dir()]
    junk = [e for e in files if "__MACOSX" in e.filename
            or e.filename.split("/")[-1].startswith("._")
            or e.filename.split("/")[-1] in {".DS_Store", "Thumbs.db"}]
    junk_names = {e.filename for e in junk}
    clean = [e for e in files if e.filename not in junk_names]
    ext = lambda e: Path(e.filename).suffix.lower()
    images = [e for e in clean if ext(e) in IMAGE_EXT]
    others = [e for e in clean if ext(e) not in IMAGE_EXT]

    mapping = map_names(images, known, token)
    by_id = defaultdict(list)
    for info in images:
        if info.filename in mapping:
            by_id[mapping[info.filename][0]].append(info)
    image_ids = set(by_id)
    unmatched = [e.filename for e in images if e.filename not in mapping]
    dup_ids = {k: v for k, v in by_id.items() if len(v) > 1}
    missing = sorted(used - image_ids)

    heading("1. Archive Summary")
    say(f"ZIP path                : {ZIP_PATH}")
    say(f"ZIP size                : {mb(ZIP_PATH.stat().st_size)}")
    say(f"Total entries           : {len(entries):,}")
    say(f"Directory entries       : {len(dirs):,}")
    say(f"Image files (by ext.)   : {len(images):,}")
    say(f"Other files             : {len(others):,}")
    say(f"System junk files       : {len(junk):,}")
    say(f"Compressed total        : {mb(sum(e.compress_size for e in files))}")
    say(f"Uncompressed total      : {mb(sum(e.file_size for e in files))}")
    say(f"Zero-byte image files   : {sum(e.file_size == 0 for e in images):,}")
    repeated = sum(c - 1 for c in Counter(e.filename for e in entries).values())
    say(f"Repeated entry names    : {repeated:,}")

    heading("2. Archive Structure")
    say("Image extensions:")
    for k, v in Counter(Path(e.filename).suffix for e in images).most_common():
        say(f"  {k:8s} {v:,}")
    say("Folders containing images (top 15), and their depth:")
    folders = Counter(e.filename.rsplit("/", 1)[0] if "/" in e.filename else "(root)" for e in images)
    say(f"  distinct folders: {len(folders):,}")
    for k, v in folders.most_common(15):
        depth = 0 if k == "(root)" else k.count("/") + 1
        say(f"  depth {depth}  {k}  ({v:,} images)")
    say("File name patterns (# = run of digits):")
    for k, v in Counter(re.sub(r"\d+", "#", e.filename) for e in images).most_common(10):
        say(f"  {v:>9,}  {k}")
    say("Example entries (first 15 and 25 random):")
    for e in images[:15] + rng.sample(images, min(25, len(images))):
        say(f"  {e.filename}")
    if others:
        say("Non-image files (up to 20):")
        for e in others[:20]:
            say(f"  {e.filename}  ({e.file_size:,} bytes)")

    print("Decoding sample images...")
    size = max(200, SAMPLE_SIZE)
    sample = rng.sample(images, min(size, len(images)))
    results, bad = [], []
    for info in sample:
        details, error = read_image(zf, info)
        if details:
            results.append(details)
        else:
            bad.append((info.filename, error))

    heading("3. Image Integrity")
    say(f"Random sample decoded   : {len(sample):,} of {len(images):,} (seed {SEED})")
    say(f"Valid                   : {len(results):,} ({pct(len(results), len(sample))})")
    say(f"Corrupted / unreadable  : {len(bad):,}")
    for name, error in bad[:20]:
        say(f"  {name}: {error}")
    say(f"Unsupported (non-image extension) files in archive: {len(others):,}")
    if results:
        for key in ("width", "height", "bytes"):
            vals = [r[key] for r in results]
            say(f"{key:8s} min {min(vals):,} | median {statistics.median(vals):,.0f} | max {max(vals):,}")
        say(f"Formats     : {dict(Counter(r['format'] for r in results))}")
        say(f"Color modes : {dict(Counter(r['mode'] for r in results))}")
        small = sum(min(r["width"], r["height"]) < 224 for r in results)
        say(f"Shorter side below 224 px (will be upscaled): {small:,} ({pct(small, len(results))})")
    say("Note: only the random sample was fully decoded; mapped non-empty files are provisional until their use-time decode.")

    heading("4. Item ID Mapping Results")
    say("Mapping rules used:")
    for k, v in Counter(rule for _, rule in mapping.values()).most_common():
        say(f"  {v:>9,}  {k}")
    say(f"Item IDs in metadata              : {len(meta):,}")
    say(f"Item IDs used in outfit splits    : {len(used):,}")
    say(f"Image files in archive            : {len(images):,}")
    say(f"Unique image item IDs             : {len(image_ids):,}")
    say(f"Used item IDs matched             : {len(used & image_ids):,}")
    say(f"Used item IDs missing an image    : {len(missing):,}")
    say(f"Unmatched image file names        : {len(unmatched):,}")
    say(f"Item IDs with more than one image : {len(dup_ids):,}")
    differ = sum(len({(e.CRC, e.file_size) for e in v}) > 1 for v in dup_ids.values())
    say(f"  ...of which contents differ     : {differ:,}")
    say(f"Metadata IDs with an image        : {pct(len(set(meta) & image_ids), len(meta))}")
    say(f"Used IDs with an image            : {pct(len(used & image_ids), len(used))}")
    content = defaultdict(set)
    for item, infos in by_id.items():
        for e in infos:
            content[(e.CRC, e.file_size)].add(item)
    same = [g for g in content.values() if len(g) > 1]
    say("Possible identical images under different item IDs (same size and CRC32):")
    say(f"  groups {len(same):,} | item IDs involved {sum(map(len, same)):,} | "
        f"largest group {max(map(len, same), default=0):,}")
    say("  A very large group may be a placeholder picture: open a few to check.")

    # Only files that are non-empty count as usable
    usable = {k for k, v in by_id.items() if any(e.file_size > 0 for e in v)}
    heading("5. Image Coverage by Split")
    say(f"{'split':10s}{'item IDs':>12s}{'with image':>12s}{'coverage':>10s}{'complete outfits':>26s}")
    for name, ids in [(s, split_ids[s]) for s in SPLITS] + [("all", used)]:
        group = [o for s in SPLITS if name in (s, "all") for o in outfits[s]]
        full = sum(all(str(i["item_id"]) in usable for i in o["items"]) for o in group)
        say(f"{name:10s}{len(ids):>12,}{len(ids & usable):>12,}{pct(len(ids & usable), len(ids)):>10s}"
            f"{f'{full:,} / {len(group):,} ({pct(full, len(group))})':>26s}")
    say("A complete outfit has an image for every item.")

    # ---- visual samples: spread across semantic categories ----
    groups = defaultdict(list)
    for item in sorted(used & usable):
        if item in meta:
            groups[meta[item]["semantic_category"]].append(item)
    for g in groups.values():
        rng.shuffle(g)
    chosen, round_no = [], 0
    while len(chosen) < 22 and any(len(g) > round_no for g in groups.values()):
        chosen += [(c, g[round_no]) for c, g in sorted(groups.items()) if len(g) > round_no]
        round_no += 1
    chosen.sort()

    heading("6. Visual Sample Validation")
    say(f"{len(chosen)} mapped items, spread across categories.")
    thumbs = defaultdict(list)
    for category, item in chosen:
        info = next(e for e in by_id[item] if e.file_size > 0)
        details, error = read_image(zf, info)
        m = meta[item]
        say()
        say(f"item_id           : {item}")
        say(f"archive path      : {info.filename}")
        say(f"planned path      : data/interim/images/{item}{ext(info)}")
        say(f"url_name          : {m['url_name']}")
        say(f"semantic_category : {category}")
        say(f"category_id       : {m['category_id']}")
        if details:
            say(f"size / validity   : {details['width']} x {details['height']} / VALID")
            with Image.open(io.BytesIO(zf.read(info))) as im:
                im = ImageOps.exif_transpose(im).convert("RGBA")
                im.thumbnail((160, 160))
                tile = Image.new("RGB", (170, 190), "white")
                tile.paste(im, ((170 - im.width) // 2, 5), im)
                ImageDraw.Draw(tile).text((8, 172), item, fill="black")
                thumbs[category].append(tile)
        else:
            say(f"validity          : INVALID ({error})")
    say()
    say("Check by eye that each picture matches its url_name. A file name match alone does not prove it.")
    if thumbs:
        cols = max(map(len, thumbs.values()))
        sheet = Image.new("RGB", (170 * cols, 214 * len(thumbs)), "white")
        for row, (category, tiles) in enumerate(sorted(thumbs.items())):
            ImageDraw.Draw(sheet).text((8, 214 * row + 6), category.upper(), fill="black")
            for col, tile in enumerate(tiles):
                sheet.paste(tile, (170 * col, 214 * row + 22))
        sheet.save(OUTPUT_DIR / "image_contact_sheet.jpg", quality=90)
        say("Contact sheet saved: image_contact_sheet.jpg")

    heading("7. Missing and Unmatched Images")
    say(f"Used item IDs without a usable image: {len(used - usable):,} (full list of unmapped IDs in missing_item_ids.txt)")
    say("Missing by semantic category:")
    for k, v in Counter(meta.get(i, {}).get("semantic_category", "not in metadata")
                        for i in used - usable).most_common():
        say(f"  {k:18s}{v:,}")
    say(f"Examples: {sorted(used - usable)[:15]}")
    say(f"Unmatched image file names: {len(unmatched):,}")
    for name in unmatched[:20]:
        say(f"  {name}")
    (OUTPUT_DIR / "missing_item_ids.txt").write_text("\n".join(missing), encoding="utf-8")
    with open(OUTPUT_DIR / "image_index.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["item_id", "zip_member", "bytes", "mapping_rule", "splits"])
        for info in images:
            if info.filename in mapping:
                item, rule = mapping[info.filename]
                writer.writerow([item, info.filename, info.file_size, rule.split(":")[0],
                                 "|".join(s for s in SPLITS if item in split_ids[s])])

    need_bytes = sum(min(e.file_size for e in by_id[i]) for i in used & usable)
    heading("8. Recommended Extraction Structure")
    say("data/")
    say("  raw/polyvore/images.zip          original, never modified")
    say("  interim/images/<item_id>.<ext>   only if extraction is needed")
    say("  processed/image_index.csv        item_id -> ZIP member")
    say("  processed/embeddings/            one vector per item_id")
    say()
    say(f"Extracting every file needs about {mb(sum(e.file_size for e in files))};")
    say(f"extracting one image per used item needs about {mb(need_bytes)} (plus file system overhead).")
    say("Recommended: keep the ZIP and read images from it through image_index.csv while embedding.")
    say("It uses no extra disk. Extract only the subset that the Streamlit app must display.")
    say("Extracted folders load faster in other tools but hundreds of thousands of small files are")
    say("slow to create, copy and virus-scan on Windows.")

    heading("9. Machine Learning Feasibility")
    n = len(used & usable)
    say(f"Images to embed for full coverage: {n:,}")
    say(f"Embedding storage (float32): 512-d CLIP ViT-B/32 = {mb(n * 512 * 4)}; "
        f"2048-d ResNet-50 = {mb(n * 2048 * 4)}")
    say("Run time depends on your hardware. Time 1,000 images first, then multiply.")
    for rate in (10, 100, 500):
        say(f"  if you measure {rate:>3} images/second: {n / rate / 3600:.1f} hours")

    # Five-day subset, sized from the real compatibility files
    needed, lines_used = set(), []
    for s, k in (("train", 10000), ("valid", 2000), ("test", 4000)):
        path = SPLIT_DIR / f"compatibility_{s}.txt"
        if not path.is_file():
            say(f"(compatibility_{s}.txt not found: subset size for this split not computed)")
            continue
        rows = [line.split() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        picked = []
        for label in ("1", "0"):
            pool = [r for r in rows if r[0] == label
                    and all(token.get(t) in usable for t in r[1:])]
            picked += rng.sample(pool, min(k // 2, len(pool)))
        needed |= {token[t] for r in picked for t in r[1:]}
        lines_used.append(f"{s} {len(picked):,}")
    if needed:
        say(f"Suggested subset (balanced samples: {', '.join(lines_used)}) needs {len(needed):,} images.")
        say("Fill-in-the-blank items for that subset must be added separately.")
    else:
        say("No compatibility sample has all its images, so no subset could be built.")
    say()
    say("Do not train a vision model from scratch: use a pretrained CLIP or ResNet as a fixed encoder,")
    say("then train a small scorer on embeddings + semantic category.")
    say("Label leakage - never use as features: item IDs, outfit IDs, <set_id>_<index> tokens,")
    say("candidate order or file order. In Fill-in-the-Blank, identify the correct answer by set_id,")
    say("then shuffle the candidates. Shuffle compatibility rows (positives come first).")
    say("Nondisjoint split: items (not whole outfit IDs) are shared between splits, so scores")
    say("do not show performance on unseen items. Also check that compatibility negatives cannot be")
    say("spotted by shortcuts such as item popularity.")

    heading("10. Final Project Recommendation")
    coverage = 100 * len(used & usable) / len(used)
    say(f"Usable image coverage of used item IDs: {coverage:.2f}%  (bad in sample: {len(bad)} of {len(sample)})")
    if coverage >= 90:
        say("Scenario A (excellent): go ahead with the visual model. Use the subset first, then scale.")
        say("Compatibility + Fill-in-the-Blank + item-to-item search by image similarity.")
    elif coverage >= 50:
        say("Scenario B (moderate): use only samples and questions whose items all have images,")
        say("report how many were dropped, compare against a category/text baseline on the same subset.")
    else:
        say("Scenario C (poor): check the download and the mapping first. Otherwise build a text +")
        say("category baseline with co-occurrence recommendations; show images only where they exist.")
    say("Before deciding, confirm the contact sheet pictures match their names.")
    say("Usage: the dataset README says the authors do not own the image copyright and provide the")
    say("data for research and education only. Do not publish the images in a public app.")

    (OUTPUT_DIR / "image_audit_report.txt").write_text("\n".join(LINES), encoding="utf-8")
    print(f"\nReport saved to {OUTPUT_DIR / 'image_audit_report.txt'}")
    zf.close()


if __name__ == "__main__":
    main()