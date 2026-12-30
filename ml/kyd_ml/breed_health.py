"""
Breed health watchlist (D-024): per AKC breed, the conditions owners should watch for and the health tests the
national breed club recommends. Source: AKC breed pages (akc.org/dog-breeds/, allowed by robots.txt).

    python -m kyd_ml.breed_health fetch    # every AKC breed page → ml/data/breed_health/<slug>.json (fields only)
    python -m kyd_ml.breed_health check    # validate ml/breed_health/conditions/*.json against the cached AKC text
    python -m kyd_ml.breed_health build    # check + write assets/data/breed_health.json
    python -m kyd_ml.breed_health stats

Two parts:
- **Recommended tests** (mechanical): the club's test list exactly as AKC lists it, plus a plain explanation of
  each test from ml/breed_health/tests_glossary.json (editorial).
- **Watchlist** (written): conditions in our own words in ml/breed_health/conditions/*.json, each with an
  `evidence` quote that must appear word for word in that breed's AKC health text (like D-020/D-021), and no
  8-word run copied from it.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

from .taxonomy import REPO

ROOT = REPO / "ml" / "breed_health"
COND_DIR = ROOT / "conditions"
TESTS_GLOSSARY = ROOT / "tests_glossary.json"
CACHE = REPO / "ml" / "data" / "breed_health"
BREEDLIST = REPO / "ml" / "data" / "fact_sources" / "akc" / "breedlist.json"
OUT = REPO / "assets" / "data" / "breed_health.json"

AKC = "https://www.akc.org"
UA = "KnowYourDogDataBuilder/0.1 (breed health data with citations; low request rate)"
DELAY_S = 3.0
TEXT_FIELDS = ("akc_org_health", "mp_health", "akc_org_nutrition", "akc_org_grooming", "akc_org_exercise",
               "akc_org_training")


# ------------------------------------------------------------------------------------------------ fetch
def strip_html(s: str | None) -> str:
    if not s:
        return ""
    s = re.sub(r"</p>\s*<p[^>]*>", "\n\n", s)
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s).replace("\u00a0", " ")
    return "\n\n".join(re.sub(r"[ \t]+", " ", p).strip() for p in s.split("\n\n") if p.strip())


def _pick(block, slug: str) -> dict | None:
    """AKC keys these blocks by breed slug (a dict), but some pages send a list of records instead."""
    if isinstance(block, dict):
        items = list(block.values())
        if slug in block:
            return block[slug]
    elif isinstance(block, list):
        items = block
    else:
        return None
    items = [x for x in items if isinstance(x, dict)]
    match = [x for x in items if x.get("breed_name_url") in (slug, slug.replace("-", "_"))]
    return (match or items or [None])[0]


def parse_breed_page(page: str, slug: str) -> dict | None:
    """The health / care fields and the national breed club from an AKC breed page's embedded JSON."""
    m = re.search(r'data-js-component="breedPage" data-js-props="([^"]*)"', page)
    if not m:
        return None
    data = json.loads(html.unescape(m.group(1)))
    bd = data.get("settings", {}).get("breed_data", {})
    if not isinstance(bd, dict) or not bd:
        return None  # AKC sometimes serves the page without breed data; fetch again later
    health = _pick(bd.get("health"), slug)
    club = _pick(bd.get("clubs"), slug) or {}
    if not health:
        return {"has_health": False}
    tests = [t.strip() for t in (health.get("tests_pipe_delimited_list") or "").split("|") if t.strip()]
    if not tests:
        tests = [health[f"test_{i}"].strip() for i in range(1, 13) if (health.get(f"test_{i}") or "").strip()]
    return {
        "has_health": True,
        "name": health.get("breed_name") or slug,
        "tests": tests,
        "club": club.get("national_breed_club") or club.get("breed_club_name") or "",
        "club_url": club.get("national_breed_club_url") or club.get("breed_club_url") or "",
        "health_statement": health.get("parent_club_health_statement_link") or "",
        "text": {k: strip_html(health.get(k)) for k in TEXT_FIELDS},
    }


