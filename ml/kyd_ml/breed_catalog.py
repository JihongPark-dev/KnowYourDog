"""
Breed catalog (D-033): every breed the app can offer in the manual picker, independent of the scan model.

    python -m kyd_ml.breed_catalog check              # build in memory, run the checks
    python -m kyd_ml.breed_catalog build              # check + write assets/data/breed_catalog.json
    python -m kyd_ml.breed_catalog stats [--unmatched]   # --unmatched: breeds only one club lists

Sources: the breed lists of the AKC, the Royal Kennel Club, the Canadian Kennel Club and the FCI (cached by
kyd_ml.fact_sources under ml/data/fact_sources/), plus our taxonomy (designer crosses, model classes) and the breeds
that have reviewed facts. One entry per breed: names that differ between clubs are merged by the taxonomy aliases,
the club matchers, a spelling key, and the reviewed rules in ml/breed_catalog/merge.json. FCI breeds are named
in English from their page address (the official name, often native, is kept as another name).
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from collections import defaultdict

from . import fact_sources as fs
from .breed_facts import BREEDS_DIR
from .taxonomy import REPO, Taxonomy, normalize

MERGE = REPO / "ml" / "breed_catalog" / "merge.json"
OUT = REPO / "assets" / "data" / "breed_catalog.json"
LABELS = REPO / "assets" / "models" / "breed_labels.json"
CLUBS = ("akc", "rkc", "ckc", "fci")  # name preference order
CLUB_LIST_URLS = {
    "akc": "https://www.akc.org/dog-breeds/",
    "rkc": "https://www.royalkennelclub.com/search/breeds-a-to-z/",
    "ckc": "https://www.ckc.ca/en/breeds/",
    "fci": "https://www.fci.be/en/nomenclature/",
}
SMALL = {"de", "du", "des", "del", "dell", "della", "la", "le", "of", "and", "the", "d", "da", "di", "a", "en"}


def title(name: str) -> str:
    """Club list name → display case: 'GRAND BLEU DE GASCOGNE' → 'Grand Bleu de Gascogne'."""
    out = []
    for i, w in enumerate(name.replace("-", " ").split()):
        w = w.lower() if w.isupper() or w.islower() else w
        out.append(w if i and w in SMALL else w[:1].upper() + w[1:])
    return " ".join(out)


def spelling_key(name: str) -> str:
    """Club-independent key: word order, 'and', 'dog', hyphens and spaces don't matter."""
    n = normalize(name)
    return "".join(sorted(re.sub(r"\b(and|dog|the)\b", " ", n).split()))


def base_breeds() -> dict[str, dict]:
    """Breeds we already know: taxonomy (incl. designer crosses) and the installed model.
    Breed-facts files are NOT an input: their ids for catalog-only breeds come from this catalog, and feeding
    them back (with names made from the id, e.g. "Collie Smooth") broke club-name matching."""
    out = {b.id: {"name": b.name, "kind": b.kind, "parents": list(b.parents)} for b in Taxonomy().breeds.values()}
    if LABELS.exists():
        for r in json.loads(LABELS.read_text(encoding="utf-8"))["labels"]:
            out.setdefault(r["id"], {"name": r["name"], "kind": r.get("kind", "breed"), "parents": r.get("parents", [])})
    return out


def club_entries(base: dict[str, dict]) -> list[dict]:
    """Every club list entry: {club, name, url, id (if a club matcher placed it on a known breed)}."""
    fci, akc, rkc, ckc = fs.fci_index(), fs.akc_index(), fs.rkc_index(), fs.ckc_index()
    fci_m = {e["no"]: bid for bid, e in fs.fci_match(fci, base).items()}
    akc_m = {u: bid for bid, u in fs.akc_match(akc, base).items()}
    rkc_m = {u: bid for bid, u in fs.rkc_match(rkc, base).items()}
    ckc_m = {u: bid for bid, u in fs.ckc_match(ckc, base).items()}
    out = []
    for e in fci:  # the official name may be native ("GALGO ESPAÑOL"); the page URL carries the English one
        english = re.sub(r"-\d+\.html$", "", e["page"].rsplit("/", 1)[-1]).replace("-", " ")
        out.append({"club": "fci", "name": title(english), "native": title(e["name"]), "url": e["page"],
                    "id": fci_m.get(e["no"])})
    out += [{"club": "akc", "name": e["name"], "url": e["url"], "id": akc_m.get(e["url"])} for e in akc.values()]
    out += [{"club": "rkc", "name": title(re.sub(r"-imp$", "", s).replace("-", " ")), "url": u, "id": rkc_m.get(u)}
            for s, u in rkc.items()]
    out += [{"club": "ckc", "name": title(re.sub(r"-\d+$", "", s).replace("-", " ")), "url": u, "id": ckc_m.get(u)}
            for s, u in ckc.items()]
    return out


