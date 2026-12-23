"""
Seasonal safety (D-026): heat, cold, water, pests, storms, fireworks and holiday hazards for dogs, each item grounded
in a trusted page (AKC, ASPCA, RSPCA, Humane World), with the months it applies to so the app can surface it on time.

    python -m kyd_ml.seasonal fetch    # download + extract ml/seasonal/pages.txt (cached; ASPCA Crawl-delay 10 s)
    python -m kyd_ml.seasonal check    # validate ml/seasonal/items/*.json
    python -m kyd_ml.seasonal build    # validate + write assets/data/seasonal.json (verified only)
    python -m kyd_ml.seasonal stats

Same grounding as D-020/D-021: `evidence` quotes copied word for word from the cited page, item text in our own
words (no 8-word run copied). "Do" items must be humane (no punishment for fear, D-021).
Months are for the Northern Hemisphere; the app shifts them by 6 for the Southern Hemisphere.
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

ROOT = REPO / "ml" / "seasonal"
ITEMS_DIR = ROOT / "items"
PAGES = ROOT / "pages.txt"
CACHE = REPO / "ml" / "data" / "seasonal"
OUT = REPO / "assets" / "data" / "seasonal.json"

KINDS = ("do", "dont", "sign")
CATEGORIES = ("heat", "cold", "water", "pests", "garden", "noise", "disaster", "outdoors", "holiday")
OCCASIONS = ("new_year", "valentines", "easter", "july_4", "back_to_school", "halloween", "thanksgiving",
             "winter_holidays")
STATUSES = ("draft", "verified")
ID_RE = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*$")
DUP_JACCARD = 0.5


def validate_item(f: dict, domains: list[str], cache: Path = CACHE) -> tuple[list[str], list[str]]:
    errs = []
    if not ID_RE.match(f.get("id") or ""):
        errs.append(f"bad id {f.get('id')!r}")
    if f.get("kind") not in KINDS:
        errs.append(f"kind must be one of {KINDS}")
    if f.get("category") not in CATEGORIES:
        errs.append(f"category {f.get('category')!r} not in {CATEGORIES}")
    occ = f.get("occasion")
    if f.get("category") == "holiday" and occ not in OCCASIONS:
        errs.append(f"holiday items need an occasion in {OCCASIONS}")
    if occ is not None and occ not in OCCASIONS:
        errs.append(f"occasion {occ!r} not in {OCCASIONS}")
    months = f.get("months")
    if not (isinstance(months, list) and months and all(isinstance(m, int) and 1 <= m <= 12 for m in months)
            and len(set(months)) == len(months)):
        errs.append("months must be a non-empty list of distinct 1-12")
    if "urgent" in f and not isinstance(f["urgent"], bool):
        errs.append("urgent must be true/false")
    if f.get("urgent") and f.get("kind") != "sign":
        errs.append("urgent is only for kind 'sign' (signs that need a vet now)")
    if f.get("status") not in STATUSES:
        errs.append(f"status must be one of {STATUSES}")
    bg._len(errs, "title", f.get("title"), 10, 80)
    bg._len(errs, "why", f.get("why"), 40, 260)
    if isinstance(f.get("why"), str) and f["why"][-1:] not in ".!?":
        errs.append("why must end with . ! or ?")
    if f.get("kind") == "do":
        bad = bg.aversive_uses(f"{f.get('title', '')}. {f.get('why', '')}")
        if bad:
            errs.append(f"D-021: aversive method in a 'do' item: {bad}")
    g_errs, blockers = bg.ground(f, [f.get("title", ""), f.get("why", "")], domains, cache)
    return errs + g_errs, blockers


def check_all(cache: Path = CACHE) -> tuple[list[str], list[tuple[str, list[str]]], list[dict]]:
    domains = bg.trusted_domains()
    items = bg.load(ITEMS_DIR, "items")
    errors: list[str] = []
    blocked: list[tuple[str, list[str]]] = []
    ok: list[dict] = []
    seen: set[str] = set()
    for fname, f in items:
        errs, blockers = validate_item(f, domains, cache)
        if f.get("id") in seen:
            errs.append("duplicate id")
        seen.add(f.get("id"))
        for e in errs:
            errors.append(f"{fname} {f.get('id', '?')}: {e}")
        if blockers:
            blocked.append((f.get("id", "?"), blockers))
        if not errs and not blockers:
            ok.append(f)
    errors += bg._dups([f for _, f in items], ("title", "why"))
    return errors, blocked, ok


def app_item(f: dict) -> dict:
    out = {k: f[k] for k in ("id", "kind", "category", "months", "title", "why")}
    if f.get("occasion"):
        out["occasion"] = f["occasion"]
    if f.get("urgent"):
        out["urgent"] = True
    out["source"] = {"title": f["source"]["title"], "url": f["source"]["url"]}
    return out


def run_check(write: bool) -> int:
    errors, blocked, ok = check_all()
    for e in errors:
        print(f"  ERROR: {e}")
    for fid, b in blocked[:10]:
        print(f"  blocked {fid}: {b}")
    verified = [f for f in ok if f.get("status") == "verified"]
    print(f"{len(ok)} valid ({len(verified)} verified), {len(errors)} errors, {len(blocked)} blocked")
    if write:
        if errors:
            print("not written: fix the errors first")
            return 1
        kind_order = {k: i for i, k in enumerate(KINDS)}
        items = sorted(verified, key=lambda f: (CATEGORIES.index(f["category"]), f.get("occasion") or "",
                                                kind_order[f["kind"]], f["id"]))
        OUT.write_text(json.dumps({"version": 1, "hemisphere": "north", "items": [app_item(f) for f in items]},
                                  ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {OUT.relative_to(REPO)} ({len(items)} items, {OUT.stat().st_size // 1024} KB)")
    return 1 if errors else 0


def run_stats() -> int:
    _, _, ok = check_all()
    print(f"{len(ok)} valid items")
    print("category:", dict(Counter(f["category"] for f in ok).most_common()))
    print("occasion:", dict(Counter(f.get("occasion") for f in ok if f.get("occasion")).most_common()))
    print("kind:", dict(Counter(f["kind"] for f in ok)), "urgent:", sum(bool(f.get("urgent")) for f in ok))
    print("per month:", {m: sum(m in f["months"] for f in ok) for m in range(1, 13)})
    print("source:", dict(Counter(re.sub(r"^https://(?:www\.)?([^/]+).*", r"\1", f["source"]["url"]) for f in ok)))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--refresh", action="store_true")
    for c in ("check", "build", "stats"):
        sub.add_parser(c)
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        return df.run_fetch(a.refresh, pages=PAGES, cache=CACHE, domains=bg.trusted_domains())
    if a.cmd == "check":
        return run_check(write=False)
    if a.cmd == "build":
        return run_check(write=True)
    return run_stats()


if __name__ == "__main__":
    sys.exit(main())
