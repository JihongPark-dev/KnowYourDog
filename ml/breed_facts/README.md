# Breed facts (D-011)

One file per breed in `breeds/<id>.json`. Only files with `"status": "verified"` ship in the app
(`assets/data/breed_facts.json`). Trusted sites: [`trusted_sources.json`](trusted_sources.json).

```bash
cd ml
.venv/bin/python -m kyd_ml.fact_sources autofill --priority # fetch FCI + Royal Kennel Club (cached) → fill drafts
.venv/bin/python -m kyd_ml.breed_facts prefill --priority   # optional: Wikidata hints (untrusted, must be replaced)
.venv/bin/python -m kyd_ml.breed_facts check                # validate
.venv/bin/python -m kyd_ml.breed_facts build                # validate + write the app JSON + coverage
```

## Format

```json
{
  "id": "maltese",
  "status": "verified",
  "reviewed_by": "Your Name",
  "reviewed_on": "2026-12-20",
  "sources": {
    "fci": { "title": "FCI breed standard No. 65: Maltese", "url": "https://www.fci.be/..." },
    "akc": { "title": "AKC: Maltese breed standard", "url": "https://www.akc.org/..." }
  },
  "facts": {
    "origin":         { "value": "Central Mediterranean", "src": ["fci"] },
    "bred_for":       { "value": "Companion dog", "src": ["fci", "akc"] },
    "weight_kg":      { "value": [3, 4], "src": ["fci"] },
    "height_cm":      { "value": [20, 25], "src": ["fci"] },
    "lifespan_years": { "value": [12, 15], "src": ["..."] },
    "coat":           { "value": "Long, silky, single white coat; no undercoat", "src": ["fci"] },
    "temperament":    { "value": "Lively, affectionate, gentle", "src": ["fci"] },
    "energy":         { "value": "moderate", "src": ["akc"] },
    "shedding":       { "value": "low", "src": ["akc"] },
    "grooming":       { "value": "high", "src": ["akc"] },
    "trainability":   { "value": "moderate", "src": ["akc"] },
    "barking":        { "value": "moderate", "src": ["akc"] }
  },
  "health": [
    { "condition": "Patellar luxation", "note": "Kneecap slipping; commonly reported in small breeds.", "src": ["..."] }
  ],
  "fun_facts": [
    { "text": "...", "src": ["..."] }
  ]
}
```

- Every fact is optional; leave out what no trusted source states. Levels are `low` / `moderate` / `high`.
- Ranges are `[min, max]` over both sexes, in kg / cm / years.
- **Own words only.** Copy facts, not sentences or third-party trait scores (copyright).
- **Health:** "commonly reported" wording, never diagnostic; the app adds "ask your vet". Prefer vet sources
  (VetCompass, OFA, peer-reviewed) over kennel-club pages.
- **Designer mixes** (Maltipoo, doodles): no official standard. Leave them without a file; the app describes
  them from their parent breeds and says so.

## Review workflow

`"auto": true` marks a value filled by `fact_sources` from the cited page. Re-running autofill may correct it;
a value without `auto` (human-written) is never overwritten. `_extracted` holds FCI/RKC excerpts (history,
temperament, coat, raw RKC fields) for writing our own text and fun facts; it is never shipped.

1. `prefill` creates a draft. Values pre-filled from Wikidata cite `"wikidata"`, which is **not trusted**.
   `_review_links` lists the Wikipedia page as a starting point only.
2. Check each value against a trusted source. Replace the `wikidata` citation with that source (fix the value
   if it differs) and delete the `wikidata` entry from `sources`.
3. Add the remaining facts, health notes and fun facts, each with a trusted source.
4. Set `status: "verified"`, `reviewed_by`, `reviewed_on`, run `build`, and commit the breed file together with
   `assets/data/breed_facts.json`.

**Provisional files (D-012):** batch 1 shipped as `verified` with `"_provisional": true` (owner sign-off without a
line-by-line check). Find them with `grep -l '"_provisional": true' ml/breed_facts/breeds/*.json`; after a real
review, delete `_provisional` and set your own `reviewed_by` / `reviewed_on`.