def build_catalog(base: dict[str, dict], entries: list[dict], merge: dict) -> tuple[list[dict], list[dict], list[str]]:
    """(catalog rows sorted by name, [], problems)."""
    tax = Taxonomy()
    rules = {**merge["same"], **merge["varieties"]}
    used_rules: set[str] = set()
    # 1. place every entry on an id
    clusters: dict[str, list[dict]] = defaultdict(list)
    for e in entries:
        n = normalize(e["name"])
        keys = [k for k in (n, normalize(e.get("native", ""))) if k in rules]
        used_rules.update(keys)
        hit = keys[0] if keys else None
        if hit:
            e["id"] = rules[hit]
            e["variety"] = hit in merge["varieties"]
            used_rules.add(hit)
            n = hit
        elif not e["id"]:
            e["id"] = tax.resolve(e["name"], allow_auto=False)
        if not e["id"] or (e["id"] not in base and n not in rules):
            clusters[spelling_key(e["name"])].append(e)
    for group in clusters.values():  # unknown breeds: one id per spelling key, named after the preferred club
        if all(e["id"] for e in group):
            continue
        best = min(group, key=lambda e: CLUBS.index(e["club"]))
        bid = normalize(best["name"]).replace(" ", "_")
        for e in group:
            e["id"] = e["id"] or bid
    # 2. group by id
    by_id: dict[str, list[dict]] = defaultdict(list)
    for e in entries:
        by_id[e["id"]].append(e)
    rows, problems = [], []
    for bid in sorted(set(by_id) | set(base)):
        es = by_id.get(bid, [])
        clubs = {c: next(e["url"] for e in es if e["club"] == c) for c in CLUBS if any(e["club"] == c for e in es)}
        b = base.get(bid, {})
        ordered = sorted(es, key=lambda e: CLUBS.index(e["club"]))
        name = merge["names"].get(bid) or b.get("name") or ordered[0]["name"]
        aka: list[str] = []
        for e in ordered:
            if e.get("variety"):
                continue  # "Dachshund Miniature Long Haired" is a variety, not another name
            for n in (e["name"], e.get("native", "")):
                if n and spelling_key(n) != spelling_key(name) and all(spelling_key(n) != spelling_key(a) for a in aka):
                    aka.append(n)
        row = {"id": bid, "name": name, "kind": b.get("kind", "breed")}
        if b.get("parents"):
            row["parents"] = b["parents"]
        if aka:
            row["aka"] = aka[:6]
        row["clubs"] = clubs
        rows.append(row)
    rows.sort(key=lambda r: (normalize(r["name"]), r["id"]))
    # 3. checks
    ids = {r["id"] for r in rows}
    seen: dict[str, str] = {}
    for r in rows:
        k = normalize(r["name"])
        if k in seen:
            problems.append(f"same display name for {seen[k]} and {r['id']}: {r['name']}")
        seen[k] = r["id"]
        for p in r.get("parents", []):
            if p not in ids:
                problems.append(f"{r['id']}: parent {p} not in the catalog")
    for t in set(rules.values()):
        if t not in ids:
            problems.append(f"merge.json target {t} is not in the catalog")
    distinct = {tuple(sorted(p)) for p in merge["distinct"]}
    keys = sorted(ids)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if (a, b) in distinct:
                continue
            if a.replace("_", "") == b.replace("_", "") or difflib.SequenceMatcher(None, a, b).ratio() >= 0.92:
                problems.append(f"possible duplicate: {a} / {b} (merge it in merge.json or list it under 'distinct')")
    unused = sorted(set(rules) - used_rules)
    if unused:
        problems.append(f"merge.json rules that matched no club name: {unused}")
    return rows, [], problems


def payload(rows: list[dict]) -> dict:
    return {"version": 1, "sources": CLUB_LIST_URLS, "breeds": rows}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check", "build", "stats"])
    ap.add_argument("--unmatched", action="store_true", help="stats: list single-club breeds (merge candidates)")
    a = ap.parse_args(argv)
    merge = json.loads(MERGE.read_text(encoding="utf-8"))
    base = base_breeds()
    rows, _, problems = build_catalog(base, club_entries(base), merge)
    by_clubs = defaultdict(int)
    for r in rows:
        by_clubs[len(r["clubs"])] += 1
    print(f"catalog: {len(rows)} breeds ({sum(r['kind'] == 'designer' for r in rows)} designer crosses) · "
          f"by number of clubs listing them: {dict(sorted(by_clubs.items()))}")
    if a.cmd == "stats":
        if a.unmatched:
            for r in rows:
                if len(r["clubs"]) == 1:
                    print(f"  {r['id']}: {r['name']} [{next(iter(r['clubs']))}]")
        return 0
    for p in problems:
        print("  PROBLEM:", p)
    if problems:
        return 1
    if a.cmd == "build":
        OUT.write_text(json.dumps(payload(rows), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {OUT.relative_to(REPO)} ({OUT.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