def run_fetch(refresh: bool, limit: int | None) -> int:
    import requests

    breeds = json.loads(BREEDLIST.read_text(encoding="utf-8"))
    CACHE.mkdir(parents=True, exist_ok=True)
    todo = [s for s in breeds if refresh or not (CACHE / f"{s}.json").exists()]
    print(f"{len(breeds)} AKC breeds, {len(todo)} to fetch (~{len(todo) * DELAY_S / 60:.0f} min)", flush=True)
    last, failed, no_health = 0.0, 0, 0
    for i, slug in enumerate(todo[:limit] if limit else todo, 1):
        url = breeds[slug]["url"]
        wait = DELAY_S - (time.time() - last)
        if wait > 0:
            time.sleep(wait)
        try:
            r = requests.get(url, headers={"User-Agent": UA}, timeout=60)
            last = time.time()
            r.raise_for_status()
            rec = parse_breed_page(r.content.decode(r.encoding or "utf-8", errors="replace"), slug)
        except Exception as e:  # noqa: BLE001 - report and continue; the next run retries
            print(f"  failed {slug}: {e}", flush=True)
            failed += 1
            continue
        if rec is None:
            print(f"  no breed data on page: {slug}", flush=True)
            failed += 1
            continue
        no_health += not rec["has_health"]
        rec.update(slug=slug, url=r.url, display_name=breeds[slug].get("breed_name_display") or slug)
        (CACHE / f"{slug}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        if i % 25 == 0:
            print(f"  {i}/{len(todo)}", flush=True)
    print(f"done: failed {failed}, without health data {no_health}, cached {len(list(CACHE.glob('*.json')))}",
          flush=True)
    return 1 if failed else 0


# ------------------------------------------------------------------------------------------------ check/build
AREAS = ("joints_bones", "spine_back", "eyes", "ears", "skin_coat", "heart", "breathing", "digestion", "teeth_mouth",
         "hormones", "blood", "brain_nerves", "kidney_urinary", "liver", "immune", "cancer", "weight", "heat",
         "reproduction", "other")
KEY_RE = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*$")
LABEL_MIN, LABEL_MAX = 3, 60
NOTE_MIN, NOTE_MAX = 30, 220
EVIDENCE_MIN, EVIDENCE_MAX = 15, 400


def cached_breeds() -> dict[str, dict]:
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(CACHE.glob("*.json"))}


def health_text(rec: dict) -> str:
    t = rec.get("text", {})
    return t.get("akc_org_health", "") + "\n\n" + t.get("mp_health", "")


def load_conditions() -> dict[str, tuple[Path, list[dict]]]:
    """slug → (file, conditions) from every ml/breed_health/conditions/*.json ({"breeds": {slug: [..]}})."""
    out: dict[str, tuple[Path, list[dict]]] = {}
    for f in sorted(COND_DIR.glob("*.json")):
        for slug, conds in json.loads(f.read_text(encoding="utf-8"))["breeds"].items():
            if slug in out:
                raise SystemExit(f"{slug} appears in both {out[slug][0].name} and {f.name}")
            out[slug] = (f, conds)
    return out


def validate_condition(c: dict, page_text: str) -> list[str]:
    from .dog_facts import ngrams, norm

    errs = []
    for k in ("key", "condition", "area", "note", "evidence"):
        if not c.get(k):
            errs.append(f"missing {k}")
    if errs:
        return errs
    if not KEY_RE.match(c["key"]):
        errs.append(f"key {c['key']!r} must be snake_case")
    if c["area"] not in AREAS:
        errs.append(f"area {c['area']!r} not in {AREAS}")
    if not LABEL_MIN <= len(c["condition"]) <= LABEL_MAX:
        errs.append(f"condition label length {len(c['condition'])} not in {LABEL_MIN}-{LABEL_MAX}")
    if not NOTE_MIN <= len(c["note"]) <= NOTE_MAX:
        errs.append(f"note length {len(c['note'])} not in {NOTE_MIN}-{NOTE_MAX}")
    ev = c["evidence"] if isinstance(c["evidence"], list) else [c["evidence"]]
    page = norm(page_text)
    for q in ev:
        if not EVIDENCE_MIN <= len(q) <= EVIDENCE_MAX:
            errs.append(f"evidence length {len(q)} not in {EVIDENCE_MIN}-{EVIDENCE_MAX}")
        elif norm(q) not in page:
            errs.append(f"evidence not found in the AKC health text: {q[:70]!r}")
    copied = ngrams(c["note"]) & ngrams(page_text)
    if copied:
        errs.append(f"note copies the page: {sorted(copied)[0]!r}")
    return errs


