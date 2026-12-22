# Recipes (D-010, D-014, D-015, D-016, D-019)

Treats, food toppers and occasional special meals, **never a complete diet**. One file per recipe in
`recipes/<id>.json`; ingredients in [`ingredients.json`](ingredients.json). Only `"status": "verified"` recipes
ship (`assets/data/recipes.json`).

```bash
cd ml
.venv/bin/python -m kyd_ml.recipes check   # validate; lists what blocks each draft
.venv/bin/python -m kyd_ml.recipes build   # validate + write the app JSON (verified only)
.venv/bin/python -m kyd_ml.recipes stats   # counts per kind / life stage / tag (plan variety)
FDC_API_KEY=… .venv/bin/python -m kyd_ml.recipes fdc   # fill calories for ingredients with an `fdc_query`
```

## Recipe format

```json
{
  "id": "frozen_pumpkin_banana_bites",
  "status": "draft",
  "reviewed_by": "…", "reviewed_on": "2026-12-21",
  "title": "Frozen pumpkin & banana bites",
  "summary": "One sentence, our own words.",
  "kind": "treat",
  "ingredients": [
    { "ingredient": "pumpkin_puree", "grams": 200, "note": "plain, not pie filling" },
    { "ingredient": "banana", "grams": 100 }
  ],
  "steps": ["Mash the banana…", "…"],
  "active_minutes": 10,
  "passive_minutes": 180,
  "yield": { "count": 20, "unit": "bite" },
  "life_stages": ["adult", "senior"],
  "tags": ["frozen", "no_cook", "summer"],
  "storage": "Keep frozen in a sealed container; use within a month.",
  "sources": { "akc_pumpkin": { "title": "AKC: …", "url": "https://www.akc.org/…" } },
  "adapted_from": "akc_pumpkin",
  "safety_notes": [{ "text": "Use plain pumpkin only, never pie filling.", "src": ["akc_pumpkin"] }],
  "image": { "file": "frozen_pumpkin_banana_bites.jpg", "license": "Unsplash", "author": "…",
             "source_url": "https://unsplash.com/photos/…", "license_url": "https://unsplash.com/license" }
}
```

Rules (enforced by `check`; the app test `tests/recipes.test.ts` re-checks the built JSON):

- **Safe ingredients only.** Every ingredient maps (`ingredients.json` → `food`) to an item that is `safe` in
  `lib/data/foods.ts`. Caution/toxic items fail. A new ingredient needs a sourced `foods.ts` entry first.
- **Easy:** 1–5 ingredients (water not counted), `active_minutes` ≤ 20; baking/freezing time goes in
  `passive_minutes`.
- **Calories are computed, never typed:** `kcal_per_100g` + `fdc_id` per ingredient from USDA FoodData Central
  (the app cites `https://fdc.nal.usda.gov/food-details/<fdc_id>/nutrients`). The app turns kcal per unit into a
  daily portion within the 10% treat budget (`lib/recipes/recipes.ts`, `treatPortion`).
  To add an ingredient: put the exact SR Legacy description in `fdc_query` and run `fdc` (exact matches only;
  otherwise it prints candidates). `fdc_description` records the entry used. Free key: https://api.data.gov/signup/
- **Trusted sources only** (list in `lib/data/foodSources.ts`): safety notes cite them; `adapted_from` names the
  source when a recipe follows a published one. Own words always (ingredient lists are facts; wording is not).
  Safety notes should restate what the cited page says (the `foods.ts` notes were checked against those pages).
- **Image (D-016)** is required to verify: `license` one of `own`, `ai_illustration` (shown labelled),
  `CC0-1.0`, `CC-BY-4.0`, `CC-BY-SA-4.0`, `Unsplash`, `Pexels`; CC/Unsplash/Pexels need `author`,
  `source_url` and `license_url`. Never images copied from recipe sites or social media.
- **`image_prompt`** (optional, 20–400 chars): what the dish looks like, for generating a labelled AI
  illustration later (owner's leaning, D-016 addendum). Describe the food only: no brands, no real people,
  no text in the image. Not shipped in the app JSON.
- Enums: `kind` treat / topper / special_meal; `life_stages` puppy / adult / senior; `yield.unit` bite / piece /
  cookie / chew / cube / tablespoon / portion; `tags` see `TAGS` in `ml/kyd_ml/recipes.py`.
- **Vet review before launch (D-010):** `verified` = checked by a reviewer; until then recipes stay drafts.
