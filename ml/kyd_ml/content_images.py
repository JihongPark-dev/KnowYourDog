"""App-size images, delivered over the air instead of bundled in the app (D-036).

    python -m kyd_ml.content_images build --set recipes      # images_raw/<id>.jpg → ml/dist/content/images/recipes/
    python -m kyd_ml.content_images build --set food
    python -m kyd_ml.content_images build --set recipes --records   # also write each recipe's `image` record

Each original (git-ignored, in the set's images_raw/) becomes a SIZE×SIZE WebP with no metadata, named
`<id>.<sha12>.webp` (sha256 of the WebP bytes), so files are immutable like the JSON content and the app can cache
them forever. An older version of the same id is removed from the output folder.

Where each set came from (generator, plan, terms) lives in SETS below; the date made is the original file's
modified time (saved from the generator on the day it was made). `--records` (recipes only) writes into
ml/recipes/recipes/<id>.json:
    "image": {"url": "content/images/recipes/<id>.<sha12>.webp", "license": "ai_illustration",
              "generator": "Google Flow", "terms_url": "…", "generated_on": "YYYY-MM-DD"}
`url` is relative to the content base URL (the same base that holds manifest.json).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
from datetime import date
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "ml" / "dist" / "content" / "images"
RECIPES = REPO / "ml" / "recipes" / "recipes"
SIZE, QUALITY = 640, 82
FLOW_TERMS = "https://support.google.com/flow/answer/16353333"

SETS = {
    "recipes": {"raw": REPO / "ml" / "recipes" / "images_raw", "generator": "Google Flow", "plan": "free",
                "terms_url": FLOW_TERMS},
    "food": {"raw": REPO / "ml" / "food" / "images_raw", "generator": "Google Flow", "plan": "free",
             "terms_url": FLOW_TERMS},
}
ID_RE = re.compile(r"^[a-z0-9_]+$")


def to_webp(src: Path, size: int = SIZE, quality: int = QUALITY) -> bytes:
    """Centre-crop to a square, resize, encode as WebP without EXIF or other metadata."""
    with Image.open(src) as im:
        im = im.convert("RGB")
        w, h = im.size
        s = min(w, h)
        im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
        im = im.resize((size, size), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "WEBP", quality=quality, method=6)
    return buf.getvalue()


def made_on(src: Path) -> str:
    return date.fromtimestamp(src.stat().st_mtime).isoformat()


def build_set(name: str, raw: Path, out: Path) -> dict[str, dict]:
    """Write <id>.<sha12>.webp for every <id>.jpg|png in raw; returns {id: {url, bytes, generated_on}}."""
    out.mkdir(parents=True, exist_ok=True)
    done: dict[str, dict] = {}
    for src in sorted([*raw.glob("*.jpg"), *raw.glob("*.png")]):
        rid = src.stem
        if not ID_RE.match(rid):
            print(f"  skip {src.name}: not an id-named file")
            continue
        if rid in done:
            raise SystemExit(f"{name}: two originals for {rid}")
        data = to_webp(src)
        fname = f"{rid}.{hashlib.sha256(data).hexdigest()[:12]}.webp"
        for old in out.glob(f"{rid}.*.webp"):
            if old.name != fname:
                old.unlink()
        (out / fname).write_bytes(data)
        done[rid] = {"url": f"content/images/{name}/{fname}", "bytes": len(data), "generated_on": made_on(src)}
    return done


def image_record(info: dict, cfg: dict) -> dict:
    return {"url": info["url"], "license": "ai_illustration", "generator": cfg["generator"],
            "terms_url": cfg["terms_url"], "generated_on": info["generated_on"]}


def write_recipe_records(done: dict[str, dict], cfg: dict, recipes: Path = RECIPES) -> tuple[int, list[str]]:
    """Set `image` in each recipe file that has a processed image; returns (changed, recipes without an image)."""
    changed, missing = 0, []
    for path in sorted(recipes.glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        info = done.get(doc["id"])
        if info is None:
            missing.append(doc["id"])
            continue
        rec = image_record(info, cfg)
        if doc.get("image") != rec:
            doc["image"] = rec
            path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            changed += 1
    return changed, missing


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["build"])
    ap.add_argument("--set", required=True, choices=sorted(SETS))
    ap.add_argument("--records", action="store_true", help="recipes: write each recipe's image record")
    args = ap.parse_args(argv)

    cfg = SETS[args.set]
    done = build_set(args.set, cfg["raw"], OUT / args.set)
    total = sum(d["bytes"] for d in done.values())
    print(f"{args.set}: {len(done)} images → {OUT / args.set} ({total / 1e6:.1f} MB, "
          f"avg {total / max(1, len(done)) / 1e3:.0f} KB)")
    if args.records:
        if args.set != "recipes":
            print("--records is for recipes only (food images are matched by food name in the app)")
            return 1
        changed, missing = write_recipe_records(done, cfg)
        print(f"recipe image records: {changed} updated; {len(missing)} recipes without an image {missing[:10]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