def taxonomy_ids(breeds: dict[str, dict]) -> dict[str, str]:
    from .fact_sources import AKC_ALIASES
    from .taxonomy import Taxonomy

    tax = Taxonomy()
    # Breeds outside the taxonomy get their id from the breed catalog (D-033), matched by AKC page URL.
    catalog_path = REPO / "assets" / "data" / "breed_catalog.json"
    by_url: dict[str, str] = {}
    if catalog_path.exists():
        for b in json.loads(catalog_path.read_text(encoding="utf-8"))["breeds"]:
            if b["clubs"].get("akc"):
                by_url[b["clubs"]["akc"].rstrip("/")] = b["id"]
    out: dict[str, str] = {}
    for slug, rec in breeds.items():
        bid = (AKC_ALIASES.get(slug) or tax.resolve(rec.get("display_name") or rec.get("name") or slug, allow_auto=False)
               or by_url.get(str(rec.get("url", "")).rstrip("/")))
        if bid and bid not in out.values():
            out[slug] = bid
    return out


class TestsGlossary:
    """Plain explanation of a club-recommended test: exact name (case-insensitive), then regex patterns."""

    def __init__(self, data: dict | None = None) -> None:
        if data is None:
            data = json.loads(TESTS_GLOSSARY.read_text(encoding="utf-8")) if TESTS_GLOSSARY.exists() else {}
        self.exact = {k.lower(): v for k, v in data.get("tests", {}).items()}
        self.patterns = [(re.compile(rx, re.I), what) for rx, what in data.get("patterns", [])]
        self.drop = {d.lower() for d in data.get("drop", [])}

    def dropped(self, name: str) -> bool:
        return name.lower() in self.drop

    def explain(self, name: str) -> str:
        if name.lower() in self.exact:
            return self.exact[name.lower()]
        base = re.sub(r"\s*-\s*DNA Test$", "", name, flags=re.I)
        for rx, what in self.patterns:
            m = rx.search(name)
            if m:
                return what.replace("{0}", base).replace("{1}", m.group(1) if m.groups() else base)
        return ""


def assemble() -> tuple[dict, list[str], list[str]]:
    breeds = cached_breeds()
    conds = load_conditions() if COND_DIR.exists() else {}
    glossary = TestsGlossary()
    tax = taxonomy_ids(breeds)
    errors: list[str] = []
    warnings: list[str] = []
    for slug in conds:
        if slug not in breeds:
            errors.append(f"{slug}: not an AKC breed slug in the cache")
    out: dict[str, dict] = {}
    for slug, rec in breeds.items():
        if not rec.get("has_health"):
            warnings.append(f"{slug}: AKC page has no health data")
            continue
        entry = {
            "name": rec.get("display_name") or rec.get("name") or slug,
            "breed_id": tax.get(slug),
            "url": rec["url"],
            "club": rec.get("club", ""),
            "club_url": ("https://" + rec["club_url"]) if rec.get("club_url") and "://" not in rec["club_url"]
            else rec.get("club_url", ""),
            "health_statement": rec.get("health_statement", ""),
            "tests": [{"name": t, "what": glossary.explain(t)} for t in rec.get("tests", [])
                      if not glossary.dropped(t)],
            "conditions": [],
        }
        for t in entry["tests"]:
            if not t["what"]:
                warnings.append(f"{slug}: test {t['name']!r} has no glossary entry")
        if slug in conds:
            f, cs = conds[slug]
            keys = set()
            for i, c in enumerate(cs):
                errs = validate_condition(c, health_text(rec))
                if c.get("key") in keys:
                    errs.append(f"duplicate key {c['key']}")
                keys.add(c.get("key"))
                for e in errs:
                    errors.append(f"{f.name} {slug}[{i}] {c.get('key', '?')}: {e}")
                if not errs:
                    entry["conditions"].append({k: c[k] for k in ("key", "condition", "area", "note")})
        out[slug] = entry
    add_other_sources(out, errors, {e["breed_id"] for e in out.values() if e.get("breed_id")})
    return out, errors, warnings


# --- breeds without an AKC page: Royal / Canadian Kennel Club health text (2026-12-29) --------------------------
# conditions_other/*.json = {"breeds": {breed_id: {"src": "rkc"|"ckc", "conditions": [..same shape..]}}}. Evidence
# must be in that club's text cached in ml/breed_facts/breeds/<id>.json (`_extracted`), so it stays sourced (D-011).
OTHER_DIR = ROOT / "conditions_other"
FACTS_DIR = REPO / "ml" / "breed_facts" / "breeds"


def other_health_text(facts: dict, src: str) -> str:
    ex = facts.get("_extracted", {})
    if src == "ckc":
        return ex.get("ckc_text", {}).get("Health", "")
    if src == "rkc":
        return "\n".join(ex.get("rkc_text", []))
    return ""


