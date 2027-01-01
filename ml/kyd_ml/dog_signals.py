"""
"What is my dog telling me?" (PROGRESS 2d): what dog behaviours usually mean, each grounded in a trusted page.

    python -m kyd_ml.dog_signals fetch    # download + extract the pages in ml/dog_signals/pages.txt (cached)
    python -m kyd_ml.dog_signals check    # validate ml/dog_signals/items/*.json
    python -m kyd_ml.dog_signals build    # validate + write assets/data/dog_signals.json (verified only)
    python -m kyd_ml.dog_signals stats

Same grounding as the behavior guide (D-021): word-for-word `evidence` on the cached page, no 8-word run copied,
reward-based only. Extra rule: meanings are never stated as certain ("usually", "often", "can", "may", ...).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

from . import behavior_guide as bg
from . import dog_facts as df
from .taxonomy import REPO

ROOT = REPO / "ml" / "dog_signals"
ITEMS = ROOT / "items"
PAGES = ROOT / "pages.txt"
CACHE = REPO / "ml" / "data" / "dog_signals"
OUT = REPO / "assets" / "data" / "dog_signals.json"

MOODS = ("happy", "relaxed", "curious", "wants_something", "instinct", "worried", "warning", "see_vet")
GROUPS = ("tail", "face_and_eyes", "mouth_and_licking", "body_and_posture", "sounds", "with_you", "play",
          "sleep_and_rest", "sniffing_and_marking", "habits", "with_other_dogs")
HEDGE = re.compile(r"\b(usually|often|can|may|might|could|probably|likely|sometimes|tends? to|seems?|many|most|some|"
                   r"typically|commonly|generally|suggests?|appears?|thought to|mostly)\b", re.I)


def validate(f: dict, domains: list[str], cache: Path = CACHE) -> tuple[list[str], list[str]]:
    errs: list[str] = []
    if not bg.ID_RE.match(f.get("id") or ""):
        errs.append(f"bad id {f.get('id')!r}")
    if f.get("group") not in GROUPS:
        errs.append(f"group {f.get('group')!r} not in {GROUPS}")
    if f.get("status") not in bg.STATUSES:
        errs.append(f"status must be one of {bg.STATUSES}")
    moods = f.get("moods") or []
    if not 1 <= len(moods) <= 3 or len(set(moods)) != len(moods) or any(m not in MOODS for m in moods):
        errs.append(f"moods: 1-3 of {MOODS}, most likely first")
    bg._len(errs, "behavior", f.get("behavior"), 5, 50)
    bg._len(errs, "meaning", f.get("meaning"), 40, 240)
    if not HEDGE.search(f.get("meaning") or ""):
        errs.append("meaning must not sound certain (use usually / often / can / may ...)")
    for key, hi in (("look_for", 200), ("what_to_do", 200), ("vet_note", 200)):
        if f.get(key) is not None:
            bg._len(errs, key, f[key], 15, hi)
    if not f.get("what_to_do"):
        errs.append("what_to_do is required")
    if "see_vet" in moods and not f.get("vet_note"):
        errs.append("see_vet needs a vet_note")
    texts = [f.get(k) or "" for k in ("behavior", "meaning", "look_for", "what_to_do", "vet_note")]
    for t in texts[1:]:
        if t and t[-1] not in ".!?":
            errs.append(f"sentence must end with . ! or ?: {t[-30:]!r}")
    bad = bg.aversive_uses(" ".join(texts))
    if bad:
        errs.append(f"D-021: aversive method: {bad}")
    g, blockers = bg.ground(f, texts, domains, cache)
    return errs + g, blockers


def check_all(cache: Path = CACHE, directory: Path = ITEMS) -> tuple[list[str], list[dict]]:
    domains, errors, items, seen = bg.trusted_domains(), [], [], {}
    for fname, f in bg.load(directory, "items"):
        fid = f.get("id", "?")
        for key in (fid, (f.get("behavior") or "").lower()):
            if key in seen:
                errors.append(f"{fname}: duplicate {key!r} (also in {seen[key]})")
            seen[key] = fname
        errs, blockers = validate(f, domains, cache)
        if f.get("status") == "verified":
            errs += [f"verified but {b}" for b in blockers]
        errors += [f"{fname}: {fid}: {e}" for e in errs]
        items.append(f)
    return errors + bg._dups(items, ("behavior", "meaning")), items


def app_item(f: dict) -> dict:
    out = {k: f[k] for k in ("id", "group", "moods", "behavior", "meaning", "look_for", "what_to_do", "vet_note")
           if f.get(k) is not None}
    out["source"] = {"title": f["source"]["title"], "url": f["source"]["url"]}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("fetch", "check", "build", "stats"))
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        return df.run_fetch(False, pages=PAGES, cache=CACHE, domains=bg.trusted_domains())
    errors, items = check_all()
    for e in errors:
        print(f"  ✖ {e}")
    verified = [f for f in items if f.get("status") == "verified"]
    print(f"dog signals: {len(verified)}/{len(items)} verified · errors {len(errors)}")
    if a.cmd == "stats":
        print("  group:", dict(Counter(f.get("group") for f in items)))
        print("  first mood:", dict(Counter((f.get("moods") or ["?"])[0] for f in items)))
        print("  pages cited:", len({(f.get("source") or {}).get("url") for f in items}))
    if errors:
        return 1
    if a.cmd == "build":
        data = {"version": 1, "items": [app_item(f) for f in sorted(verified, key=lambda f: GROUPS.index(f["group"]))]}
        OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {OUT.relative_to(REPO)} ({len(data['items'])} behaviours)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
