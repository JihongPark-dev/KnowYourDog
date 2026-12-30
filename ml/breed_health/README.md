# Breed health watchlist (D-024)

Source: AKC breed pages (`https://www.akc.org/dog-breeds/<slug>/`, allowed by robots.txt). Each page embeds a health
record: AKC's health paragraph, the national breed club's health paragraph, the club's recommended health tests, and
a link to the club's health statement. Output: `assets/data/breed_health.json`, read by `lib/health/`. Never hand-edit.

```bash
cd ml
.venv/bin/python -m kyd_ml.breed_health fetch    # 297 AKC breeds → ml/data/breed_health/<slug>.json (~15 min, 3 s apart)
.venv/bin/python -m kyd_ml.breed_health check    # validate conditions/*.json against the cached AKC text
.venv/bin/python -m kyd_ml.breed_health build    # write assets/data/breed_health.json (refuses on errors)
.venv/bin/python -m kyd_ml.breed_health stats    # areas, most common conditions, keys used once, tests
```

- **Cache:** only the health and care fields are kept (not the 650 KB pages). AKC sometimes serves a breed page
  with empty breed data; the fetcher treats that as a failure and a re-run fetches only what is missing.
  The care paragraphs (nutrition, grooming, exercise, training) are cached too, for future care guides.
- **Recommended tests** (mechanical): exactly as AKC lists them. `tests_glossary.json` explains each one (exact
  names, then regex patterns for the many "… - DNA Test" names; `drop` removes "No recommended health tests").
  Editorial, shown next to the name.
- **Watchlist** (written): `conditions/*.json` = `{"breeds": {slug: [{key, condition, area, note, evidence}]}}`.
  - `evidence`: 1–3 quotes found word for word in that breed's AKC or club health paragraph.
  - `note`: our words (30–220 chars), no 8-word run copied from the page; no drug names or doses.
  - `key`: same snake_case key for the same condition across breeds (mix watchlist merges on it).
  - `area`: one of `AREAS` in `kyd_ml/breed_health.py`.
  - `[]` = the text names no specific condition ("generally healthy").
- **Mapping:** AKC slugs map to our taxonomy ids (`breed_id`) via `fact_sources.AKC_ALIASES` + the taxonomy resolver.
- **Breeds without an AKC page** (2026-12-29): `conditions_other/*.json` = `{"breeds": {breed_id: {"src": "rkc"|"ckc",
  "conditions": [...]}}}`; evidence is checked against that club's health text cached in `ml/breed_facts/breeds/<id>.json`.
  So far only Smooth Collie (CKC); the other club pages checked name no breed conditions.
- AKC text is written with the breed clubs; it is not prevalence research. Vet sources (OFA, RVC VetCompass, Merck)
  can be added later to confirm and add how common each condition is.
