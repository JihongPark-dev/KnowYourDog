"""
Recipe dataset (D-010, D-014, D-015, D-016): validate drafts and build the app JSON.

    python -m kyd_ml.recipes check    # validate every file in ml/recipes/recipes/
    python -m kyd_ml.recipes build    # validate + write assets/data/recipes.json (verified recipes only)
    python -m kyd_ml.recipes stats    # counts per kind / tag / life stage (variety planning)
    python -m kyd_ml.recipes fdc      # fill ingredient calories from USDA FoodData Central (FDC_API_KEY)
    python -m kyd_ml.recipes prompts --pilot --style A   # full illustration prompts (D-031, image_style.json)

Rules come from the decisions: treats/toppers/occasional meals only, 1–5 ingredients (water not counted),
≤ 20 minutes of active prep, every ingredient maps to a *safe* item in lib/data/foods.ts, calories come from
ingredient data with a USDA FoodData Central source (never typed per recipe), every source is on the trusted
food list (lib/data/foodSources.ts), and a verified recipe has an image with author + license.
Drafts may be incomplete; `check` lists what blocks verification.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from .taxonomy import REPO

RECIPES_ROOT = REPO / "ml" / "recipes"
RECIPES_DIR = RECIPES_ROOT / "recipes"
IMAGE_STYLE = RECIPES_ROOT / "image_style.json"
INGREDIENTS = RECIPES_ROOT / "ingredients.json"
FOODS_TS = REPO / "lib" / "data" / "foods.ts"
FOOD_SOURCES_TS = REPO / "lib" / "data" / "foodSources.ts"
OUT = REPO / "assets" / "data" / "recipes.json"

KINDS = ("treat", "topper", "special_meal")
LIFE_STAGES = ("puppy", "adult", "senior")
TAGS = ("frozen", "baked", "no_cook", "stovetop", "low_calorie", "sensitive_stomach", "high_protein",
        "crunchy", "soft", "chewy", "birthday", "summer", "winter", "training_treat", "make_ahead")
UNITS = ("bite", "piece", "cookie", "chew", "cube", "tablespoon", "portion")
LICENSES = {
    # license id: needs a license URL / a source URL / an author
    "own": (False, False, True),
    "ai_illustration": (False, False, False),
    "CC0-1.0": (True, True, False),
    "CC-BY-4.0": (True, True, True),
    "CC-BY-SA-4.0": (True, True, True),
    "Unsplash": (True, True, True),
    "Pexels": (True, True, True),
}
MAX_ACTIVE_MIN = 20
MIN_INGREDIENTS, MAX_INGREDIENTS = 1, 5  # D-010 "3–5" relaxed: its own example (sweet potato chews) has 1
FDC_URL = "https://fdc.nal.usda.gov/food-details/{}/nutrients"


# ------------------------------------------------------------------------------------------------ shared data
def load_foods(path: Path = FOODS_TS) -> dict[str, str]:
    """{food name: status} from the app's food-safety list (the single source of truth)."""
    text = path.read_text(encoding="utf-8")
    pairs = re.findall(r"\{\s*name:\s*'((?:[^'\\]|\\.)*)',\s*status:\s*'(safe|caution|toxic)'", text)
    return {name.replace("\\'", "'"): status for name, status in pairs}


def load_trusted(path: Path = FOOD_SOURCES_TS) -> list[str]:
    block = re.search(r"TRUSTED_FOOD_DOMAINS[^{]*\{(.*?)\};", path.read_text(encoding="utf-8"), re.S)
    return re.findall(r"'([a-z0-9.-]+)'\s*:", block.group(1)) if block else []


def is_trusted(url: str, domains: list[str]) -> bool:
    m = re.match(r"https://([^/?#]+)", url or "", re.I)
    host = m.group(1).lower() if m else ""
    return bool(host) and any(host == d or host.endswith("." + d) for d in domains)


