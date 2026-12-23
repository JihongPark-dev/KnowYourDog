# Seasonal safety (D-026)

Heat, cold, water, pests, garden, storms and disasters, fireworks and holiday hazards, from AKC, ASPCA, RSPCA and
Humane World pages (`pages.txt`). Output: `assets/data/seasonal.json`, read by `lib/seasonal/`. Never hand-edit it.

```bash
cd ml
.venv/bin/python -m kyd_ml.seasonal fetch    # pages.txt → ml/data/seasonal/ (git-ignored; ASPCA Crawl-delay 10 s)
.venv/bin/python -m kyd_ml.seasonal check    # validate items/*.json
.venv/bin/python -m kyd_ml.seasonal build    # write assets/data/seasonal.json (verified items only)
.venv/bin/python -m kyd_ml.seasonal stats
```

- Item: `id`, `kind` (do / dont / sign), `category`, `occasion` (holidays), `months` (Northern Hemisphere),
  optional `urgent` (signs that need a vet now), `title`, `why`, `source`, `evidence`, `status`.
- Same grounding as D-020/D-021: evidence quotes word for word from the cited page; title/why in our words (no
  8-word run copied); no duplicates across files (≥ 50% word overlap); "do" items humane (no punishment for fear).
- App: `itemsForDate(items, date, {hemisphere})` shows weather items by month (shifted by 6 in the Southern
  Hemisphere) and holiday items in the 14 days before the holiday (Easter and US Thanksgiving computed per year).
