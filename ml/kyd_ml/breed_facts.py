"""
Breed facts pipeline (D-011): reviewed, sourced facts per breed → assets/data/breed_facts.json for the app.

    python -m kyd_ml.breed_facts prefill [--ids a,b | --priority | --all]   # draft files, Wikidata pre-fill
    python -m kyd_ml.breed_facts check                                       # validate every file
    python -m kyd_ml.breed_facts build                                       # validate + write the app JSON

Source of truth: one JSON file per breed in ml/breed_facts/breeds/<id>.json (checked into git, reviewable).
  * "status": "draft" files never ship. "verified" files ship and must pass strict checks:
    every fact cites sources, every source is on ml/breed_facts/trusted_sources.json, reviewer + date set.
  * Wikidata may only PRE-FILL drafts. Pre-filled values cite the "wikidata" source, which is not trusted, so a
    file cannot be verified until a human checks each value against a trusted source and replaces the citation.
  * Facts only, in our own words. Never copy text or third-party trait-rating scores.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

from .taxonomy import REPO, Taxonomy, normalize

FACTS_DIR = REPO / "ml" / "breed_facts"
BREEDS_DIR = FACTS_DIR / "breeds"
TRUSTED_FILE = FACTS_DIR / "trusted_sources.json"
OUT = REPO / "assets" / "data" / "breed_facts.json"
TAXONOMY_JSON = REPO / "ml" / "data" / "taxonomy.json"  # includes "auto" classes found in the datasets
LABELS_JSON = REPO / "assets" / "models" / "breed_labels.json"  # the installed model's classes, if any
CATALOG_JSON = REPO / "assets" / "data" / "breed_catalog.json"  # every breed the picker offers (D-033)

LEVELS = ("low", "moderate", "high")
TEXT_FACTS = ("origin", "bred_for", "coat", "temperament")
LEVEL_FACTS = ("energy", "shedding", "grooming", "trainability", "barking")
# name → (min plausible, max plausible); values are [min, max] ranges
RANGE_FACTS = {"weight_kg": (0.5, 120), "height_cm": (10, 110), "lifespan_years": (5, 20)}
ALL_FACTS = TEXT_FACTS + LEVEL_FACTS + tuple(RANGE_FACTS)

# Batch 1 (D-011): the most common breeds in US/UK registrations + the look-alikes the scan confuses most.
PRIORITY = """
labrador_retriever golden_retriever french_bulldog german_shepherd english_bulldog standard_poodle miniature_poodle
toy_poodle beagle rottweiler german_shorthaired_pointer dachshund pembroke_welsh_corgi australian_shepherd
yorkshire_terrier cavalier doberman boxer miniature_schnauzer cane_corso great_dane shih_tzu siberian_husky
bernese_mountain_dog pomeranian boston_terrier havanese english_springer_spaniel shetland_sheepdog brittany
cocker_spaniel english_cocker_spaniel border_collie miniature_american_shepherd chihuahua maltese pug vizsla
basset_hound collie weimaraner bichon_frise coton_de_tulear bolognese lhasa_apso papillon westie
jack_russell_terrier shiba_inu akita samoyed american_staffordshire_terrier staffordshire_bull_terrier
american_pit_bull_terrier australian_cattle_dog newfoundland whippet italian_greyhound
""".split()
# Designer crosses (Maltipoo, doodles, ...) are not listed: they have no standard and are described from their
# parent breeds, all of which are in this batch.

WIKIDATA = "https://query.wikidata.org/sparql"
SPARQL = """
SELECT ?b ?bLabel (GROUP_CONCAT(DISTINCT ?alt; separator="|") AS ?alts) (SAMPLE(?article) AS ?wiki)
  (MIN(?m) AS ?mmin) (MAX(?m) AS ?mmax) (MIN(?h) AS ?hmin) (MAX(?h) AS ?hmax)
  (MIN(?life) AS ?lmin) (MAX(?life) AS ?lmax) (GROUP_CONCAT(DISTINCT ?originLabel; separator="|") AS ?origins)
