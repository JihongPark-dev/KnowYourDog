# Daily dog facts (D-020)

One general dog fact per day in the app ("Did you know?"), each grounded in a trusted page.

```
ml/dog_facts/
  pages.txt        reading list: trusted URLs, one per line (# comments allowed)
  facts/*.json     {"facts": [ ... ]}; any file name (one file per writing batch)
ml/data/dog_facts/ cached extracted page text (git-ignored; recreate with `fetch`)
```

```bash
cd ml
.venv/bin/python -m kyd_ml.dog_facts fetch   # download + extract new pages in pages.txt (2 s apart)
.venv/bin/python -m kyd_ml.dog_facts check   # validate all facts
.venv/bin/python -m kyd_ml.dog_facts build   # check + write assets/data/dog_facts.json (verified only)
.venv/bin/python -m kyd_ml.dog_facts stats
```

## A fact
```json
{
  "id": "dogs_sweat_through_paw_pads",
  "topic": "body",
  "text": "Dogs sweat a little, mostly through glands in their paw pads; panting does most of the cooling.",
  "source": {"title": "Do Dogs Sweat?", "url": "https://www.akc.org/expert-advice/health/do-dogs-sweat/"},
  "evidence": "<passage copied word for word from the page>",
  "status": "verified"
}
```

Rules (enforced by `check`):
- `topic`: senses, body, behavior, communication, mind, puppies, history, health, care.
- `text`: 40–220 chars, ends with . ! or ?, own words: **no 8-word run shared with the page**.
- `source.url` on a trusted domain (`ml/breed_facts/trusted_sources.json` ∪ `lib/data/foodSources.ts`).
- `evidence`: 25–500 chars, **found word for word in the cached page text** (quotes/whitespace normalized).
  This is the verification step; a fact whose page isn't cached stays a draft.
- Unique ids; no near-duplicates (≥ 45% word overlap, stop words removed) across all files.

Writing guidance: a fact, not advice; keep the page's hedges ("one study found…"); health facts state only what
the page states; skip page boilerplate and news about specific people/events/products; breed trivia only when it
illustrates a general point (breed fun facts live in `ml/breed_facts/`).

The build interleaves topics so consecutive days differ; the app picks with `factForDay()` in
`lib/facts/dailyFacts.ts`.
