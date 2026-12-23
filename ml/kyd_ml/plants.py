"""
Plant safety for dogs: the ASPCA Animal Poison Control toxic / non-toxic plant list (D-023).

    python -m kyd_ml.plants fetch    # list page + every plant page (cached raw HTML; robots.txt Crawl-delay 10 s)
    python -m kyd_ml.plants check    # parse the cache, cross-check list vs. plant page, report problems
    python -m kyd_ml.plants build    # check + write assets/data/plants.json
    python -m kyd_ml.plants stats    # counts

Every field is parsed mechanically from ASPCA's own labeled fields (names, scientific name, family, toxicity per
species, toxic principles, clinical signs), so nothing is paraphrased or invented; each entry links to its page.
`check` refuses entries whose plant page disagrees with the list page about dogs. Plain-language words for medical
terms in the clinical signs come from ml/plants/glossary.json (editorial, reviewed; never changes the source text).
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

ROOT = REPO / "ml" / "plants"
GLOSSARY = ROOT / "glossary.json"
CACHE = REPO / "ml" / "data" / "plants"
HTML_DIR = CACHE / "html"
LIST_FILE = CACHE / "dogs-plant-list.html"
OUT = REPO / "assets" / "data" / "plants.json"

SITE = "https://www.aspca.org"
LIST_URL = SITE + "/pet-care/animal-poison-control/dogs-plant-list"
UA = "KnowYourDogDataBuilder/0.1 (pet safety data with citations; honors Crawl-delay)"
CRAWL_DELAY_S = 10.0  # https://www.aspca.org/robots.txt
SPECIES = ("dogs", "cats", "horses")
# Words in ASPCA's own clinical signs that mark a plant as potentially serious for dogs (shown as "can be serious").
SERIOUS = re.compile(
    r"\b(death|fatal|coma|seizures?|convulsions?|tremors?|collapse|kidney (?:failure|damage)|renal failure|"
    r"liver (?:failure|damage)|cardiac|heart|arrhythmias?|bradycardia|tachycardia|paralysis|respiratory failure|"
    r"coagulopathy|hemorrhag\w*|bleeding|shock|multi-organ|organ damage|bone marrow suppression|"
    r"respiratory depression|cyanide|methemoglobinemia|hemolytic anemia|heinz body anemia|anemia)\b", re.I)


# ------------------------------------------------------------------------------------------------ parsing
def _text(fragment: str) -> str:
    t = re.sub(r"<br\s*/?>", " ", fragment)
    t = re.sub(r"<[^>]+>", "", t)
    return re.sub(r"\s+", " ", html.unescape(t).replace("\u00a0", " ")).strip()


def _names(s: str) -> list[str]:
    return [n.strip() for n in re.split(r",(?![^()]*\))", s) if n.strip()]


def parse_list(page: str) -> list[dict]:
    """Rows of the dogs plant list: name, other names, scientific names, family, dogs = toxic | non_toxic."""
    marks = [(m.start(), _text(m.group(1))) for m in re.finditer(r"<h2[^>]*>(.*?)</h2>", page, re.S)]
    sections = [(pos, "non_toxic" if "Non-Toxic" in title else "toxic") for pos, title in marks
                if re.fullmatch(r"Plants (?:Non-)?Toxic to Dogs", title)]
    if len(sections) != 2:
        raise ValueError(f"expected 2 sections (toxic, non-toxic) on the list page, found {len(sections)}")
    rows = []
    row_re = re.compile(r'<span class="field-content"><a href="(/pet-care/[^"]+/toxic-and-non-toxic-plants/[^"]+)">'
                        r"(.*?)</a>(.*?)</span>", re.S)
    for m in row_re.finditer(page):
        status = None
        for pos, s in sections:
            if m.start() > pos:
                status = s
        if status is None:
            continue
        rest = _text(m.group(3))
        alt = re.match(r"\((.*?)\)\s*(?:\||$)", rest)
        sci = re.search(r"Scientific Names?:\s*(.*?)\s*(?:\||$)", rest)
        fam = re.search(r"Family:\s*(.*)$", rest)
        rows.append({
            "path": m.group(1), "name": _text(m.group(2)), "dogs": status,
            "other_names": _names(alt.group(1)) if alt else [],
            "scientific": sci.group(1).strip() if sci else "",
            "family": fam.group(1).strip() if fam else "",
        })
    return rows


FIELD_RE = re.compile(r'<span class="label-inline-format-label">\s*(.*?)\s*:?\s*</span>\s*'
                      r'<span class="values">(.*?)</span>', re.S)
LABELS = {
    "additional common names": "other_names", "scientific name": "scientific", "scientific names": "scientific",
    "family": "family", "toxicity": "toxicity", "toxic principles": "principles", "clinical signs": "signs",
    "non-toxicity": "non_toxicity",
}


def parse_plant(page: str) -> dict:
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)
    out: dict = {"name": _text(h1.group(1)) if h1 else ""}
    for label, value in FIELD_RE.findall(page):
        key = LABELS.get(_text(label).rstrip(":").lower())
        if key and key not in out:
            out[key] = _text(value)
    # Pages list species in "Toxicity" and/or a separate "Non-Toxicity" field (e.g. Toxicity: Toxic to Cats;
    # Non-Toxicity: Non-Toxic to Dogs, Non-Toxic to Horses).
    tox = ", ".join(v for v in (out.get("toxicity", ""), out.get("non_toxicity", "")) if v)
    out["species"] = {}
    for part in re.split(r",\s*", tox):
        m = re.match(r"(Non-Toxic|Toxic) to (Dogs|Cats|Horses)$", part.strip(), re.I)
        if m:
            out["species"][m.group(2).lower()] = "non_toxic" if m.group(1).lower() == "non-toxic" else "toxic"
    return out


def glossary_terms(text: str, glossary: dict[str, str]) -> list[dict]:
    """Medical terms from the glossary that occur in `text` (whole words, longest match wins), in text order."""
    spans: list[tuple[int, int, str]] = []
    for term in sorted(glossary, key=len, reverse=True):
        for m in re.finditer(r"(?<![a-z])" + re.escape(term) + r"(?![a-z])", text, re.I):
            if all(m.end() <= a or m.start() >= b for a, b, _ in spans):
                spans.append((m.start(), m.end(), term))
    out: list[dict] = []
    for _, _, term in sorted(spans):
        if term not in (o["term"] for o in out):
            out.append({"term": term, "plain": glossary[term]})
    return out


# ------------------------------------------------------------------------------------------------ fetch
def _get(url: str, last: list[float]) -> tuple[int, str, str]:
    import requests
    wait = CRAWL_DELAY_S - (time.time() - last[0])
    if wait > 0:
        time.sleep(wait)
    r = requests.get(url, headers={"User-Agent": UA}, timeout=60)
    last[0] = time.time()
    return r.status_code, r.url, r.content.decode(r.encoding or "utf-8", errors="replace")


def page_file(path: str) -> Path:
    return HTML_DIR / (path.rstrip("/").rsplit("/", 1)[-1] + ".html")


def run_fetch(refresh_list: bool, limit: int | None) -> int:
    last = [0.0]
    CACHE.mkdir(parents=True, exist_ok=True)
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    if refresh_list or not LIST_FILE.exists():
        code, _, text = _get(LIST_URL, last)
        if code != 200:
            print(f"list page: HTTP {code}")
            return 1
        LIST_FILE.write_text(text, encoding="utf-8")
    rows = parse_list(LIST_FILE.read_text(encoding="utf-8"))
    todo = [r for r in rows if not page_file(r["path"]).exists()]
    print(f"{len(rows)} plants on the list, {len(rows) - len(todo)} cached, {len(todo)} to fetch "
          f"(~{len(todo) * CRAWL_DELAY_S / 60:.0f} min at {CRAWL_DELAY_S:.0f} s each)", flush=True)
    failed = 0
    for i, r in enumerate(todo[:limit] if limit else todo, 1):
        try:
            code, final, text = _get(SITE + r["path"], last)
        except Exception as e:  # noqa: BLE001 - report and continue; the next run retries
            print(f"  failed {r['path']}: {e}", flush=True)
            failed += 1
            continue
        if code != 200:
            print(f"  HTTP {code} {r['path']}", flush=True)
            failed += 1
            continue
        page_file(r["path"]).write_text(f"<!-- final-url: {final} -->\n" + text, encoding="utf-8")
        if i % 25 == 0:
            print(f"  {i}/{len(todo)} fetched", flush=True)
    print(f"done: failed {failed}; cached {len(list(HTML_DIR.glob('*.html')))}", flush=True)
    return 1 if failed else 0


# ------------------------------------------------------------------------------------------------ check/build
def entry_id(path: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", path.rstrip("/").rsplit("/", 1)[-1].lower()).strip("_")


def load_glossary() -> dict[str, str]:
    if not GLOSSARY.exists():
        return {}
    return {k.lower(): v for k, v in json.loads(GLOSSARY.read_text(encoding="utf-8"))["terms"].items()}


def assemble(rows: list[dict], pages: dict[str, str], glossary: dict[str, str]) -> tuple[list[dict], list[str], list[str]]:
    """Merge list rows with their plant pages. Returns (entries, errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    entries: list[dict] = []
    seen: dict[str, str] = {}
    for r in rows:
        eid = entry_id(r["path"])
        if eid in seen:
            if seen[eid] != r["dogs"]:
                errors.append(f"{eid}: listed as both toxic and non-toxic to dogs")
            continue
        seen[eid] = r["dogs"]
        page = pages.get(r["path"])
        if page is None:
            errors.append(f"{eid}: plant page not fetched")
            continue
        p = parse_plant(page)
        final = re.match(r"<!-- final-url: (\S+) -->", page)
        url = final.group(1) if final else SITE + r["path"]
        dogs = p["species"].get("dogs")
        if dogs is None:
            errors.append(f"{eid}: plant page has no dog toxicity ({p.get('toxicity', '')!r})")
            continue
        if dogs != r["dogs"]:
            errors.append(f"{eid}: list says {r['dogs']} for dogs, plant page says {dogs}")
            continue
        signs_text = p.get("signs", "") if dogs == "toxic" else ""
        if dogs == "toxic" and not signs_text:
            warnings.append(f"{eid}: toxic to dogs but no clinical signs listed")
        other = [n for n in _names(p.get("other_names", "")) or r["other_names"] if n.lower() != r["name"].lower()]
        entry = {
            "id": eid,
            "name": p["name"] or r["name"],
            "other_names": other,
            "scientific": p.get("scientific") or r["scientific"],
            "family": p.get("family") or r["family"],
            "dogs": dogs,
            "also_toxic_to": [s for s in ("cats", "horses") if p["species"].get(s) == "toxic"],
            "url": url,
        }
        if dogs == "toxic":
            entry["principles"] = p.get("principles", "")
            entry["signs"] = signs_text
            entry["terms"] = glossary_terms(signs_text, glossary)
            entry["serious"] = bool(SERIOUS.search(signs_text))
        entries.append(entry)
    entries.sort(key=lambda e: (e["name"].lower(), e["id"]))
    return entries, errors, warnings


def load_cache() -> tuple[list[dict], dict[str, str]]:
    if not LIST_FILE.exists():
        raise SystemExit("no list page cached: run `python -m kyd_ml.plants fetch` first")
    rows = parse_list(LIST_FILE.read_text(encoding="utf-8"))
    pages = {r["path"]: page_file(r["path"]).read_text(encoding="utf-8")
             for r in rows if page_file(r["path"]).exists()}
    return rows, pages


MEDICAL_WORD = re.compile(r"\b(?!diarrhea\b)[a-z]*(?:itis|emia|osis|uria|algia|pathy|rrhea|rrhagi\w*|cardia|pnea|ptyalism|"
                          r"mydriasis|ataxi\w*|icterus|melena|hematochezia|anorexia|salivat\w*|ization|ivity|"
                          r"tenesmus|emesis|pruritus|erythema|thermia|tension|ulcerat\w*|cns|colic|"
                          r"depression|arrhythmi\w*|hemorrhagic|hematuria|inappetence)\b", re.I)


def unknown_terms(entries: list[dict], glossary: dict[str, str]) -> Counter:
    """Medical-looking words in the clinical signs that no glossary term covers yet."""
    c: Counter = Counter()
    for e in entries:
        text = e.get("signs", "")
        covered = [m for g in glossary for m in re.finditer(r"(?<![a-z])" + re.escape(g) + r"(?![a-z])", text, re.I)]
        for m in MEDICAL_WORD.finditer(text):
            if not any(c2.start() <= m.start() and m.end() <= c2.end() for c2 in covered):
                c[m.group(0).lower()] += 1
    return c


def run_check(write: bool) -> int:
    rows, pages = load_cache()
    glossary = load_glossary()
    entries, errors, warnings = assemble(rows, pages, glossary)
    for w in warnings[:40]:
        print(f"  warning: {w}")
    if len(warnings) > 40:
        print(f"  … {len(warnings) - 40} more warnings")
    for e in errors:
        print(f"  ERROR: {e}")
    missing = unknown_terms(entries, glossary)
    if missing:
        print(f"  {len(missing)} medical-looking signs without a glossary entry, e.g. "
              + ", ".join(f"{t} ({n})" for t, n in missing.most_common(12)))
    tox = sum(e["dogs"] == "toxic" for e in entries)
    print(f"{len(entries)} plants ({tox} toxic to dogs, {len(entries) - tox} non-toxic); "
          f"{len(errors)} errors, {len(warnings)} warnings")
    if write:
        if errors:
            print("not written: fix the errors first (fetch missing pages, or report list/page conflicts)")
            return 1
        OUT.write_text(json.dumps({
            "version": 1,
            "source": {"name": "ASPCA Animal Poison Control Center", "url": LIST_URL,
                       "phone": "(888) 426-4435", "note": "A consultation fee may apply."},
            "plants": entries,
        }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {OUT.relative_to(REPO)} ({OUT.stat().st_size // 1024} KB)")
    return 1 if errors else 0


def run_stats() -> int:
    rows, pages = load_cache()
    entries, errors, _ = assemble(rows, pages, load_glossary())
    print(f"list rows {len(rows)}, pages cached {len(pages)}, entries {len(entries)}, errors {len(errors)}")
    print("dogs:", dict(Counter(e["dogs"] for e in entries)))
    tox = [e for e in entries if e["dogs"] == "toxic"]
    print("toxic & serious signs:", sum(e["serious"] for e in tox), "/", len(tox))
    print("non-toxic to dogs but toxic to cats:",
          sum(e["dogs"] == "non_toxic" and "cats" in e["also_toxic_to"] for e in entries))
    print("top glossary terms:", Counter(t["term"] for e in tox for t in e["terms"]).most_common(25))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--refresh-list", action="store_true", help="download the list page again")
    f.add_argument("--limit", type=int, help="fetch at most N plant pages (for a trial run)")
    sub.add_parser("check")
    sub.add_parser("build")
    sub.add_parser("stats")
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        return run_fetch(a.refresh_list, a.limit)
    if a.cmd == "check":
        return run_check(write=False)
    if a.cmd == "build":
        return run_check(write=True)
    return run_stats()


if __name__ == "__main__":
    sys.exit(main())