def add_other_sources(out: dict, errors: list[str], akc_ids: set[str]) -> None:
    if not OTHER_DIR.exists():
        return
    names = {b["id"]: b["name"] for b in json.loads(
        (REPO / "assets" / "data" / "breed_catalog.json").read_text(encoding="utf-8"))["breeds"]}
    for f in sorted(OTHER_DIR.glob("*.json")):
        for bid, rec in json.loads(f.read_text(encoding="utf-8"))["breeds"].items():
            path = FACTS_DIR / f"{bid}.json"
            if bid in akc_ids or bid in out:
                errors.append(f"{f.name} {bid}: already has AKC health data")
                continue
            if not path.exists():
                errors.append(f"{f.name} {bid}: no breed facts file (needs its cached club text)")
                continue
            facts = json.loads(path.read_text(encoding="utf-8"))
            src = rec.get("src")
            page = facts.get("sources", {}).get(src, {}).get("url")
            text = other_health_text(facts, src)
            if not page or not text:
                errors.append(f"{f.name} {bid}: src must be rkc or ckc with a page and cached health text")
                continue
            entry = {"name": names.get(bid, bid), "breed_id": bid, "url": page, "club": "", "club_url": "",
                     "health_statement": "", "tests": [], "conditions": []}
            keys = set()
            for i, c in enumerate(rec.get("conditions", [])):
                errs = [e.replace("the AKC", f"the {src.upper()}") for e in validate_condition(c, text)]
                if c.get("key") in keys:
                    errs.append(f"duplicate key {c['key']}")
                keys.add(c.get("key"))
                for e in errs:
                    errors.append(f"{f.name} {bid}[{i}] {c.get('key', '?')}: {e}")
                if not errs:
                    entry["conditions"].append({k: c[k] for k in ("key", "condition", "area", "note")})
            if entry["conditions"]:
                out[bid] = entry


def run_check(write: bool) -> int:
    breeds, errors, warnings = assemble()
    no_gloss = Counter(w.split("test ", 1)[1] for w in warnings if "glossary" in w)
    other = [w for w in warnings if "glossary" not in w]
    for w in other[:20]:
        print(f"  warning: {w}")
    if no_gloss:
        print(f"  {len(no_gloss)} test names without a glossary entry, e.g. {', '.join(list(no_gloss)[:8])}")
    for e in errors:
        print(f"  ERROR: {e}")
    with_c = sum(bool(b["conditions"]) for b in breeds.values())
    n_c = sum(len(b["conditions"]) for b in breeds.values())
    print(f"{len(breeds)} breeds with health data; {with_c} with a watchlist ({n_c} conditions); "
          f"{sum(bool(b['breed_id']) for b in breeds.values())} mapped to taxonomy ids; {len(errors)} errors")
    if write:
        if errors:
            print("not written: fix the errors first")
            return 1
        OUT.write_text(json.dumps({
            "version": 1,
            "source": {"name": "American Kennel Club breed pages (health section; tests recommended by each "
                               "national breed club); breeds without an AKC page: The Royal Kennel Club or Canadian Kennel "
                               "Club breed pages (each entry's url)", "url": AKC + "/dog-breeds/"},
            "breeds": breeds,
        }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {OUT.relative_to(REPO)} ({OUT.stat().st_size // 1024} KB)")
    return 1 if errors else 0


def run_stats() -> int:
    breeds, errors, _ = assemble()
    keys = Counter(c["key"] for b in breeds.values() for c in b["conditions"])
    areas = Counter(c["area"] for b in breeds.values() for c in b["conditions"])
    tests = Counter(t["name"] for b in breeds.values() for t in b["tests"])
    print(f"breeds {len(breeds)}, errors {len(errors)}")
    print("areas:", dict(areas.most_common()))
    print("top conditions:", keys.most_common(30))
    print("keys used once:", sorted(k for k, n in keys.items() if n == 1))
    print("tests:", tests.most_common(40))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--refresh", action="store_true")
    f.add_argument("--limit", type=int)
    sub.add_parser("check")
    sub.add_parser("build")
    sub.add_parser("stats")
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        return run_fetch(a.refresh, a.limit)
    if a.cmd == "check":
        return run_check(write=False)
    if a.cmd == "build":
        return run_check(write=True)
    return run_stats()


if __name__ == "__main__":
    sys.exit(main())
