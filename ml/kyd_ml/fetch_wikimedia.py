"""
Fill thin or missing breeds with freely-licensed photos from Wikimedia Commons.

    python -m kyd_ml.fetch_wikimedia --target 200 [--breeds coton_de_tulear,maltipoo] [--dry-run]

For each breed below --target images (per data/taxonomy.json, or all named breeds if none yet),
walks its Commons category (plus one level of subcategories), keeps JPEG photos with a free
license, downloads a 512px thumbnail, and writes a sidecar JSON with license/author/url.

Commons API etiquette: identify the client in the User-Agent (set KYD_CONTACT to a URL or email you
want Wikimedia to use), keep requests sequential, and respect maxlag.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import time
from pathlib import Path

import requests

from .taxonomy import Taxonomy

DATA = Path(__file__).resolve().parents[1] / "data"
API = "https://commons.wikimedia.org/w/api.php"
# Licences that allow commercial use and modification (D-008, paid app): CC0, public domain, CC BY, CC BY-SA.
# NonCommercial (NC) and NoDerivatives (ND) variants are rejected, whatever else the name says.
FREE_LICENSE = re.compile(r"^(cc0|cc[ -]by(-sa)?([ -][\d.]+)?( [a-z]{2,3})?$|public domain|pd\b|attribution$|attribution-sharealike)", re.I)
NOT_FREE = re.compile(r"(\bnc\b|-nc\b|\bnd\b|-nd\b|non-?commercial|no-?deriv)", re.I)


def is_free(license_name: str) -> bool:
    return bool(FREE_LICENSE.search(license_name.strip())) and not NOT_FREE.search(license_name)
BAD_TITLE = re.compile(r"(drawing|illustration|painting|stamp|logo|statue|sculpture|map|coat of arms|\.svg|\.gif)", re.I)


def session() -> requests.Session:
    s = requests.Session()
    contact = os.environ.get("KYD_CONTACT", "contact-not-set")
    s.headers["User-Agent"] = f"KnowYourDogDatasetBuilder/0.1 ({contact}) python-requests"
    return s


def api(s: requests.Session, **params) -> dict:
    params = {"action": "query", "format": "json", "maxlag": 5, **params}
    for attempt in range(6):
        time.sleep(0.5)  # stay well under Commons rate limits
        r = s.get(API, params=params, timeout=30)
        if r.status_code == 429 or '"code":"maxlag"' in r.text[:300]:
            wait = int(r.headers.get("Retry-After", 0) or 0) or 10 * 2**attempt
            print(f"  throttled; waiting {wait}s")
            time.sleep(wait)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError("Commons API kept throttling")


def _is_dog_category(s: requests.Session, title: str) -> bool:
    """True if the category exists, has members, and is filed under something dog-related."""
    d = api(s, titles=title, prop="categories|categoryinfo", cllimit=50)
    page = next(iter(d.get("query", {}).get("pages", {}).values()), {})
    if "missing" in page or page.get("categoryinfo", {}).get("size", 0) == 0:
        return False
    parents = " ".join(c["title"].lower() for c in page.get("categories", []))
    return "dog" in parents or "breed" in parents


def resolve_category(s: requests.Session, names: list[str]) -> str | None:
    """Find the Commons category for a breed: try the given names, then a category search."""
    tried = []
    for n in names:
        for t in (n, f"{n} dog", f"{n} (dog)"):
            tried.append(f"Category:{t}")
    for n in names[:1]:
        d = api(s, list="search", srsearch=f"{n} dog", srnamespace=14, srlimit=5)
        tried += [x["title"] for x in d.get("query", {}).get("search", [])
                  if n.lower().split()[0] in x["title"].lower()]
    for title in dict.fromkeys(tried):
        if _is_dog_category(s, title):
            return title.removeprefix("Category:")
    return None


def category_files(s: requests.Session, category: str, depth: int = 1) -> list[str]:
    files, subcats, cont = [], [], {}
    while True:
        d = api(s, list="categorymembers", cmtitle=f"Category:{category}", cmlimit=500, cmtype="file|subcat", **cont)
        for m in d.get("query", {}).get("categorymembers", []):
            (subcats if m["ns"] == 14 else files).append(m["title"])
        if "continue" not in d:
            break
        cont = {"cmcontinue": d["continue"]["cmcontinue"]}
    if depth > 0:
        for sc in subcats[:30]:
            files += category_files(s, sc.removeprefix("Category:"), depth - 1)
    return list(dict.fromkeys(files))


def file_infos(s: requests.Session, titles: list[str]) -> list[dict]:
    out = []
    for i in range(0, len(titles), 50):
        d = api(s, titles="|".join(titles[i : i + 50]), prop="imageinfo", iiprop="url|mime|size|extmetadata", iiurlwidth=512)
        for page in d.get("query", {}).get("pages", {}).values():
            info = (page.get("imageinfo") or [None])[0]
            if info:
                out.append({"title": page["title"], **info})
    return out


def other_source_counts(manifest: Path) -> dict[str, int]:
    """Images per breed from every source except Wikimedia. Photos already in data/raw/wikimedia are counted
    from disk instead, so a re-run after a stop resumes the fill without counting them twice."""
    counts: dict[str, int] = {}
    if manifest.exists():
        with open(manifest, newline="") as f:
            for r in csv.DictReader(f):
                if r.get("source") != "wikimedia":
                    counts[r["breed_id"]] = counts.get(r["breed_id"], 0) + 1
    return counts


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=200, help="fill breeds up to this many images")
    ap.add_argument("--max-new", type=int, default=300, help="max downloads per breed")
    ap.add_argument("--breeds", default="", help="comma-separated ids (default: every named breed below target)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    tax = Taxonomy(catalog=True)
    counts = other_source_counts(DATA / "manifest.csv")
    ids = args.breeds.split(",") if args.breeds else [b.id for b in tax.breeds.values() if b.commons]

    s = session()
    for bid in ids:
        b = tax.breeds[bid]
        have = counts.get(bid, 0)
        need = min(args.max_new, args.target - have)
        if need <= 0 or not b.commons:
            continue
        out_dir = DATA / "raw" / "wikimedia" / bid
        existing = len(list(out_dir.glob("*.jpg"))) if out_dir.exists() else 0
        need -= existing
        if need <= 0:
            continue

        try:
            cat = resolve_category(s, [*b.commons, b.name])
            if not cat:
                print(f"{bid}: no dog category found on Commons (tried {list(b.commons) or [b.name]})")
                continue
            titles = [t for t in category_files(s, cat) if not BAD_TITLE.search(t)]
            infos = [
                i for i in file_infos(s, titles)
                if i.get("mime") == "image/jpeg" and min(i.get("width", 0), i.get("height", 0)) >= 300
                and is_free(i.get("extmetadata", {}).get("LicenseShortName", {}).get("value", ""))
            ]
        except (RuntimeError, requests.RequestException) as e:
            print(f"{bid}: skipped after API error: {e}")
            continue
        print(f"{bid}: have {have + existing}, need {need}, found {len(infos)} free JPEGs in 'Category:{cat}'")
        if args.dry_run:
            continue

        out_dir.mkdir(parents=True, exist_ok=True)
        added = 0
        for info in infos:
            if added >= need:
                break
            name = re.sub(r"[^A-Za-z0-9._-]+", "_", info["title"].removeprefix("File:"))[:120]
            dest = out_dir / (Path(name).stem + ".jpg")
            if dest.exists():
                continue  # from an earlier run: already counted in `existing`, so it doesn't use a slot
            r = s.get(info.get("thumburl") or info["url"], timeout=60)
            if r.status_code != 200:
                continue
            meta = info.get("extmetadata", {})
            # Licence note first, then the photo via a temp name: a stop mid-way never leaves a photo without its licence.
            dest.with_suffix(".json").write_text(json.dumps({
                "title": info["title"],
                "url": info.get("descriptionurl", ""),
                "license": meta.get("LicenseShortName", {}).get("value", ""),
                "author": re.sub("<[^>]+>", "", meta.get("Artist", {}).get("value", ""))[:200],
            }))
            tmp = dest.with_suffix(".part")
            tmp.write_bytes(r.content)
            tmp.rename(dest)
            added += 1
            time.sleep(0.2)


if __name__ == "__main__":
    main()
