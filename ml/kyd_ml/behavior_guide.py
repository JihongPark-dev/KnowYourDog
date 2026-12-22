"""
Behavior guide (D-021): "Do & don't" (how to treat a dog) + humane training tips, each grounded in a trusted page.

    python -m kyd_ml.behavior_guide fetch    # download + extract the pages in ml/behavior_guide/pages.txt (cached)
    python -m kyd_ml.behavior_guide check    # validate ml/behavior_guide/dos/*.json + training/*.json
    python -m kyd_ml.behavior_guide build    # validate + write assets/data/behavior_guide.json (verified only)
    python -m kyd_ml.behavior_guide stats    # counts per kind / topic / goal

Same grounding rules as the daily dog facts (D-020): every item carries `evidence` quotes copied word for word
from its source page (checked against the cached page text), and its own text shares no 8-word run with the
page. Plus the D-021 rule: reward-based only. Punishment and aversive tools may appear in "don't" items (with the
reason), never in a "do" item or a training tip.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

from . import dog_facts as df
from .taxonomy import REPO

ROOT = REPO / "ml" / "behavior_guide"
DOS_DIR = ROOT / "dos"
TRAINING_DIR = ROOT / "training"
PAGES = ROOT / "pages.txt"
EXTRA_TRUSTED = ROOT / "trusted_sources.json"
CACHE = REPO / "ml" / "data" / "behavior_guide"
OUT = REPO / "assets" / "data" / "behavior_guide.json"

KINDS = ("do", "dont")
DO_TOPICS = ("handling", "voice_and_words", "body_language", "punishment", "play_and_enrichment",
             "routine_and_home", "stress_and_fear", "kids_and_dogs", "greetings", "socialization",
             "training_approach", "gear", "vet_and_care")
GOALS = ("rewards_basics", "name_and_attention", "sit", "down", "stay", "recall", "leash_walking",
         "leave_it_and_drop_it", "targeting", "place_and_settle", "house_training", "crate", "socialization",
         "handling_and_grooming", "puppy_biting", "chewing", "jumping", "barking", "attention_seeking",
         "separation", "begging", "door_manners", "resource_guarding", "digging", "marking", "fear_and_noise",
         "consistency", "kids_and_training", "multi_pet", "car_and_travel", "play_and_games")
LIFE_STAGES = ("puppy", "adult", "senior")
STATUSES = ("draft", "verified")
ID_RE = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*$")
DUP_JACCARD = 0.5

# D-021: reward-based only. These may appear only in "don't" items (with the reason why not).
AVERSIVE = re.compile(
    r"\b(alpha[- ]roll\w*|scruff\w*|shock(?:ing)? collars?|e-?collars?|prong collars?|pinch collars?|choke chains?|"
    r"choke collars?|hit(?:s|ting)?|smack\w*|spank\w*|kick(?:ing)? (?:the|your) dog|spray bottles?|"
    r"rub (?:his|her|its|their|the dog's) nose|yell(?:s|ing)? at|shout(?:s|ing)? at|punish\w*|"
    r"dominance|dominate|leash (?:pop|jerk|correction)s?)\b", re.I)
# a "do"/tip may say what NOT to do ("never hit", "avoid punishment") — those uses are fine
NEGATED = re.compile(r"\b(never|don't|do not|avoid|instead of|rather than|without|not|no)\b[^.;]{0,40}$", re.I)


def trusted_domains() -> list[str]:
    extra = json.loads(EXTRA_TRUSTED.read_text(encoding="utf-8"))["domains"] if EXTRA_TRUSTED.exists() else {}
    return sorted(set(df.trusted_domains()) | set(extra))


def aversive_uses(text: str) -> list[str]:
    """Aversive words in `text` that are not negated just before ("never hit" is fine; "hit" is not)."""
    bad = []
    for m in AVERSIVE.finditer(text or ""):
        before = text[max(0, m.start() - 60):m.start()]
        if not NEGATED.search(before):
            bad.append(m.group(0))
    return bad


def _len(errs: list[str], name: str, s, lo: int, hi: int) -> None:
    if not isinstance(s, str) or not (lo <= len(s) <= hi):
        errs.append(f"{name} length {len(s) if isinstance(s, str) else 'missing'} not in {lo}-{hi}")


def _evidence(f: dict) -> list[str]:
    ev = f.get("evidence")
    return [ev] if isinstance(ev, str) else list(ev or [])


def ground(f: dict, texts: list[str], domains: list[str], cache: Path) -> tuple[list[str], list[str]]:
    """Source, evidence and copy checks shared by both item types."""
    errs, blockers = [], []
    src = f.get("source") or {}
    if not src.get("title") or not src.get("url"):
        errs.append("source needs title + url")
        return errs, blockers
    if not df.is_trusted(src["url"], domains):
        errs.append(f"source not on the trusted list: {src['url']}")
    ev = _evidence(f)
    if not 1 <= len(ev) <= 4:
        errs.append("evidence: 1-4 quotes")
    for q in ev:
        _len(errs, "evidence quote", q, 25, 500)
    page = df.cached(src["url"], cache)
    if page is None:
        blockers.append("source page not cached (run `fetch`), evidence unchecked")
        return errs, blockers
    body = df.norm(page["text"])
    for q in ev:
        if isinstance(q, str) and df.norm(q) not in body:
            errs.append(f"evidence quote not found word for word on the page: {q[:60]!r}")
    page_grams = df.ngrams(page["text"])
    for t in texts:
        copied = df.ngrams(t) & page_grams
        if copied:
            errs.append(f"text copies the page ({df.COPY_N}+ words): {sorted(copied)[0]!r}")
            break
    return errs, blockers


def validate_do(f: dict, domains: list[str], cache: Path = CACHE) -> tuple[list[str], list[str]]:
    errs = []
    if not ID_RE.match(f.get("id") or ""):
        errs.append(f"bad id {f.get('id')!r}")
    if f.get("kind") not in KINDS:
        errs.append(f"kind must be one of {KINDS}")
    if f.get("topic") not in DO_TOPICS:
        errs.append(f"topic {f.get('topic')!r} not in {DO_TOPICS}")
    if f.get("status") not in STATUSES:
        errs.append(f"status must be one of {STATUSES}")
    _len(errs, "title", f.get("title"), 10, 80)
    _len(errs, "why", f.get("why"), 40, 260)
    if isinstance(f.get("why"), str) and f["why"][-1:] not in ".!?":
        errs.append("why must end with . ! or ?")
    if f.get("kind") == "do":
        bad = aversive_uses(f"{f.get('title', '')}. {f.get('why', '')}")
        if bad:
            errs.append(f"D-021: aversive method in a 'do' item: {bad}")
    g_errs, blockers = ground(f, [f.get("title", ""), f.get("why", "")], domains, cache)
    return errs + g_errs, blockers


def validate_tip(f: dict, domains: list[str], cache: Path = CACHE) -> tuple[list[str], list[str]]:
    errs = []
    if not ID_RE.match(f.get("id") or ""):
        errs.append(f"bad id {f.get('id')!r}")
    if f.get("goal") not in GOALS:
        errs.append(f"goal {f.get('goal')!r} not in {GOALS}")
    if f.get("status") not in STATUSES:
        errs.append(f"status must be one of {STATUSES}")
    stages = f.get("life_stages") or []
    if not stages or any(s not in LIFE_STAGES for s in stages):
        errs.append(f"life_stages must be a non-empty subset of {LIFE_STAGES}")
    _len(errs, "title", f.get("title"), 10, 70)
    _len(errs, "summary", f.get("summary"), 40, 220)
    steps, mistakes = f.get("steps") or [], f.get("mistakes") or []
    if not 2 <= len(steps) <= 8:
        errs.append("steps: 2-8")
    if len(mistakes) > 4:
        errs.append("mistakes: at most 4")
    for i, s in enumerate(steps):
        _len(errs, f"steps[{i}]", s, 10, 200)
    for i, s in enumerate(mistakes):
        _len(errs, f"mistakes[{i}]", s, 10, 200)
    bad = aversive_uses(" ".join([f.get("title", ""), f.get("summary", ""), *map(str, steps)]))
    if bad:
        errs.append(f"D-021: aversive method in a training tip: {bad}")
    texts = [f.get("title", ""), f.get("summary", ""), *map(str, steps), *map(str, mistakes)]
    g_errs, blockers = ground(f, texts, domains, cache)
    return errs + g_errs, blockers


def load(directory: Path, key: str) -> list[tuple[str, dict]]:
    out = []
    for p in sorted(directory.glob("*.json")):
        for f in json.loads(p.read_text(encoding="utf-8")).get(key, []):
            out.append((p.name, f))
    return out


def _dups(items: list[dict], fields: tuple[str, ...]) -> list[str]:
    sets = [(f.get("id"), set(df.words(" ".join(str(f.get(k, "")) for k in fields))) - df.STOP) for f in items]
    errs = []
    for i in range(len(sets)):
        for j in range(i + 1, len(sets)):
            a, b = sets[i][1], sets[j][1]
            if a and b and len(a & b) / len(a | b) >= DUP_JACCARD:
                errs.append(f"near-duplicate: {sets[i][0]} / {sets[j][0]}")
    return errs


def check_all(cache: Path = CACHE) -> tuple[list[str], list[tuple[str, list[str]]], list[dict], list[dict]]:
    domains = trusted_domains()
    errors, blocked, dos, tips = [], [], [], []
    seen: dict[str, str] = {}
    for kind, directory, key, fn, bucket in (("do", DOS_DIR, "items", validate_do, dos),
                                             ("tip", TRAINING_DIR, "tips", validate_tip, tips)):
        for fname, f in load(directory, key):
            fid = f.get("id", "?")
            if fid in seen:
                errors.append(f"{fname}: duplicate id {fid} (also in {seen[fid]})")
            seen[fid] = fname
            errs, blockers = fn(f, domains, cache)
            errors += [f"{fname}: {fid}: {e}" for e in errs]
            if f.get("status") == "verified":
                errors += [f"{fname}: {fid}: verified but {b}" for b in blockers]
            elif blockers:
                blocked.append((fid, blockers))
            bucket.append(f)
    errors += _dups(dos, ("title", "why"))
    errors += _dups(tips, ("title", "summary"))
    return errors, blocked, dos, tips


def app_do(f: dict) -> dict:
    return {k: f[k] for k in ("id", "kind", "topic", "title", "why")} | \
        {"source": {"title": f["source"]["title"], "url": f["source"]["url"]}}


def app_tip(f: dict) -> dict:
    out = {k: f[k] for k in ("id", "goal", "title", "life_stages", "summary", "steps")}
    out["mistakes"] = f.get("mistakes", [])
    out["source"] = {"title": f["source"]["title"], "url": f["source"]["url"]}
    return out


def run_check(write: bool) -> int:
    errors, blocked, dos, tips = check_all()
    for e in errors:
        print(f"  ✖ {e}")
    for fid, bl in blocked[:20]:
        print(f"  draft {fid}: {'; '.join(bl)}")
    vd = [f for f in dos if f.get("status") == "verified"]
    vt = [f for f in tips if f.get("status") == "verified"]
    print(f"behavior guide: do/don't {len(vd)}/{len(dos)} verified · training tips {len(vt)}/{len(tips)} verified"
          f" · errors {len(errors)}")
    if errors:
        return 1
    if write:
        order = {t: i for i, t in enumerate(DO_TOPICS)}
        gorder = {g: i for i, g in enumerate(GOALS)}
        data = {"version": 1,
                "dos": [app_do(f) for f in sorted(vd, key=lambda f: (order[f["topic"]], f["kind"] != "do"))],
                "training": [app_tip(f) for f in sorted(vt, key=lambda f: gorder[f["goal"]])]}
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {OUT.relative_to(REPO)} ({len(data['dos'])} do/don't, {len(data['training'])} tips)")
    return 0


def run_stats() -> int:
    _, _, dos, tips = check_all()
    print(f"do/don't: {len(dos)}  kind: {dict(Counter(f.get('kind') for f in dos))}")
    print("  topic:", dict(Counter(f.get("topic") for f in dos)))
    print(f"training tips: {len(tips)}")
    print("  goal:", dict(Counter(f.get("goal") for f in tips)))
    print("  life stage:", dict(Counter(s for f in tips for s in f.get("life_stages", []))))
    pages = Counter((f.get("source") or {}).get("url") for f in dos + tips)
    print(f"pages cited: {len(pages)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("fetch", "check", "build", "stats"))
    ap.add_argument("--refresh", action="store_true", help="fetch: re-download cached pages")
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        return df.run_fetch(a.refresh, pages=PAGES, cache=CACHE, domains=trusted_domains())
    if a.cmd == "stats":
        return run_stats()
    return run_check(write=a.cmd == "build")


if __name__ == "__main__":
    sys.exit(main())
