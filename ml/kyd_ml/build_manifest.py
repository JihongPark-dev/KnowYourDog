"""
Merge all downloaded sources into one de-duplicated, labeled manifest.

    python -m kyd_ml.build_manifest [--min-per-breed 15]

Outputs (in ml/data/):
  manifest.csv   one row per kept image: path, breed_id, split, source, license, url, md5, phash, w, h
  taxonomy.json  every class: id, name, kind, parents, origin, counts
  report.md      per-breed counts by source, thin breeds, duplicates removed, auto-created classes
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import imagehash
from PIL import Image, UnidentifiedImageError

from .sources import ALL_SOURCES
from .taxonomy import Taxonomy

DATA = Path(__file__).resolve().parents[1] / "data"
# When the same photo appears in several sources, keep the copy from the source listed first
# (cleanest license first). Stanford before dog.ceo because dog.ceo re-hosts Stanford photos.
SOURCE_PRIORITY = ["oxford", "wikimedia", "stanford", "dogceo", "fci"]
MIN_SIDE = 96


def split_for(md5: str) -> str:
    """Deterministic 80/10/10 split from the content hash (stable across rebuilds)."""
    bucket = int(md5[:8], 16) % 10
    return "test" if bucket == 0 else "val" if bucket == 1 else "train"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-per-breed", type=int, default=15, help="breeds below this are excluded from training (D-035)")
    ap.add_argument("--sources", default=",".join(SOURCE_PRIORITY))
    args = ap.parse_args()

    tax = Taxonomy(catalog=True)
    raw_root = DATA / "raw"
    wanted = [s for s in SOURCE_PRIORITY if s in args.sources.split(",")]

    seen_md5: dict[str, tuple[str, str]] = {}
    seen_phash: dict[str, tuple[str, str]] = {}
    rows: list[dict] = []
    skipped_labels: Counter[str] = Counter()
    dupes = Counter()
    label_conflicts = 0
    bad_images = 0

    for name in wanted:
        src = ALL_SOURCES[name](raw_root)
        if not src.root.exists():
            print(f"[{name}] not downloaded, skipping")
            continue
        n_before = len(rows)
        for rec in src.records():
            bid = tax.resolve(rec.raw_label)
            if bid is None:
                skipped_labels[f"{name}:{rec.raw_label}"] += 1
                continue
            data = rec.path.read_bytes()
            md5 = hashlib.md5(data).hexdigest()
            if md5 in seen_md5:
                dupes[name] += 1
                label_conflicts += seen_md5[md5][1] != bid
                continue
            try:
                with Image.open(rec.path) as im:
                    im = im.convert("RGB")
                    w, h = im.size
                    if min(w, h) < MIN_SIDE:
                        bad_images += 1
                        continue
                    ph = str(imagehash.phash(im))
            except (UnidentifiedImageError, OSError):
                bad_images += 1
                continue
            if ph in seen_phash:
                dupes[name] += 1
                label_conflicts += seen_phash[ph][1] != bid
                continue
            seen_md5[md5] = (name, bid)
            seen_phash[ph] = (name, bid)
            rows.append(
                {
                    "path": str(rec.path.relative_to(DATA)),
                    "breed_id": bid,
                    "split": split_for(md5),
                    "source": name,
                    "license": rec.license,
                    "url": rec.url,
                    "md5": md5,
                    "phash": ph,
                    "w": w,
                    "h": h,
                }
            )
        print(f"[{name}] kept {len(rows) - n_before} images, {dupes[name]} duplicates dropped")

    counts = Counter(r["breed_id"] for r in rows)
    by_source: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        by_source[r["breed_id"]][r["source"]] += 1

    DATA.mkdir(parents=True, exist_ok=True)
    with open(DATA / "manifest.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["path"])
        w.writeheader()
        w.writerows(rows)

    taxonomy_out = []
    for b in sorted(tax.breeds.values(), key=lambda b: b.id):
        taxonomy_out.append(
            {
                "id": b.id,
                "name": b.name,
                "kind": b.kind,
                "parents": list(b.parents),
                "origin": b.origin,
                "count": counts.get(b.id, 0),
                "trainable": counts.get(b.id, 0) >= args.min_per_breed,
            }
        )
    (DATA / "taxonomy.json").write_text(json.dumps(taxonomy_out, indent=1))

    trainable = [t for t in taxonomy_out if t["trainable"]]
    thin = sorted((t for t in taxonomy_out if 0 < t["count"] < args.min_per_breed), key=lambda t: t["count"])
    missing = [t for t in taxonomy_out if t["count"] == 0]
    lines = [
        "# Dataset report",
        "",
        f"- Images kept: **{len(rows)}** (duplicates dropped: {sum(dupes.values())}, "
        f"of which label conflicts: {label_conflicts}; unreadable/too small: {bad_images})",
        f"- Classes with data: {sum(1 for t in taxonomy_out if t['count'])} · "
        f"trainable (≥{args.min_per_breed}): **{len(trainable)}** · thin: {len(thin)} · no data: {len(missing)}",
        f"- Split sizes: {dict(Counter(r['split'] for r in rows))}",
        "",
        "## Per-breed counts",
        "",
        "| breed | total | " + " | ".join(SOURCE_PRIORITY) + " |",
        "|---|---|" + "---|" * len(SOURCE_PRIORITY),
    ]
    for t in sorted(taxonomy_out, key=lambda t: -t["count"]):
        if t["count"]:
            s = by_source[t["id"]]
            lines.append(f"| {t['id']} | {t['count']} | " + " | ".join(str(s.get(x, "")) for x in SOURCE_PRIORITY) + " |")
    lines += ["", f"## Thin breeds (< {args.min_per_breed}) — fill with `python -m kyd_ml.fetch_wikimedia`", ""]
    lines += [f"- {t['id']}: {t['count']}" for t in thin]
    lines += ["", "## Known breeds with no images yet", ""] + [f"- {t['id']} ({t['kind']})" for t in missing]
    lines += ["", "## Auto-created classes (review names; add aliases in taxonomy.py if they duplicate a breed)", ""]
    lines += [f"- {b.id}" for b in tax.breeds.values() if b.origin == "auto"]
    lines += ["", "## Skipped source labels", ""] + [f"- {k}: {v}" for k, v in skipped_labels.most_common()]
    (DATA / "report.md").write_text("\n".join(lines) + "\n")

    print(f"\n{len(rows)} images · {len(trainable)} trainable classes · report: {DATA / 'report.md'}")


if __name__ == "__main__":
    main()
