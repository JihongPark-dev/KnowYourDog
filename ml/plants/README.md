# Plant safety for dogs (D-023)

Source: [ASPCA Animal Poison Control Center, Toxic and Non-Toxic Plant List — Dogs](https://www.aspca.org/pet-care/animal-poison-control/dogs-plant-list)
(~985 plants). Output: `assets/data/plants.json`, read by `lib/plants/`. Never hand-edit the output.

```bash
cd ml
.venv/bin/python -m kyd_ml.plants fetch     # list + every plant page → ml/data/plants/ (git-ignored), ~3 h
.venv/bin/python -m kyd_ml.plants check     # parse, cross-check, list medical terms missing from the glossary
.venv/bin/python -m kyd_ml.plants build     # write assets/data/plants.json (refuses on errors)
.venv/bin/python -m kyd_ml.plants stats
```

- **Fetching:** ASPCA's robots.txt asks for `Crawl-delay: 10`; the fetcher waits 10 s between requests and keeps
  the raw HTML, so it can be stopped and re-run (only missing pages are fetched). `--refresh-list` re-downloads the
  list page; delete `ml/data/plants/html/` to refresh every plant page.
- **No paraphrasing:** every field (names, scientific name, family, toxicity per species, toxic principles, clinical
  signs) is parsed from ASPCA's labeled fields and kept as written. These are short factual records, attributed
  per entry with a link to the plant page.
- **Checks:** a plant page must agree with the list page about dogs; a plant missing its page or its dog toxicity
  is an error, and `build` refuses to write.
- **`serious`:** true when ASPCA's own clinical signs include a serious effect (death, seizures, tremors, liver or
  kidney failure, heart effects, bleeding…; regex `SERIOUS` in `kyd_ml/plants.py`). It is a display hint, not a
  severity grade from ASPCA.
- **`glossary.json`:** plain words for medical terms in the clinical signs (e.g. "melena" → "black, tarry poop").
  Editorial; each toxic plant gets `terms` (the glossary terms found in its signs) next to ASPCA's unchanged
  `signs` text. `check` lists medical-looking words that still need an entry. The signs are not split into a list:
  ASPCA mixes lists and notes ("Death. 1-2 seeds can be fatal"), so the text is shown as written.
- **Cats:** the dogs list includes plants toxic only to cats (e.g. true lilies). They stay "non-toxic to dogs",
  with `also_toxic_to: ["cats"]` so the app can warn homes with cats.