def load_ingredients(path: Path = INGREDIENTS) -> dict[str, dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def load_all(directory: Path = RECIPES_DIR) -> list[tuple[Path, dict]]:
    return [(p, json.loads(p.read_text(encoding="utf-8"))) for p in sorted(directory.glob("*.json"))]


def dump(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"


# ------------------------------------------------------------------------------------------------ validation
def ingredient_errors(ingredients: dict[str, dict], foods: dict[str, str]) -> list[str]:
    errs = []
    for iid, ing in ingredients.items():
        if ing.get("free"):  # water: no calories, no safety lookup
            if ing.get("kcal_per_100g") not in (0, None):
                errs.append(f"ingredient {iid}: 'free' ingredients must have 0 kcal")
            continue
        food = ing.get("food")
        if food not in foods:
            errs.append(f"ingredient {iid}: food {food!r} is not in lib/data/foods.ts (add it there with a source first)")
        elif foods[food] != "safe":
            errs.append(f"ingredient {iid}: food {food!r} is '{foods[food]}' in lib/data/foods.ts; recipes use safe foods only")
        kcal, fdc = ing.get("kcal_per_100g"), ing.get("fdc_id")
        if kcal is not None and not (isinstance(kcal, (int, float)) and 0 <= kcal <= 900):
            errs.append(f"ingredient {iid}: kcal_per_100g must be 0–900")
        if (kcal is None) != (fdc is None):
            errs.append(f"ingredient {iid}: kcal_per_100g and fdc_id go together (USDA FoodData Central source)")
    return errs


def kcal_total(doc: dict, ingredients: dict[str, dict]) -> float | None:
    total = 0.0
    for item in doc.get("ingredients", []):
        ing = ingredients.get(item.get("ingredient"), {})
        if ing.get("free"):
            continue
        if ing.get("kcal_per_100g") is None:
            return None
        total += ing["kcal_per_100g"] * item.get("grams", 0) / 100
    return round(total, 1)


def validate(doc: dict, ingredients: dict[str, dict], foods: dict[str, str], trusted: list[str],
             file_id: str | None = None) -> tuple[list[str], list[str]]:
    """(errors, blockers). Errors fail `check` for any file; blockers only matter for verified files."""
    errs: list[str] = []
    block: list[str] = []
    rid = doc.get("id", "")
    if not re.fullmatch(r"[a-z0-9]+(?:_[a-z0-9]+)*", rid or ""):
        errs.append("id: snake_case required")
    if file_id is not None and rid != file_id:
        errs.append(f"id {rid!r} must match the file name {file_id!r}")
    status = doc.get("status")
    if status not in ("draft", "verified"):
        errs.append("status: 'draft' or 'verified'")
    for key, limit in (("title", 60), ("summary", 200)):
        v = doc.get(key)
        if not isinstance(v, str) or not v.strip():
            block.append(f"{key}: missing")
        elif len(v) > limit:
            errs.append(f"{key}: over {limit} characters")
    if doc.get("kind") not in KINDS:
        errs.append(f"kind: one of {KINDS}")

    sources = doc.get("sources", {})
    for key, s in sources.items():
        if not is_trusted(s.get("url", ""), trusted):
            errs.append(f"sources.{key}: {s.get('url')!r} is not on the trusted food list (lib/data/foodSources.ts)")
        if not s.get("title"):
            errs.append(f"sources.{key}: title missing")

    def check_src(where: str, src) -> None:
        if not src:
            errs.append(f"{where}: src missing")
        for k in src or []:
            if k not in sources:
                errs.append(f"{where}: src {k!r} is not in sources")

    items = doc.get("ingredients", [])
    counted = [i for i in items if not ingredients.get(i.get("ingredient"), {}).get("free")]
    if not MIN_INGREDIENTS <= len(counted) <= MAX_INGREDIENTS:
        errs.append(f"ingredients: {MIN_INGREDIENTS}–{MAX_INGREDIENTS} required (water not counted), got {len(counted)}")
    seen = set()
    for n, item in enumerate(items):
        iid = item.get("ingredient")
        if iid not in ingredients:
            errs.append(f"ingredients[{n}]: unknown ingredient {iid!r} (add it to ml/recipes/ingredients.json)")
            continue
        if iid in seen:
            errs.append(f"ingredients[{n}]: {iid} listed twice")
        seen.add(iid)
        if not (isinstance(item.get("grams"), (int, float)) and item["grams"] > 0):
            errs.append(f"ingredients[{n}] {iid}: grams > 0 required")
        ing = ingredients[iid]
        if not ing.get("free"):
            food = ing.get("food")
            if foods.get(food) != "safe":
                errs.append(f"ingredients[{n}] {iid}: maps to {food!r} which is not 'safe' in lib/data/foods.ts")
            if ing.get("kcal_per_100g") is None:
                block.append(f"ingredient {iid}: no calories yet (needs a USDA FoodData Central entry)")

    steps = doc.get("steps", [])
    if not 1 <= len(steps) <= 8:
        (block if not steps else errs).append("steps: 1–8 required")
    for n, s in enumerate(steps):
        if not isinstance(s, str) or not s.strip() or len(s) > 220:
            errs.append(f"steps[{n}]: non-empty, ≤ 220 characters")

    active = doc.get("active_minutes")
    if not isinstance(active, int) or active <= 0:
        errs.append("active_minutes: positive integer required")
    elif active > MAX_ACTIVE_MIN:
        errs.append(f"active_minutes: ≤ {MAX_ACTIVE_MIN} (D-010: easy recipes)")
    passive = doc.get("passive_minutes", 0)
    if not isinstance(passive, int) or passive < 0:
        errs.append("passive_minutes: integer ≥ 0 (baking, freezing, cooling)")

    y = doc.get("yield", {})
    if not (isinstance(y.get("count"), int) and y["count"] > 0) or y.get("unit") not in UNITS:
        errs.append(f"yield: {{count > 0, unit in {UNITS}}}")

    stages = doc.get("life_stages", [])
    if not stages or any(s not in LIFE_STAGES for s in stages):
        errs.append(f"life_stages: non-empty subset of {LIFE_STAGES}")
    bad_tags = [t for t in doc.get("tags", []) if t not in TAGS]
    if bad_tags:
        errs.append(f"tags: unknown {bad_tags} (allowed: {TAGS})")
    if not isinstance(doc.get("storage"), str) or not doc.get("storage", "").strip():
        block.append("storage: missing")

    for n, note in enumerate(doc.get("safety_notes", [])):
        if not note.get("text"):
            errs.append(f"safety_notes[{n}]: text missing")
        check_src(f"safety_notes[{n}]", note.get("src"))
    if doc.get("adapted_from"):
        check_src("adapted_from", [doc["adapted_from"]])

    prompt = doc.get("image_prompt")
    if prompt is not None and (not isinstance(prompt, str) or not 20 <= len(prompt) <= 400):
        errs.append("image_prompt: 20–400 characters (description for a future AI illustration)")
    img = doc.get("image")
    if not img:
        block.append("image: missing (D-016: every recipe needs an image with author + license)")
    else:
        lic = img.get("license")
        if lic not in LICENSES:
            errs.append(f"image.license: one of {tuple(LICENSES)}")
        else:
            need_lic_url, need_src, need_author = LICENSES[lic]
            if need_lic_url and not str(img.get("license_url", "")).startswith("https://"):
                errs.append("image.license_url: https URL required for this license")
            if need_src and not str(img.get("source_url", "")).startswith("https://"):
                errs.append("image.source_url: https URL of the original required")
            if need_author and not img.get("author"):
                errs.append("image.author: required for this license")
            if lic == "ai_illustration":  # D-031: record where it came from and under which terms
                if not img.get("generator"):
                    errs.append("image.generator: required for ai_illustration (e.g. 'Google Flow')")
                if not str(img.get("terms_url", "")).startswith("https://"):
                    errs.append("image.terms_url: https URL of the generator's terms that allow commercial use")
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(img.get("generated_on", ""))):
                    errs.append("image.generated_on: YYYY-MM-DD")
        if not (img.get("file") or img.get("url")):
            errs.append("image: 'file' (bundled) or 'url' (CDN) required")

    if status == "verified":
        if not doc.get("reviewed_by") or not doc.get("reviewed_on"):
            errs.append("verified: reviewed_by + reviewed_on required")
        errs.extend(f"verified but {b}" for b in block)
    return errs, block


# ------------------------------------------------------------------------------------------------ build
def app_entry(doc: dict, ingredients: dict[str, dict]) -> dict:
    total = kcal_total(doc, ingredients)
    count = doc["yield"]["count"]
    kcal_src = sorted({ingredients[i["ingredient"]]["fdc_id"] for i in doc["ingredients"]
                       if not ingredients[i["ingredient"]].get("free")})
    return {
        "id": doc["id"], "title": doc["title"], "summary": doc["summary"], "kind": doc["kind"],
        "ingredients": [{"name": ingredients[i["ingredient"]]["name"], "grams": i["grams"],
                         **({"food": ingredients[i["ingredient"]]["food"]} if ingredients[i["ingredient"]].get("food") else {}),
                         **({"note": i["note"]} if i.get("note") else {})} for i in doc["ingredients"]],
        "steps": doc["steps"], "active_minutes": doc["active_minutes"],
        "passive_minutes": doc.get("passive_minutes", 0), "yield": doc["yield"],
        "kcal_total": total, "kcal_per_unit": round(total / count, 1),
        "life_stages": doc["life_stages"], "tags": doc.get("tags", []), "storage": doc["storage"],
        "safety_notes": [n["text"] for n in doc.get("safety_notes", [])],
        "sources": [{"title": s["title"], "url": s["url"]} for s in doc.get("sources", {}).values()]
        + [{"title": "USDA FoodData Central (ingredient calories)", "url": FDC_URL.format(f)} for f in kcal_src],
        "image": doc["image"], "reviewed_on": doc["reviewed_on"],
    }


def run_check(write: bool) -> int:
    foods, trusted, ingredients = load_foods(), load_trusted(), load_ingredients()
    problems = [f"ingredients.json: {e}" for e in ingredient_errors(ingredients, foods)]
    verified, drafts, blocked = [], 0, {}
    for path, doc in load_all():
        errs, block = validate(doc, ingredients, foods, trusted, path.stem)
        problems += [f"{path.name}: {e}" for e in errs]
        if doc.get("status") == "verified" and not errs:
            verified.append(doc)
        elif doc.get("status") == "draft":
            drafts += 1
            if block:
                blocked[path.stem] = block
    for p in problems:
        print("✖", p)
    print(f"recipes: verified {len(verified)} · drafts {drafts} · ingredients {len(ingredients)}")
    for rid, b in blocked.items():
        print(f"  draft {rid}: {'; '.join(b)}")
    if problems:
        print(f"{len(problems)} problem(s); nothing written")
        return 1
    if write:
        out = {"version": 1, "recipes": [app_entry(d, ingredients) for d in verified]}
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"wrote {OUT.relative_to(REPO)} ({len(verified)} recipes, {OUT.stat().st_size // 1024} KB)")
    return 0


