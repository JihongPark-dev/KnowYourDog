# What is my dog telling me? (PROGRESS 2d)

Dog behaviours → what they usually mean. 186 cards, one per behaviour, each from a trusted page.

```bash
cd ml
.venv/bin/python -m kyd_ml.dog_signals fetch   # pages.txt → ml/data/dog_signals/ (cached, git-ignored)
.venv/bin/python -m kyd_ml.dog_signals check
.venv/bin/python -m kyd_ml.dog_signals build   # → assets/data/dog_signals.json (verified only)
```

`items/*.json`: `{"items": [...]}`. Fields:
- `id`: snake_case, unique.
- `group`: tail, face_and_eyes, mouth_and_licking, body_and_posture, sounds, with_you, play, sleep_and_rest,
  sniffing_and_marking, habits, with_other_dogs.
- `moods`: 1-3, most likely first: happy, relaxed, curious, wants_something, instinct (natural dog habit), worried,
  warning (give space), see_vet.
- `behavior` (5-50 characters): what the owner sees, no "my dog" ("Leans against you").
- `meaning` (40-240): what it usually means. Never certain: "usually", "often", "can", "may".
- `look_for` (optional, 15-200): what else to check, above all when the same action can mean opposite things.
- `what_to_do` (15-200): a kind, simple answer. Reward-based only (D-021).
- `vet_note` (optional, 15-200; required with see_vet): when to call the vet.
- `source` {title, url}, `evidence` (1-4 quotes, 25-500 characters, word for word from the cached page), `status`.

Rules (enforced by `check`): trusted domain, evidence found on the page, no 8-word run copied from the page, no
near-duplicates, hedged meaning, no aversive methods. By hand: every claim in every field is backed by the page; plain,
warm, short sentences (D-039), and the dog is "your dog" or "they".

Cut in review (don't add again): `asks_for_a_belly_rub` (= `rolls_belly_up`), `whines_before_you_leave` (=
`anxious_before_you_leave`), `steals_your_laundry` (= `chews_socks`), `fascinated_by_squirrels` (= `chases_moving_things`),
`brings_you_a_shoe` (source only guesses). Safety wording for stares and bared teeth: stop, stand still, then move away
slowly (RSPCA + AKC).
