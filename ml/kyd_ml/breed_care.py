"""
Breed care tips (D-025): grooming, exercise, training and (breed-specific) nutrition tips per AKC breed, in our own
words, each checked against the AKC breed page's care paragraph. Reuses the breed health cache (D-024).

    python -m kyd_ml.breed_health fetch   # (once) caches the AKC care paragraphs too
    python -m kyd_ml.breed_care check     # validate ml/breed_care/tips/*.json against the cached AKC text
    python -m kyd_ml.breed_care build     # check + write assets/data/breed_care.json
    python -m kyd_ml.breed_care stats

Tip files: {"breeds": {slug: {"grooming": [tip], "exercise": [...], "training": [...], "nutrition": [...]}}},
tip = {"tip": "...", "evidence": ["quote", ...]}. Evidence must appear word for word in THAT topic's AKC paragraph;
the tip may not share an 8-word run with it. Training tips must be reward-based (no aversive methods, D-021).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

from .breed_health import cached_breeds, taxonomy_ids
from .taxonomy import REPO

ROOT = REPO / "ml" / "breed_care"
TIPS_DIR = ROOT / "tips"
OUT = REPO / "assets" / "data" / "breed_care.json"

TOPICS = {"grooming": "akc_org_grooming", "exercise": "akc_org_exercise", "training": "akc_org_training",
          "nutrition": "akc_org_nutrition"}
MAX_TIPS = {"grooming": 4, "exercise": 4, "training": 4, "nutrition": 2}
TIP_MIN, TIP_MAX = 30, 200
EVIDENCE_MIN, EVIDENCE_MAX = 15, 400
DUP_JACCARD = 0.6  # two tips in the same breed + topic this similar = the same tip
# Diet advice that belongs with a vet, not a breed page (D-025): raw feeding, grain-free / grain avoidance, exact
# protein or fat levels, fish/lamb or low-carb diets, supplements. Allowed only when negated ("don't add supplements").
DIET_FLAG = re.compile(r"\b(?:raw|grain[- ]?free|grains?|corn|soy|fish|lamb|low[- ]carb|supplements?|"
                       r"(?:high|low|lower|higher|moderate)[- ]protein|protein)\b|\b\d+(?:\.\d+)?\s*(?:%|percent\b)", re.I)


def load_tips() -> dict[str, tuple[Path, dict]]:
    out: dict[str, tuple[Path, dict]] = {}
    for f in sorted(TIPS_DIR.glob("*.json")):
        for slug, topics in json.loads(f.read_text(encoding="utf-8"))["breeds"].items():
            if slug in out:
                raise SystemExit(f"{slug} appears in both {out[slug][0].name} and {f.name}")
            out[slug] = (f, topics)
    return out


def validate_tip(t: dict, topic: str, page_text: str) -> list[str]:
    from .behavior_guide import aversive_uses
    from .dog_facts import ngrams, norm

    errs = []
    tip, ev = t.get("tip", ""), t.get("evidence") or []
    if not TIP_MIN <= len(tip) <= TIP_MAX:
        errs.append(f"tip length {len(tip)} not in {TIP_MIN}-{TIP_MAX}")
    if not ev:
        errs.append("missing evidence")
    page = norm(page_text)
    for q in ev if isinstance(ev, list) else [ev]:
        if not EVIDENCE_MIN <= len(q) <= EVIDENCE_MAX:
            errs.append(f"evidence length {len(q)} not in {EVIDENCE_MIN}-{EVIDENCE_MAX}")
        elif norm(q) not in page:
            errs.append(f"evidence not found in the AKC {topic} text: {q[:70]!r}")
    copied = ngrams(tip) & ngrams(page_text)
    if copied:
        errs.append(f"tip copies the page: {sorted(copied)[0]!r}")
    bad = aversive_uses(tip)
    if bad:
        errs.append(f"aversive wording {bad} (reward-based only, D-021)")
    if topic == "nutrition":
        diet = diet_claims(tip)
        if diet:
            errs.append(f"diet advice {diet} belongs with a vet (D-025); keep only weight / growth / feeding-habit tips")
    return errs


def diet_claims(text: str) -> list[str]:
    """DIET_FLAG words not negated just before ("don't add calcium supplements" is fine)."""
    from .behavior_guide import NEGATED

    return [m.group(0) for m in DIET_FLAG.finditer(text) if not NEGATED.search(text[:m.start()])]


def _jaccard(a: str, b: str) -> float:
    from .dog_facts import STOP, words

    x, y = set(words(a)) - STOP, set(words(b)) - STOP
    return len(x & y) / max(1, len(x | y))


def assemble() -> tuple[dict, list[str], list[str]]:
    breeds = cached_breeds()
    tips = load_tips() if TIPS_DIR.exists() else {}
    tax = taxonomy_ids(breeds)
    errors: list[str] = []
    warnings: list[str] = []
    for slug in tips:
        if slug not in breeds:
            errors.append(f"{slug}: not an AKC breed slug in the cache")
    out: dict[str, dict] = {}
    for slug, rec in breeds.items():
        if slug not in tips:
            continue
        f, topics = tips[slug]
        entry = {"name": rec.get("display_name") or slug, "breed_id": tax.get(slug), "url": rec["url"], "care": {}}
        for topic, items in topics.items():
            if topic not in TOPICS:
                errors.append(f"{f.name} {slug}: unknown topic {topic!r}")
                continue
            if len(items) > MAX_TIPS[topic]:
                errors.append(f"{f.name} {slug}.{topic}: {len(items)} tips (max {MAX_TIPS[topic]})")
            text = rec.get("text", {}).get(TOPICS[topic], "")
            kept = []
            for i, t in enumerate(items):
                errs = validate_tip(t, topic, text)
                for j in range(i):
                    if _jaccard(t.get("tip", ""), items[j].get("tip", "")) >= DUP_JACCARD:
                        errs.append(f"near-duplicate of tip {j}")
                for e in errs:
                    errors.append(f"{f.name} {slug}.{topic}[{i}]: {e}")
                if not errs:
                    kept.append(t["tip"])
            if kept:
                entry["care"][topic] = kept
        if not entry["care"]:
            warnings.append(f"{slug}: no care tips")
        out[slug] = entry
    missing = [s for s, r in breeds.items() if s not in tips and r.get("has_health")]
    if missing:
        warnings.append(f"{len(missing)} AKC breeds have no tip file entry, e.g. {', '.join(missing[:5])}")
    add_other_sources(out, errors, {e["breed_id"] for e in out.values() if e.get("breed_id")})
    return out, errors, warnings


# --- breeds without an AKC page: Royal Kennel Club / Canadian Kennel Club text (2026-12-29) ---------------------
# Tip files in tips_other/*.json: {"breeds": {breed_id: {topic: [{"tip", "evidence", "src": "rkc"|"ckc"}]}}}.
# Evidence is checked against that club's text cached in the breed's facts file (ml/breed_facts/breeds/<id>.json,
# `_extracted`, filled by `kyd_ml.fact_sources`), so every tip still points at a trusted page (D-011).
OTHER_DIR = ROOT / "tips_other"
FACTS_DIR = REPO / "ml" / "breed_facts" / "breeds"
OTHER_FIELDS = {
    "rkc": {"grooming": ["Grooming", "Coat length", "Sheds"], "exercise": ["Exercise", "Size", "Town or country"]},
    "ckc": {"grooming": ["Grooming", "Coat"], "exercise": ["Activity Level"],
            "training": ["Training, Socialization & Breed Specific Traits"]},
}


def catalog_names() -> dict[str, str]:
    data = json.loads((REPO / "assets" / "data" / "breed_catalog.json").read_text(encoding="utf-8"))
    return {b["id"]: b["name"] for b in data["breeds"]}


def other_source_text(facts: dict, src: str, topic: str) -> str:
    """The club text a tip of this topic may quote: RKC fields as "Field: value", CKC paragraphs as they are."""
    ex = facts.get("_extracted", {})
    fields = OTHER_FIELDS.get(src, {}).get(topic, [])
    if src == "rkc":
        rkc = ex.get("rkc", {})
        return "\n".join(f"{k}: {rkc[k]}" for k in fields if rkc.get(k))
    ckc = ex.get("ckc_text", {})
    return "\n".join(ckc[k] for k in fields if ckc.get(k))


def add_other_sources(out: dict, errors: list[str], akc_ids: set[str]) -> None:
    if not OTHER_DIR.exists():
        return
    for f in sorted(OTHER_DIR.glob("*.json")):
        for bid, topics in json.loads(f.read_text(encoding="utf-8"))["breeds"].items():
            path = FACTS_DIR / f"{bid}.json"
            if bid in akc_ids or bid in out:
                errors.append(f"{f.name} {bid}: already has AKC care tips")
                continue
            if not path.exists():
                errors.append(f"{f.name} {bid}: no breed facts file (needs its cached club text)")
                continue
            facts = json.loads(path.read_text(encoding="utf-8"))
            used: list[str] = []
            entry = {"name": bid, "breed_id": bid, "url": "", "care": {}}
            for topic, items in topics.items():
                if topic not in TOPICS:
                    errors.append(f"{f.name} {bid}: unknown topic {topic!r}")
                    continue
                if len(items) > MAX_TIPS[topic]:
                    errors.append(f"{f.name} {bid}.{topic}: {len(items)} tips (max {MAX_TIPS[topic]})")
                kept = []
                for i, t in enumerate(items):
                    src = t.get("src")
                    page = facts.get("sources", {}).get(src, {}).get("url")
                    if src not in OTHER_FIELDS or not page:
                        errors.append(f"{f.name} {bid}.{topic}[{i}]: src must be rkc or ckc with a page in the facts file")
                        continue
                    errs = validate_tip(t, topic, other_source_text(facts, src, topic))
                    errs = [e.replace("the AKC", f"the {src.upper()}") for e in errs]
                    for j in range(i):
                        if _jaccard(t.get("tip", ""), items[j].get("tip", "")) >= DUP_JACCARD:
                            errs.append(f"near-duplicate of tip {j}")
                    for e in errs:
                        errors.append(f"{f.name} {bid}.{topic}[{i}]: {e}")
                    if not errs:
                        kept.append(t["tip"])
                        used.append(page)
                if kept:
                    entry["care"][topic] = kept
            if entry["care"]:
                entry["name"] = catalog_names().get(bid, bid)
                entry["url"] = used[0]
                if len(set(used)) > 1:  # tips from both clubs: credit every page
                    entry["also"] = sorted(set(used) - {used[0]})
                out[bid] = entry


def run_check(write: bool) -> int:
    breeds, errors, warnings = assemble()
    for w in warnings[:20]:
        print(f"  warning: {w}")
    for e in errors:
        print(f"  ERROR: {e}")
    n = Counter(t for b in breeds.values() for t, items in b["care"].items() for _ in items)
    print(f"{len(breeds)} breeds; tips {sum(n.values())} {dict(n)}; {len(errors)} errors")
    if write:
        if errors:
            print("not written: fix the errors first")
            return 1
        OUT.write_text(json.dumps({
            "version": 1,
            "source": {"name": "American Kennel Club breed pages (care sections); breeds without an AKC page: "
                       "The Royal Kennel Club or Canadian Kennel Club breed pages (each entry's url)",
                       "url": "https://www.akc.org/dog-breeds/"},
            "breeds": breeds,
        }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {OUT.relative_to(REPO)} ({OUT.stat().st_size // 1024} KB)")
    return 1 if errors else 0


def run_stats() -> int:
    breeds, errors, _ = assemble()
    per = Counter(len(b["care"]) for b in breeds.values())
    print(f"breeds {len(breeds)}, errors {len(errors)}, topics per breed {dict(sorted(per.items()))}")
    for topic in TOPICS:
        print(f"  {topic}: {sum(len(b['care'].get(topic, [])) for b in breeds.values())} tips, "
              f"{sum(bool(b['care'].get(topic)) for b in breeds.values())} breeds")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("check", "build", "stats"):
        sub.add_parser(c)
    a = ap.parse_args(argv)
    if a.cmd == "check":
        return run_check(write=False)
    if a.cmd == "build":
        return run_check(write=True)
    return run_stats()


if __name__ == "__main__":
    sys.exit(main())