def run_stats() -> int:
    docs = [d for _, d in load_all()]
    def count(key, values):
        return {v: sum(1 for d in docs if v in (d.get(key) if isinstance(d.get(key), list) else [d.get(key)]))
                for v in values}
    print(f"{len(docs)} recipes ({sum(d.get('status') == 'verified' for d in docs)} verified)")
    print("kind:", count("kind", KINDS))
    print("life stage:", count("life_stages", LIFE_STAGES))
    print("tags:", {k: v for k, v in count("tags", TAGS).items() if v})
    return 0


def _env_local(name: str) -> str | None:
    """Value of `name` from the repo's git-ignored .env.local (KEY=value lines), if set there."""
    path = REPO / ".env.local"
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        k, sep, v = line.strip().partition("=")
        if sep and k.strip() == name and v.strip():
            return v.strip().strip("'\"")
    return None


def run_fdc() -> int:
    """Fill kcal_per_100g + fdc_id for ingredients that have an `fdc_query` and no calories yet.

    Searches USDA FoodData Central (SR Legacy) and accepts only an exact description match; otherwise prints the
    candidates so a person can pick the right entry. Key: env FDC_API_KEY (free at api.data.gov), else DEMO_KEY
    (shared, ~30 requests/hour).
    """
    import os
    import time
    import urllib.error
    import urllib.parse
    import urllib.request

    key = os.environ.get("FDC_API_KEY") or _env_local("FDC_API_KEY") or "DEMO_KEY"
    data = json.loads(INGREDIENTS.read_text(encoding="utf-8"))
    changed = 0
    for iid, ing in data.items():
        if iid.startswith("_") or ing.get("free") or ing.get("kcal_per_100g") is not None or not ing.get("fdc_query"):
            continue
        q = ing["fdc_query"]
        # The search API rejects some characters (e.g. "95% lean / 5% fat", parentheses); search without them, match on the full text.
        search = re.sub(r"[%/()]", " ", q)
        url = "https://api.nal.usda.gov/fdc/v1/foods/search?" + urllib.parse.urlencode(
            {"query": search, "dataType": "SR Legacy", "pageSize": 5, "api_key": key})
        try:
            foods = json.load(urllib.request.urlopen(url, timeout=30)).get("foods", [])
        except urllib.error.HTTPError as e:
            if e.code == 429:  # rate limit: stop, keep what we have
                print(f"  {iid}: FDC rate limit (HTTP 429); stopping")
                break
            print(f"  {iid}: FDC request failed ({e}); skipped")
            continue
        except Exception as e:  # network: stop, keep what we have
            print(f"  {iid}: FDC request failed ({e}); stopping")
            break
        def kcal(f):
            return next((n["value"] for n in f.get("foodNutrients", [])
                         if n.get("nutrientName") == "Energy" and n.get("unitName") == "KCAL"), None)
        exact = [f for f in foods if f["description"].lower() == q.lower() and kcal(f) is not None]
        if exact:
            f = exact[0]
            ing.update(kcal_per_100g=kcal(f), fdc_id=f["fdcId"], fdc_description=f"{f['description']} (SR Legacy)")
            changed += 1
            print(f"  {iid}: {f['description']} → {kcal(f)} kcal/100 g (fdc {f['fdcId']})")
        else:
            print(f"  {iid}: no exact match for {q!r}; candidates: "
                  + "; ".join(f"{f['fdcId']} {f['description']} ({kcal(f)} kcal)" for f in foods[:5]))
        time.sleep(1)
    if changed:
        INGREDIENTS.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"filled {changed} ingredient(s)")
    return 0


