# Breed care tips (D-025)

Source: the care paragraphs on AKC breed pages (nutrition, grooming, exercise, training), cached by
`python -m kyd_ml.breed_health fetch` (D-024). Output: `assets/data/breed_care.json`, read by `lib/care/`.
Never hand-edit the output.

```bash
cd ml
.venv/bin/python -m kyd_ml.breed_care check    # validate tips/*.json against the cached AKC paragraphs
.venv/bin/python -m kyd_ml.breed_care build    # write assets/data/breed_care.json (refuses on errors)
.venv/bin/python -m kyd_ml.breed_care stats
```

- **Breeds without an AKC page** (2026-12-29): `tips_other/*.json` = `{"breeds": {breed_id: {topic: [tip + "src": "rkc"|"ckc"]}}}`.
  Evidence is checked against that club's text cached in `ml/breed_facts/breeds/<id>.json` (`_extracted`: RKC fields
  such as `Exercise: More than 2 hours per day`, CKC grooming / activity / training paragraphs). 13 breeds so far.
- `tips/*.json` = `{"breeds": {slug: {"grooming": [tip], "exercise": [...], "training": [...], "nutrition": [...]}}}`,
  tip = `{"tip": "...", "evidence": ["quote"]}`.
- `evidence`: found word for word in the SAME topic's AKC paragraph. `tip`: our words, 30–200 chars, no 8-word run
  copied. Max 4 tips per topic (nutrition 2). Near-duplicates within a topic are errors.
- Training tips must be reward-based: the behavior guide's aversive-word rule (D-021) applies.
- AKC boilerplate repeated on most pages (fresh water, treats and obesity, "check with your vet", bonding) is left
  out; general care guides cover it once.