WHERE {
  ?b wdt:P31 wd:Q39367 .
  OPTIONAL { ?b skos:altLabel ?alt FILTER(LANG(?alt) = "en") }
  OPTIONAL { ?b p:P2067/psn:P2067/wikibase:quantityAmount ?m }
  OPTIONAL { ?b p:P2048/psn:P2048/wikibase:quantityAmount ?h }
  OPTIONAL { ?b p:P2250/psv:P2250 [ wikibase:quantityAmount ?life; wikibase:quantityUnit wd:Q577 ] }
  OPTIONAL { ?b wdt:P495 ?origin . ?origin rdfs:label ?originLabel FILTER(LANG(?originLabel) = "en") }
  OPTIONAL { ?article schema:about ?b; schema:isPartOf <https://en.wikipedia.org/> }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
GROUP BY ?b ?bLabel
"""


# ---------------------------------------------------------------------------------------------- known breeds
def known_breeds() -> dict[str, dict]:
    """id → {name, kind, parents} for every breed the app can show: taxonomy + dataset 'auto' classes + model +
    the breed catalog (D-033)."""
    out = {b.id: {"name": b.name, "kind": b.kind, "parents": list(b.parents)} for b in Taxonomy().breeds.values()}
    for path, key in ((TAXONOMY_JSON, None), (LABELS_JSON, "labels")):
        if path.exists():
            rows = json.loads(path.read_text())
            for r in rows[key] if key else rows:
                out.setdefault(r["id"], {"name": r["name"], "kind": r.get("kind", "breed"), "parents": r.get("parents", [])})
    if CATALOG_JSON.exists():
        for r in json.loads(CATALOG_JSON.read_text(encoding="utf-8"))["breeds"]:
            out.setdefault(r["id"], {"name": r["name"], "kind": r["kind"], "parents": r.get("parents", [])})
    return out


def trusted_domains() -> dict[str, str]:
    return json.loads(TRUSTED_FILE.read_text())["domains"]


def is_trusted(url: str, domains: dict[str, str]) -> bool:
    p = urlparse(url)
    host = (p.hostname or "").lower()
    return p.scheme == "https" and any(host == d or host.endswith("." + d) for d in domains)


# ---------------------------------------------------------------------------------------------- validation
def validate(doc: dict, known: dict[str, dict], domains: dict[str, str], filename: str | None = None) -> list[str]:
    """Problems with one breed file. Drafts get structural checks; verified files also need trusted sources."""
    errs: list[str] = []
    bid = doc.get("id")
    if filename and bid != filename:
        errs.append(f"id '{bid}' does not match file name '{filename}'")
    if bid not in known:
        errs.append(f"unknown breed id '{bid}' (not in the taxonomy or the installed model)")
    status = doc.get("status")
    if status not in ("draft", "verified"):
        errs.append(f"status must be 'draft' or 'verified', got {status!r}")
    verified = status == "verified"
    sources = doc.get("sources") or {}
    if not isinstance(sources, dict):
        return errs + ["sources must be an object {key: {title, url}}"]
    for key, s in sources.items():
        if not isinstance(s, dict) or not s.get("title") or not s.get("url"):
            errs.append(f"source '{key}' needs a title and a url")
        elif verified and not is_trusted(s["url"], domains):
            errs.append(f"source '{key}' ({s['url']}) is not on trusted_sources.json")

    def check_src(where: str, src) -> None:
        if not isinstance(src, list) or not src:
            errs.append(f"{where}: cite at least one source")
            return
        for k in src:
            if k not in sources:
                errs.append(f"{where}: unknown source '{k}'")

    facts = doc.get("facts") or {}
    for name, f in facts.items():
        if name not in ALL_FACTS:
            errs.append(f"unknown fact '{name}' (allowed: {', '.join(ALL_FACTS)})")
            continue
        if not isinstance(f, dict) or "value" not in f:
            errs.append(f"{name}: expected {{value, src}}")
            continue
        v = f["value"]
        if name in TEXT_FACTS and not (isinstance(v, str) and v.strip()):
            errs.append(f"{name}: value must be non-empty text")
        if name in LEVEL_FACTS and v not in LEVELS:
            errs.append(f"{name}: value must be one of {LEVELS}")
        if name in RANGE_FACTS:
            lo_ok, hi_ok = RANGE_FACTS[name]
            if not (isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) for x in v) and v[0] <= v[1]):
                errs.append(f"{name}: value must be [min, max]")
            elif not (lo_ok <= v[0] and v[1] <= hi_ok):
                errs.append(f"{name}: {v} is outside the plausible range {lo_ok}–{hi_ok}")
        check_src(name, f.get("src"))

    for i, h in enumerate(doc.get("health") or []):
        if not (isinstance(h, dict) and h.get("condition") and h.get("note")):
            errs.append(f"health[{i}]: needs condition and note")
            continue
        check_src(f"health[{i}] {h['condition']}", h.get("src"))
    for i, ff in enumerate(doc.get("fun_facts") or []):
        if not (isinstance(ff, dict) and ff.get("text")):
            errs.append(f"fun_facts[{i}]: needs text")
            continue
        check_src(f"fun_facts[{i}]", ff.get("src"))

    if verified:
        if not doc.get("reviewed_by") or not doc.get("reviewed_on"):
            errs.append("verified files need reviewed_by and reviewed_on")
        if not facts and not doc.get("health") and not doc.get("fun_facts"):
            errs.append("verified file has no content")
    return errs


def dump(doc: dict) -> str:
    """Pretty JSON for review, with short number lists ([min, max] ranges) kept on one line."""
    text = json.dumps(doc, ensure_ascii=False, indent=2)
    return re.sub(r"\[\s*(-?[\d.]+),\s*(-?[\d.]+)\s*\]", r"[\1, \2]", text) + "\n"


def load_all() -> list[tuple[Path, dict]]:
    return [(p, json.loads(p.read_text())) for p in sorted(BREEDS_DIR.glob("*.json"))]


# ---------------------------------------------------------------------------------------------- build
def app_payload(docs: list[dict], known: dict[str, dict]) -> dict:
    """The app's JSON: verified breeds only, minus review metadata, plus designer → parent ids."""
    breeds = {}
    for d in docs:
        if d.get("status") != "verified":
            continue
        breeds[d["id"]] = {
            k: d[k] for k in ("facts", "health", "fun_facts", "sources") if d.get(k)
        } | {"reviewed_on": d["reviewed_on"]}
    designers = {bid: b["parents"] for bid, b in sorted(known.items()) if b["kind"] == "designer" and b["parents"]}
    return {"version": 1, "breeds": breeds, "designers": designers}


def coverage(docs: list[dict], known: dict[str, dict]) -> str:
    status = {d["id"]: d.get("status") for d in docs}
    ver = [b for b in known if status.get(b) == "verified"]
    pri_missing = [b for b in PRIORITY if status.get(b) != "verified"]
    lines = [
        f"verified {len(ver)} / {len(known)} breeds · drafts {sum(1 for s in status.values() if s == 'draft')}",
        f"batch 1 (priority) verified {len(PRIORITY) - len(pri_missing)} / {len(PRIORITY)}",
    ]
    if pri_missing:
        lines.append("batch 1 still to do: " + " ".join(pri_missing))
    lines += model_coverage(docs, known)
    return "\n".join(lines)


# Product rule (D-013): every class the installed model can predict should have facts; only a few may be missing,
# and shipped breeds shouldn't be thin. Designer crosses count as covered when a parent has facts.
MODEL_COVERAGE_TARGET = 0.9
THIN_MIN_FACTS = 4  # fewer facts than this, or no fun fact, counts as "thin"


def model_coverage(docs: list[dict], known: dict[str, dict], labels_path: Path | None = None) -> list[str]:
    path = labels_path or LABELS_JSON
    if not path.exists():
        return ["model coverage: no fine-tuned model installed (assets/models/breed_labels.json); target applies after install"]
    labels = [r["id"] for r in json.loads(path.read_text())["labels"]]
    shipped = {d["id"]: d for d in docs if d.get("status") == "verified"}

    def covered(bid: str) -> bool:
        if bid in shipped:
            return True
        parents = known.get(bid, {}).get("parents") or []
        return known.get(bid, {}).get("kind") == "designer" and any(p in shipped for p in parents)

    missing = [b for b in labels if not covered(b)]
    thin = [b for b in labels if b in shipped and (len(shipped[b].get("facts") or {}) < THIN_MIN_FACTS or not shipped[b].get("fun_facts"))]
    pct = (len(labels) - len(missing)) / len(labels) if labels else 1.0
    out = [f"model coverage: {len(labels) - len(missing)} / {len(labels)} model classes have facts ({pct:.0%}, target {MODEL_COVERAGE_TARGET:.0%})"
           + ("" if pct >= MODEL_COVERAGE_TARGET else "  ⚠ BELOW TARGET")]
    if missing:
        out.append("  no facts: " + " ".join(missing))
    if thin:
        out.append(f"  thin (< {THIN_MIN_FACTS} facts or no fun fact): " + " ".join(thin))
    return out


COPY_RUN = 8  # our own words: no run of this many words copied from a source
SOURCE_CACHE = REPO / "ml" / "data" / "fact_sources"  # pages saved by kyd_ml.fact_sources (git-ignored)
# A run made only of these words is a list of coat colours ("black and tan, blue and tan, red"), not copied prose.
COLOUR_WORDS = set("""and or with white black tan red brown blue grey gray fawn wolf wheaten cream gold golden yellow
orange liver chocolate sable brindle silver merle tricolour tricolor bicolour bicolor pied ticked roan isabella lemon
apricot mahogany rust beige dark light pale deep""".split())


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _strings(x) -> list[str]:
    if isinstance(x, str):
        return [x]
    if isinstance(x, dict):
        return [s for v in x.values() for s in _strings(v)]
    if isinstance(x, list):
        return [s for v in x for s in _strings(v)]
    return []


def source_texts(doc: dict, cache: Path = SOURCE_CACHE) -> list[str]:
    """Source text for one breed: the file's `_extracted` block plus the cached club pages, when present."""
    import html as htmllib

    texts = _strings(doc.get("_extracted") or {})
    for club in ("akc", "rkc", "ckc"):
        page = cache / club / f"{doc.get('id')}.html"
        if not page.exists():
            continue
        raw = page.read_text(errors="replace")
        texts.append(re.sub(r"<[^>]+>", " ", htmllib.unescape(re.sub(r"<[^>]+>", " ", raw))))
        # AKC keeps its history text in a JSON attribute, which the tag strip above drops.
        for attr in re.findall(r'data-js-props="([^"]*)"', raw):
            texts.append(re.sub(r"<[^>]+>", " ", htmllib.unescape(htmllib.unescape(attr))))
    # The full FCI standard (the file's `_extracted` block holds only excerpts). Its text is cached next to the PDF.
    m = re.search(r"No\.?\s*(\d+)", ((doc.get("sources") or {}).get("fci") or {}).get("title", ""))
    pdf = cache / "fci" / f"std_{m.group(1)}.pdf" if m else None
    if pdf and pdf.exists():
        txt = pdf.with_suffix(".txt")
        if not txt.exists() or txt.stat().st_mtime < pdf.stat().st_mtime:
            try:
                from .fact_sources import pdf_text

                txt.write_text(pdf_text(pdf.read_bytes()))
            except Exception:  # unreadable PDF or pypdf missing: check against the excerpts only
                return texts
        texts.append(txt.read_text())
    return texts


def copied_runs(doc: dict, cache: Path = SOURCE_CACHE, n: int = COPY_RUN) -> list[str]:
    """Our text (text facts + fun facts) that repeats a run of n+ words from a source. Health notes are not
    checked: they name conditions and tests, whose lists legitimately match the source."""
    grams: set[tuple[str, ...]] = set()
    for t in source_texts(doc, cache):
        w = _words(t)
        grams.update(tuple(w[i:i + n]) for i in range(len(w) - n + 1))
    if not grams:
        return []
    ours = [(name, f.get("value")) for name, f in (doc.get("facts") or {}).items() if name in TEXT_FACTS]
    ours += [(f"fun_facts[{i}]", ff.get("text")) for i, ff in enumerate(doc.get("fun_facts") or [])]
    out = []
    for where, text in ours:
        w = _words(text if isinstance(text, str) else "")
        hit = next((w[i:i + n] for i in range(len(w) - n + 1)
                    if tuple(w[i:i + n]) in grams and not set(w[i:i + n]) <= COLOUR_WORDS), None)
        if hit:
            out.append(f"{where}: copies {n}+ words from a source (\"{' '.join(hit)}\"); use our own words")
    return out


def cmd_check(write: bool) -> int:
    known, domains = known_breeds(), trusted_domains()
    files = load_all()
    bad = 0
    for path, doc in files:
        for e in validate(doc, known, domains, filename=path.stem) + copied_runs(doc):
            print(f"✖ {path.relative_to(REPO)}: {e}")
            bad += 1
    if bad:
        print(f"{bad} problem(s); nothing written")
        return 1
    docs = [d for _, d in files]
    if write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(app_payload(docs, known), ensure_ascii=False, separators=(",", ":")) + "\n")
        print(f"wrote {OUT.relative_to(REPO)} ({OUT.stat().st_size // 1024} KB)")
    print(coverage(docs, known))
    return 0


# ---------------------------------------------------------------------------------------------- prefill
def skeleton(bid: str) -> dict:
    return {"id": bid, "status": "draft", "reviewed_by": None, "reviewed_on": None,
            "sources": {}, "facts": {}, "health": [], "fun_facts": []}


def fetch_wikidata() -> list[dict]:
    import requests  # only needed for prefill

    contact = os.environ.get("KYD_CONTACT", "contact-not-set")
    r = requests.get(WIKIDATA, params={"query": SPARQL, "format": "json"}, timeout=120,
                     headers={"User-Agent": f"KnowYourDogFactsBuilder/0.1 ({contact}) python-requests",
                              "Accept": "application/sparql-results+json"})
    r.raise_for_status()
    return r.json()["results"]["bindings"]


def match_wikidata(rows: list[dict], known: dict[str, dict]) -> dict[str, dict]:
    """breed id → Wikidata row, matched by English label/aliases through the taxonomy."""
    tax = Taxonomy()
    by_name = {normalize(b["name"]): bid for bid, b in known.items()}
    out: dict[str, dict] = {}
    for row in rows:
        names = [row["bLabel"]["value"], *(row.get("alts", {}).get("value", "").split("|"))]
        for n in filter(None, names):
            bid = tax.resolve(n, allow_auto=False) or by_name.get(normalize(n))
            if bid and bid in known and bid not in out:
                out[bid] = row
                break
    return out


def prefill_doc(doc: dict, row: dict) -> dict:
    """Fill MISSING facts from Wikidata (never overwrite). Pre-filled facts cite the untrusted 'wikidata' source."""
    def num(k):
        return float(row[k]["value"]) if k in row else None

    qid = row["b"]["value"].rsplit("/", 1)[-1]
    facts = doc.setdefault("facts", {})
    added = []

    def put(name, value):
        if name not in facts and value is not None:
            facts[name] = {"value": value, "src": ["wikidata"]}
            added.append(name)

    if num("mmin") is not None:
        put("weight_kg", [round(num("mmin"), 1), round(num("mmax"), 1)])
    if num("hmin") is not None:
        put("height_cm", [round(num("hmin") * 100), round(num("hmax") * 100)])
    if num("lmin") is not None:
        put("lifespan_years", [round(num("lmin")), round(num("lmax"))])
    origins = row.get("origins", {}).get("value")
    if origins:
        put("origin", ", ".join(sorted(set(origins.split("|")))))
    if added:
        doc.setdefault("sources", {})["wikidata"] = {
            "title": f"Wikidata {qid} (pre-fill only: verify each value, then cite a trusted source)",
            "url": f"https://www.wikidata.org/wiki/{qid}",
        }
    if "wiki" in row:
        doc["_review_links"] = sorted(set(doc.get("_review_links", [])) | {row["wiki"]["value"]})
    return doc


def cmd_prefill(ids: list[str], use_wikidata: bool) -> int:
    known = known_breeds()
    unknown = [i for i in ids if i not in known]
    if unknown:
        print("unknown ids: " + " ".join(unknown))
        return 1
    matched = match_wikidata(fetch_wikidata(), known) if use_wikidata else {}
    BREEDS_DIR.mkdir(parents=True, exist_ok=True)
    created = filled = 0
    for bid in ids:
        path = BREEDS_DIR / f"{bid}.json"
        doc = json.loads(path.read_text()) if path.exists() else skeleton(bid)
        created += not path.exists()
        if doc.get("status") == "verified":
            continue  # never touch reviewed content
        before = set(doc.get("facts", {}))
        if bid in matched:
            prefill_doc(doc, matched[bid])
        filled += len(set(doc.get("facts", {})) - before)
        path.write_text(dump(doc))
    no_match = [i for i in ids if i not in matched] if use_wikidata else []
    print(f"{len(ids)} breeds: {created} new draft files, {filled} values pre-filled from Wikidata")
    if no_match:
        print(f"no Wikidata match ({len(no_match)}): " + " ".join(no_match))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prefill", help="create/extend draft files (Wikidata pre-fill)")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--ids", help="comma-separated breed ids")
    g.add_argument("--priority", action="store_true", help="batch 1 (most common + look-alikes)")
    g.add_argument("--all", action="store_true", help="every known breed")
    p.add_argument("--no-wikidata", action="store_true", help="only create empty draft files")
    sub.add_parser("check", help="validate all breed files")
    sub.add_parser("build", help="validate and write assets/data/breed_facts.json")
    a = ap.parse_args(argv)
    if a.cmd == "prefill":
        ids = a.ids.split(",") if a.ids else PRIORITY if a.priority else sorted(known_breeds())
        return cmd_prefill([i.strip() for i in ids if i.strip()], use_wikidata=not a.no_wikidata)
    return cmd_check(write=a.cmd == "build")


if __name__ == "__main__":
    sys.exit(main())