def build_prompt(doc: dict, style: dict, key: str) -> str:
    """One full illustration prompt: style text + the recipe's own description + the shared rules."""
    return f"{style['styles'][key]['text']} {doc['image_prompt'].strip()} {style['rules']} Aspect ratio {style['aspect']}."


def run_prompts(ids: list[str], pilot: bool, missing: bool, style_key: str) -> int:
    style = json.loads(IMAGE_STYLE.read_text(encoding="utf-8"))
    style_key = style_key or style["chosen"]
    if style_key not in style["styles"]:
        print(f"unknown style {style_key!r}; one of {sorted(style['styles'])}")
        return 1
    docs = {d["id"]: d for _, d in load_all()}
    want = list(ids) or (style["pilot"] if pilot else [i for i, d in docs.items() if not (missing and d.get("image"))])
    for rid in want:
        d = docs.get(rid)
        if d is None or not d.get("image_prompt"):
            print(f"# {rid}: no recipe or no image_prompt\n")
            continue
        print(f"# {rid}: {d['title']}  (style {style_key}: {style['styles'][style_key]['name']})")
        print(build_prompt(d, style, style_key) + "\n")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check", "build", "stats", "fdc", "prompts"])
    ap.add_argument("ids", nargs="*", help="prompts: recipe ids (default: all, or --pilot)")
    ap.add_argument("--style", default=None, help="prompts: style key from image_style.json (default: the chosen one)")
    ap.add_argument("--pilot", action="store_true", help="prompts: the pilot recipes in image_style.json")
    ap.add_argument("--missing", action="store_true", help="prompts: only recipes without an image yet")
    a = ap.parse_args(argv)
    if a.cmd == "prompts":
        return run_prompts(a.ids, a.pilot, a.missing, a.style)
    if a.cmd == "stats":
        return run_stats()
    if a.cmd == "fdc":
        return run_fdc()
    return run_check(write=a.cmd == "build")


if __name__ == "__main__":
    sys.exit(main())
