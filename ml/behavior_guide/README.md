# Behavior guide (D-021)

Two datasets, data first (UI TBD):
- **Do & don't**: how to treat a dog: what dogs like and dislike, and how owner behavior (touch, voice, body
  language, punishment, routine, kids, greetings…) affects them, good and bad.
- **Training tips**: humane, reward-based basics and common problems, in short steps.

```
ml/behavior_guide/
  pages.txt              reading list (trusted URLs; "do & don't" and "training" sections)
  trusted_sources.json   extra trusted sites for this guide (AVSAB, ACVB, RSPCA, HSUS, ASPCA) on top of the
                         breed-facts + food lists
  dos/*.json             {"items": [...]}  one file per writing batch
  training/*.json        {"tips": [...]}
ml/data/behavior_guide/  cached extracted page text (git-ignored; recreate with `fetch`)
```

```bash
cd ml
.venv/bin/python -m kyd_ml.behavior_guide fetch   # download + extract new pages (2 s apart)
.venv/bin/python -m kyd_ml.behavior_guide check
.venv/bin/python -m kyd_ml.behavior_guide build   # → assets/data/behavior_guide.json (verified only)
.venv/bin/python -m kyd_ml.behavior_guide stats
```

## Items
Do & don't: `id`, `kind` (do / dont), `topic` (handling, voice_and_words, body_language, punishment,
play_and_enrichment, routine_and_home, stress_and_fear, kids_and_dogs, greetings, socialization,
training_approach, gear, vet_and_care), `title` (10–80, imperative), `why` (40–260: the effect on the dog),
`source`, `evidence` (1–4 quotes), `status`.

Training tip: `id`, `goal` (see `GOALS` in `ml/kyd_ml/behavior_guide.py`), `title` (10–70), `life_stages`,
`summary` (40–220), `steps` (2–8), `mistakes` (0–4), `source`, `evidence` (1–4 quotes), `status`.

## Rules (enforced by `check`)
- Sources on a trusted domain; every `evidence` quote found word for word on the cached page (verification step,
  as for daily dog facts, D-020); own words everywhere (no 8-word run shared with the page).
- **Reward-based only (D-021):** punishment, intimidation, alpha rolls, scruffing, yelling, hitting and aversive
  tools (shock/e-collar, prong, choke, spray bottle, leash corrections) may appear only in a "dont" item or
  negated ("never…", "avoid…", "instead of…"); never in a "do" item or a training tip.
- Unique ids; no near-duplicates (≥ 50% word overlap) within each dataset.
- Guidance, not diagnosis: keep the page's pointer to a vet / certified behaviorist for aggression, severe anxiety
  or sudden behavior changes.
