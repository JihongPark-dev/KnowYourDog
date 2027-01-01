# Session Log

Newest entries at the bottom. Each entry: date, what was done, verification, follow-ups.

---

## 2026-12-17: Planning + v1 scaffold
**Discussion summary (owner ↔ Claude):**
- App idea: care checklist (meal/walk/play), nutrition info, food safety, and a photo-based breed scan with a donut chart.
- Chose RN/Expo for iOS + Android (D-001); cost-effective on-device + local-first design (D-002).
- Pretrained ImageNet model now, fine-tune later (D-003).
- Owner constraint: datasets only from US/EU/Canada/South Korea (D-004).
- Owner direction: no "is this correct?" prompt; the scan should *inform* and reveal mixes. Mixed-breed accuracy
  needs DNA-labeled photos, so the plan is an "Add your DNA results" feature (D-005, D-006).

**Built:**
- Expo SDK 58 tabs project; removed template screens.
- Tabs: Today (checklist), Breed Scan, Food Guide.
- Breed engine in `lib/breed/` with TFLite MobileNet v1 + demo fallback + tested postprocessing.
- Docs: AGENTS.md, CLAUDE.md, docs/{PROGRESS,DECISIONS,BREED_MODEL,SESSION_LOG}.md.

**Verified:**
- `npm run typecheck` passes; `npm test` gives 4/4 passing.
- `npx expo export --platform ios --platform android` bundles successfully (tflite asset included).
- `expo-doctor` 18/20 passed (2 network-only failures in the sandbox).

**Not verified:** running on a device or simulator (no dev build yet), real model output quality, `expo lint`.

**Follow-ups:** first dev build and on-device check of the TFLite pipeline; bundle ID and EAS setup; app icon.

**Later the same day:** owner approved UK datasets (D-007).

---

## 2026-12-17 (session 2): datasets + training pipeline
**Trigger:** Owner tested a dev build. Accuracy depends a lot on photo quality, and look-alike breeds (Maltese / Coton /
Maltipoo) fail. Root cause: the ImageNet model only knows 118 breeds (no Coton, no doodles), and it is small and old.

**Decisions:** D-008: every dataset source allowed except Chinese ones (supersedes D-004/D-007).

**Built:**
- `ml/` Python pipeline: taxonomy (392 classes from real source label lists), source downloaders, Wikimedia fetcher,
  manifest builder (dedupe + license tracking + split), trainer (EfficientNetV2-B0, class-balanced, eval report,
  TFLite export), installer, Colab notebook, and 6 unit tests.
- App: two-stage classifier (ImageNet gate + fine-tuned model via generated `lib/breed/customModel.ts`), breed info
  for breeds without profiles, and designer-cross display ("A cross of Maltese × Toy Poodle"). 5 app tests.

**Verified:** taxonomy maps all Oxford labels, 163 of 169 dog.ceo labels (6 skipped on purpose) and 352 of 355 FCI
labels; the Wikimedia fetch works (e.g. Coton 45, Havanese 77, Maltipoo 36 free photos available); the end-to-end
smoke run went from sample → train → export → install → iOS/Android bundle. The toy model was removed afterwards.

**Bugs found by the smoke test and fixed:** pandas groupby dropped the label column; Keras `compile` positional
args; augmentation ops not exportable to TFLite; `from_concrete_functions` dropped the weights (NaN output); braces
in the install template.

**Not done / next:** full Colab training run → install → check accuracy on device; profiles for new breeds;
photo-quality check; Petfinder (API terms unverified).

## Session 3 (2026-12-17): repo + Colab setup
- Removed the leftover 2-class smoke-test model from `assets/models` (app back to ImageNet-only until the real model is trained).
- Code pushed to GitHub (private repo); history rewritten so commits use the personal identity (repo-local git config).
- Colab notebook: `USE_DRIVE` switch (Drive is optional; `False` = Colab temp disk, no resume) and the GitHub token is read from the
  `GH_TOKEN` Colab secret instead of being pasted into the notebook.
- Next: full training run in Colab, then `install_model` and on-device test.
- Notebook default switched to `USE_DRIVE = True` (owner will use a separate Google account for Drive); notebook
  now stops at the first failing step and falls back to a tokenless clone for a public repo.
- Product: monetization plan recorded as **D-009** (freemium; care-focused subscription; safety info never
  paywalled; RevenueCat; no backend). Roadmap added to PROGRESS.md as "Milestone v1.5: Premium".
- Feature: **shareable scan result card** (`components/ShareResult.tsx`, `lib/breed/share.ts`). Preview sheet →
  PNG capture (react-native-view-shot) → system share sheet (expo-sharing). Card is always light theme, uses
  "looks like" wording and a "not DNA" footer; hidden for demo results. Percentages now use largest-remainder
  rounding so they always sum to 100 (screen and card). `DonutChart` gained an optional fixed `colors` prop.
  New native modules → **a new dev build is required**. 3 new unit tests (`tests/share.test.ts`).
- Product: **meal guide** recorded as **D-010** (easy treat/topper recipes, not complete diets; ingredient safety
  test against the food list; ≤ 10% of daily calories; vet review before launch). Added to the v1.5 roadmap
  as step 2b, after the health log.
- Share card hardened: `shareSupported` checks for the ExpoSharing and RNViewShot native modules; `expo-sharing`
  is required lazily. Older app binaries (e.g. the Dec 17 Android build) hide the Share button instead of throwing
  "Cannot find native module 'ExpoSharing'". Lesson: adding a native module = rebuild **every** device's dev build.

## Session 4 (2026-12-20): dog profile
- **Dog profile** (`app/dog.tsx`): photo (copied to the document dir via expo-file-system, `lib/dogPhoto.ts`), name,
  breed, age (stored as an approximate birth date), weight (lb/kg), sex, spayed/neutered, and "About the breed"
  cards. Breed comes from **"Save to profile"** on a scan result (shares kept, "based on looks" note) or a
  **manual picker** (up to 3 breeds from `lib/breed/catalog.ts`: 118 ImageNet breeds + the custom model's labels).
- Today tab: the name field became a dog card (photo, name, breed summary, age) that opens the profile.
- Food tab: life stage defaults from the profile (`suggestedLifeStage`).
- `usePersistentState` now shares values per key across mounted screens (tabs stay mounted, so edits on one tab
  were invisible on others until restart).
- `DogProfile` moved to `lib/dog.ts` with optional new fields: old `{ name, weightKg }` data loads unchanged.
- `expo-file-system` declared directly (already in every build via `expo`, so **no rebuild needed**).
- 6 new unit tests (`tests/dog.test.ts`), 14 total.

## Session 5 (2026-12-20): profile fixes, look-alikes, breed facts (D-011)
- Profile: "Save to profile" from a scan updates immediately (photo copies in the background); first save opens the
  profile. **Remove this dog** on the profile (deletes photo + profile; checklist kept).
- Colab notebook: `run()` now streams each step's output into the cell (Colab hides child-process output).
- Look-alike breeds: no dedicated model yet. Plan: read `eval_report.md` confused pairs from the current run, then
  specialist models per look-alike group + label smoothing / extra weight on confused pairs (not started).
- **Breed facts (D-011):** bundled static JSON from trusted sources only, every fact cited, drafts never ship.
  Pipeline: `kyd_ml.breed_facts` (prefill/check/build), `kyd_ml.fact_sources` (fetch FCI standard PDFs + Royal
  Kennel Club pages, cached, 2 s/request; autofill drafts). App: `lib/breed/facts.ts` (lookup, designer → parents,
  `mixTraits` by scan share) + `tests/breedFacts.test.ts` (shipped file must cite trusted sources).
- Batch 1: 58 drafts (6 hand-written look-alikes, 52 auto-filled). Bugs found by spot check and fixed: PDF headings
  wrapping across lines / misspelt in the standard; navigation text picked up as a health test. Machine values are
  marked `"auto": true` so re-runs can correct them; human edits are never overwritten.
- Next: see PROGRESS.md row 0 (write own-words text + fun facts, fix skipped sizes, review, verify, show in UI).

## Session 6 (2026-12-20): breed facts batch 1 written
- `fact_sources` parser fixes: `parse_size` handles per-sex single values, "at least X … should not exceed Y",
  "cms", "14, 5 kg"; refuses lone open bounds and multi-variety standards (returns None for a human). Poodles now
  matched to FCI No. 172 + RKC `poodle-*` pages (`FCI_SHARED`, `RKC_ALIASES`). RKC "DNA test for" lines split
  from the condition link are joined. Tests: 24 ML tests pass.
- All 58 batch-1 drafts filled (4 parallel writer agents, one breed group each): own-words temperament/coat,
  2–3 sourced fun facts each (152 total), sizes per D-011 addendum 2, all Wikidata values removed.
- Verification: `breed_facts check` clean; copy check (8+ word runs shared with source excerpts) → 6 near-verbatim
  texts rephrased; grounding spot-check of risky fun facts against cached FCI PDFs / RKC pages (all found).
- Source conflicts left for the reviewer in `_review_notes`: Poodle origin (FCI France vs RKC Germany), Coton
  recognition year (1970 vs 1990), Lhasa arrival date, German Shepherd club year, Husky origin wording.
- Known extraction gaps: Dachshund "COUNTRY OF ORIGIN" heading not parsed; English Bulldog temperament excerpt
  runs into HEAD. Not fixed yet (drafts were corrected by hand).
- Next: human review → verified → build; manual sources (APBT, Papillon, Pomeranian); UI.
- **Breed facts UI** (same session): pure display helpers in `lib/breed/facts.ts` (`formatRange` imperial-first with
  metric in brackets and "about" for single values, `citedSources`, `sourceName`, `MIX_MIN_COVERAGE`), 2 new tests
  (21 app tests pass). `components/BreedFacts.tsx`: `BreedFactsSection` (compact on scan cards, full on the profile;
  designer crosses described from parents with a note) and `MixTraitsCard` (profile, scan-sourced breeds only; the
  "Other breeds" share counts as unknown so coverage isn't overstated). Typecheck + iOS/Android export pass.
  Renders nothing while `assets/data/breed_facts.json` has no verified breeds, so it's safe to ship now; not yet
  checked visually (needs a verified breed + device/simulator).
- Clarified with the user: "verified" = human review per D-011 (check each value against its source, resolve
  `_review_notes`, set status/reviewed_by/reviewed_on, run `build`). AI can't self-verify its drafts. Offered a
  review page to speed this up.
- **Owner decision (D-012):** treat batch 1 as verified for now. 57 files set to `verified` with
  `"_provisional": true` and a provisional `reviewed_by`; APBT stays draft (no content). `build` → 57 breeds,
  84 KB. App tests (21, incl. "shipped file cites trusted sources"), typecheck, ML tests, iOS export all pass with
  the real data. Next: look at the screens on a simulator; real review before public launch.
- **Owner rule (D-013):** breed facts must keep up with the model: after training, facts for ≥ 90% of model classes,
  none thin (≥ 4 facts + 1 fun fact). Added `model_coverage()` to `kyd_ml.breed_facts` (printed by check/build and by
  `install_model`), with a test (25 ML tests pass). No fine-tuned model is installed yet, so it reports "target
  applies after install".
- **Owner idea (D-014):** premium "Try this meal": a personalized meal/treat suggestion with recipe and portion,
  picked on-device from the dog profile. Needs a bigger, structured recipe dataset (~60 before launch, 100+ later)
  than D-010's 10–15. Added two v1.5 rows to PROGRESS (feature + dataset). Planning only, no code.
- **Owner rule (D-015):** recipe content must cite trusted websites, like breed facts. Initial food/recipe trusted
  list (ASPCA, Pet Poison Helpline, Merck Vet Manual, FDA, WSAVA, ACVN, Tufts/Cornell/UC Davis, AKC, PubMed/DOI,
  USDA FoodData Central). Found that `lib/data/foods.ts` has no per-item sources → added a PROGRESS row to retrofit
  them first. Planning only, no code.
- **Owner direction (D-016):** daily "Try this meal today!" → target **400+ recipes**, each with an image and its
  source/license. Kept D-010 framing (topper/treat, ≤ 10% budget, not a diet). Noted consequences: images can't
  all be bundled (thumbnails + static CDN), recipes need a validated pipeline like `ml/breed_facts`, vet review
  cost at scale. Updated the two PROGRESS rows. Planning only, no code.
- **Plan (D-017, not final):** fetch recipes + images from a static file host (cached, starter set bundled),
  no database until per-user features need one. Added a PROGRESS row. Planning only, no code.

## Session 7 (2026-12-21): training survives Colab disconnects
- Problem: Colab disconnects (GPU limit) before training ends; `train.py` only wrote the TFLite at the very end,
  so nothing usable was exported, and there was no way to continue.
- `ml/kyd_ml/train.py`: progress saved after **every epoch** (both phases) to `export/last.weights.h5`,
  `best.weights.h5` (best val accuracy across phases/sessions) and `train_state.json` (classes, settings, epoch
  targets, epochs done), with atomic writes. `--resume` continues at the next epoch with the saved classes/settings
  (cosine schedule kept on track); `--export-only` evaluates + exports the best checkpoint, and `eval_report.md`
  marks unfinished runs **PARTIAL**. The shipped model is always the best checkpoint. `--mixed-precision`
  (≈2x faster on a T4); export rebuilds the model in float32 because TFLite can't convert float16 convolutions
  (found by testing).
- Tested locally on the 2-class smoke dataset: fresh run, resume + extend, export-only (PARTIAL label), real
  `kill -9` mid-training then resume (continued at epoch 4/6), TFLite loads with float32 in/out. Original local
  `ml/export` restored afterwards. Not yet run on Colab with the full dataset.
- `train_colab.ipynb`: Train cell uses `--resume --mixed-precision`; new "Export the best model so far" cell;
  intro explains what to do after a disconnect. `ml/README.md`: "Interrupted training" section.
- **Colab follow-up (same session):** the owner uploads the code to Colab manually (GitHub clone unreliable), and
  running only the last cells after a disconnect failed: every cell depended on setup state that a new runtime
  loses. Fixes:
  - `kyd_ml.pack_colab` → `ml/dist/KnowYourDog-colab.zip` (15 files incl. `lib/breed/breeds.ts` + ImageNet labels,
    which `taxonomy.py` needs). Upload to `My Drive/know-your-dog/`.
  - `train_colab.ipynb` rewritten as 5 steps: **Setup (run every time)** finds the newest zip on Drive / Files panel
    (GitHub fallback), links data/export to Drive, reports saved progress; Datasets (skips if manifest exists);
    Train (`--resume --mixed-precision`); Export best so far; Results + download. Steps 2–5 refuse to run without
    Setup and say why.
  - `train.py`: imports an old-script `best.keras` on `--resume` / `--export-only` (head counted done, fine-tune
    continues), clear error when no breed meets `--min-per-breed`, `keras.models.load_model` (tf.keras has no
    `keras.saving`).
  - Tested with a local Colab simulator (real notebook cells, Drive mount stubbed, `/content` remapped): Train
    without Setup → clear error; Setup + Train; "disconnect" + Setup + Train resumed at fine-tune 3/4; dataset step
    skips; old `best.keras` → export-only (PARTIAL, val unknown) and → resume. Not yet run on real Colab.
- Confirmed with the owner: the new notebook has no token prompt (the old cell 2 `getpass` is gone). With the zip on
  Drive, GitHub is never used; without it, the GitHub fallback reads the `GH_TOKEN` secret silently and otherwise
  tells you to upload the zip.
- **Backend plan (D-018, planned):** Supabase preferred (Storage for recipe content now; Postgres + Edge Functions
  when per-user features come). Notifications via `expo-notifications`: local first (meal of the day, care
  reminders, no server), remote push later via Expo Push sent from Supabase. Firebase optional: only a project for
  Android FCM credentials. Updated the PROGRESS rows (remote content, new remote-push row).
- Owner may make the GitHub repo private: nothing depends on it being public (Colab uses the Drive zip; GitHub
  fallback supports a token). Only the Wikimedia contact URL in the notebook would become a dead link (courtesy only).
- **Data priorities agreed** (no GPU today): 1) food-safety sources, 2) breed facts for remaining breeds (needs the
  full `taxonomy.json` + `report.md` from Drive to know the model's classes), 3) recipe format + validator then
  batches, 4) ~365 daily dog facts, 5) health watchlist content.
- **#1 done: food-safety sources (D-015).** Two research agents opened a trusted page for every one of the 42 items
  (AKC "can dogs eat X" pages, ASPCA, Pet Poison Helpline, Merck Vet Manual, FDA). `lib/data/foods.ts` items now have
  `sources`; `lib/data/foodSources.ts` holds the trusted food/recipe site list + `isTrustedFoodUrl`;
  `tests/foods.test.ts` fails on an unsourced/untrusted item; the Food Guide shows "Source: …" links.
  Corrections from the sources: **plain yogurt safe → caution** (AKC: many dogs can't digest lactose); avocado kept
  "don't feed" but note now says the pit is the main risk and persin upsets the stomach (ASPCA/FDA: only mildly
  toxic to dogs); cashews (no "roasted"), sweet potato (cooked, peeled, never raw), strawberries, grapes, coffee
  reworded. Audit trail: `docs/research/food_sources_2026-12-21.json`. 24 app tests pass.
- **#2 started: breed facts for the remaining 97 known breeds** (facts don't need the model; the model's list
  only sets priority/coverage). First autofill was blocked by the sandbox network allowlist (fci.be,
  royalkennelclub.com): it only created 97 empty draft files, filled on re-run. Added Belgian Shepherd varieties
  (Malinois, Tervuren, Groenendael) to `FCI_SHARED` (FCI No. 15) + `RKC_ALIASES`. Still no FCI/RKC page (manual
  source later, like APBT): American Bulldog, Patterdale Terrier, Bluetick / Plott / Redbone / Treeing Walker
  coonhounds.
- **Owner principle:** more data is better. Datasets should be large in volume, not only trusted. Trusted
  sources stay mandatory (D-011/D-015), but volume is a goal: more breeds (all FCI breeds, beyond the model's
  classes), more facts per breed (~8–10 fun facts, several trusted sources per breed: FCI + RKC + AKC), 400+
  recipes, ~365 daily facts. Never pad with unsourced content.
- Batch 2 sources fetched (after the owner allowed royalkennelclub.com + fci.be in the sandbox): 98 drafts,
  91 with source text (FCI 90, RKC 72). No FCI/RKC page (manual source later): American Bulldog, APBT, Patterdale
  Terrier, Bluetick / Plott / Redbone / Treeing Walker coonhounds. Writing pass started: 6 parallel writer agents
  (~15 breeds each), shared brief, target 4–8 sourced fun facts per breed from the full FCI PDF + RKC text.
- **Batch 2 breed facts done (91 breeds, provisional per D-012 addendum).** 6 writer agents wrote own-words
  temperament/coat and **537 sourced fun facts** from the full FCI standard + RKC text; open source conflicts and
  thin-source notes are in each file's `_review_notes`. Finishing steps:
  - German Spitz (FCI No. 97) mapped to Keeshond + Pomeranian in `FCI_SHARED` (Pomeranian is verified, so
    autofill skips it). `parse_size` now reads "49 ± 6 cm" / "45 cm ± 5 cm" as a range (Keeshond 43–55 cm;
    test `test_size_plus_minus`). Re-ran autofill on all drafts: 79 auto values filled/refreshed (human values untouched).
  - Copy check (8-gram vs source text): 3 near-verbatim lines rephrased (Appenzeller temperament, Entlebucher and
    Shar Pei fun facts); colour lists left as-is (factual enumerations).
  - Grounding check (every number + proper name in a fun fact must appear in its cited source): 39 / 537 flagged,
    all checked by hand: paraphrase only ("1700s" = "18th century", "Britain" = "UK", Napoleon = Bonaparte), except
    the Norwegian Lundehund distemper period, corrected ("between the World Wars and just after WW II").
  - toy_terrier = English Toy Terrier (taxonomy.py), so FCI No. 13 is the right source.
  - **148 / 166 known breeds now ship** (`assets/data/breed_facts.json`, 253 KB, was 57 / 84 KB). Still drafts with
    no trusted source: APBT, American Bulldog, Patterdale Terrier, Bluetick / Plott / Redbone / Treeing Walker
    coonhounds. 24 app tests, typecheck, 26 ML tests pass.
- **Breed facts batch 3 ("remaining things"): RKC pages for 23 more breeds + 98 new fun facts.**
  - RKC lists many breeds as "Group (Variety)" (`retriever-golden`, `spaniel-cocker`, `foxhound`, `hungarian-vizsla`,
    `japanese-shiba-inu`, ...): 23 aliases added to `RKC_ALIASES`, incl. batch-1 breeds (Golden, Labrador, Cocker,
    English Cocker, Springer, Vizsla, Shiba, Dachshund, Chihuahua). Dachshund/Chihuahua use the smooth variety page.
  - **Bug fixed:** the RKC "Akita" page is the *American* type (UK naming); our Japanese `akita` cited it. Now
    `akita` → "Japanese Akita Inu", `american_akita` → "Akita". Removed the wrong values + 1 fun fact, cleared the
    stale cache (`ml/data/fact_sources/rkc/<id>.html` is keyed by our id: delete it when a mapping changes).
  - `autofill --fill-verified`: adds missing values / new source pages to verified files; never replaces a value
    or health entry and never adds sizes (they need a human: a first run re-added 4 sizes batch-1 reviewers had
    removed, and took Pomeranian's height from the Keeshond section of the shared German Spitz standard; all
    reverted, Pomeranian set to 18–24 cm by hand). Autofill also never writes a single-value size `[x, x]` now;
    13 such auto values in batch 2 were removed (D-011 addendum 2). Tests: 28 ML tests.
  - 2 writer agents (R1 retrievers/spaniels, R2 the rest): **98 new sourced fun facts** (51 + 47 + 2 Akita after
    the refetch). Thin files fixed: Curly-coated 1 → 6, Flat-coated 2 → 7, Sussex 3 → 8, Golden 0 → 5, Chihuahua
    2 → 8, Akita → 9. Copy check: 2 more rephrased by me (Vizsla, Chihuahua); grounding: 18 flags, all paraphrase.
    New `_review_notes`: Shiba "natural monument" 1937 (FCI) vs 1936 (RKC); English Cocker recognition year;
    American Cocker weight [9, 13] cited from RKC (FCI has none); Akita "unchanged for centuries" (RKC) vs crosses
    from 1868 (FCI).
  - Accident: a reformat one-liner truncated `english_springer_spaniel.json`; restored from the built
    `assets/data/breed_facts.json` (all shipped content intact; old `_review_notes` lost) + re-autofill.
  - **Ships: 148 breeds, 779 fun facts, 279 KB.** 24 app tests, typecheck, 28 ML tests pass.
  - Blocked: the 7 breeds without FCI/RKC page (APBT, American Bulldog, Patterdale, Bluetick/Plott/Redbone/Treeing
    Walker) and AKC as a 3rd source need `www.akc.org` (and optionally `www.ckc.ca`) allowed in the sandbox; the
    owner was asked. UKC: hand citation only (robots.txt reserves AI use).
- **CKC added as 3rd breed source (owner allowed www.ckc.ca).** robots.txt: `Disallow:` (empty) = all allowed.
  `fact_sources.py`: `ckc_index` (breed-sitemap.xml, English pages only, 224), `ckc_match` (+ `CKC_ALIASES`;
  tuple values for one page → several ids, e.g. Belgian Shepherd → malinois/tervuren/groenendael; CKC "Akita" =
  American type, "Japanese Akita" = `akita`), `ckc_sections` (whitelist: Summary/og:description, Origin,
  Temperament, Activity Level, Coat, Colour, Grooming, Training, Health → `_extracted.ckc_text`), `sources.ckc`.
  141 / 155 breed files have a CKC page. Not on CKC: the 7 US breeds, Border Collie, Bolognese, Coton (404).
  30 ML tests.
  - 6 writer agents (C1–C6, brief `writer_brief_ckc.md`): **+555 CKC-sourced fun facts** (up to 10 per breed),
    ~100 existing facts gained a `ckc` citation, missing temperament/coat filled (Keeshond, Papillon, Ibizan,
    Pomeranian). Conflicting CKC claims were NOT added, only logged in `_review_notes` ("2026-12-21 CKC:"),
    e.g. Leonberger dates, Pekingese 4 vs 5 dogs, Borzoi standard 1650 vs 1888, Japanese Chin arrival, Norwich/
    Norfolk split 1963 vs 1964, Newfoundland Viking dates, Toy Poodle origin + size.
  - Lifespans from CKC ranges (allowed by the brief: a cited source gives a range): English Cocker 12–16,
    Irish Water Spaniel 10–12; still to confirm against a vet source.
  - My checks: copy check over all files (1 more rephrased: Coton; colour lists left); grounding of all 639
    ckc-cited fun facts: 48 flags, all paraphrase / unit conversion (Saint Bernard "a pound a day" = 0.45 kg).
  - **Ships: 148 breeds, 1,334 fun facts (was 779), 363 KB.** 24 app tests, typecheck, 30 ML tests pass.
  - Still < 4 fun facts (thin FCI/RKC text, no CKC page): Border Collie (2), Bolognese (2), Coton (2) → AKC.
- **AKC added as 4th breed source (owner allowed www.akc.org).** robots.txt checked first (only /wp-admin/,
  /hidden_tag/, /tag/, puppy listings blocked). `fact_sources.py`: `akc_index` (wp-json breedlist.json, 297
  breeds), `akc_match` (+ `AKC_ALIASES`: AKC "Akita" = American type, `japanese-akitainu` = `akita`, poodles,
  Belgian varieties, Chinese Shar-Pei), `akc_parse` (page `<Attribute>` height/weight/life expectancy;
  `data-js-props` JSON trait scores + standard sections), gap-filling in `autofill_doc`. 32 ML tests.
  - Autofill over all 155 files: **608 values** (146 lifespans, 150 trainability, 150 barking, 125 shedding,
    14 energy, 13 grooming, sizes for the 5 US drafts). Lifespan extremes checked (Irish Wolfhound 6–8 … Coton
    15–19), all as AKC states.
  - Wrote the 5 US breeds by hand from AKC text only (Plott, Bluetick, Redbone, Treeing Walker, American
    Bulldog: temperament/coat/bred_for + 2–4 fun facts each) and promoted them provisionally (D-012). Added AKC
    fun facts to Border Collie (+3), Bolognese (+2), Coton (+3). Copy check incl. AKC text (2 reworded).
  - Still drafts (no FCI/RKC/CKC/AKC page): American Pit Bull Terrier, Patterdale Terrier (UKC by hand only).
  - **Ships: 153 breeds, 1,357 fun facts, 422 KB; lifespan for 148, trainability 152, barking 151.**
    24 app tests, typecheck, 32 ML tests pass.
- **Recipe format + validator (D-019).** `ml/kyd_ml/recipes.py` (check / build / stats), `ml/recipes/README.md`,
  `ml/recipes/ingredients.json` (16 safe foods + water; calories empty until USDA FDC is reachable), 3 example
  drafts (frozen pumpkin & banana bites, chicken & rice topper, baked sweet potato chews; safety notes restate the
  checked `foods.ts` notes with their AKC pages). Validator reads `lib/data/foods.ts` + `foodSources.ts` directly
  (no copies). App: `lib/recipes/recipes.ts` (types, `treatPortion` ≤ 10% daily kcal, `imageCredit`),
  `recipesData.ts`, `assets/data/recipes.json` (0 verified yet), `tests/recipes.test.ts` (portion math, credits,
  built JSON: trusted sources, license, safe foods). Rule found while testing: D-010's "3–5 ingredients"
  contradicts its own sweet-potato-chews example → 1–5. Tests: 27 app, 37 ML; typecheck ok.
  - Blocked: `fdc.nal.usda.gov` / `api.nal.usda.gov` not allowed in the sandbox (asked the owner); only 16 safe
    foods (next: add sourced AKC "can dogs eat X" items to `foods.ts`); image source not chosen yet.
- **Ingredient calories from USDA FoodData Central** (owner allowed api.nal.usda.gov). 10 / 16 filled (SR Legacy,
  exact entries recorded in `fdc_description`: pumpkin canned 34, banana 89, blueberries 57, strawberries 32,
  apple w/o skin 48, watermelon 30, carrot 41, green beans boiled 35, cucumber 15, sweet potato boiled 76 kcal/100 g).
  The shared DEMO_KEY hit its rate limit (429); the other 6 (chicken, turkey, salmon, egg, rice, oats) have an
  `fdc_query` and fill with `python -m kyd_ml.recipes fdc` (new command; `FDC_API_KEY` env, exact matches only).
  Pumpkin bites + sweet potato chews now only lack an image.
- **Food-safety guide 42 → 104 items** (D-015). Listed AKC's 103 "Can dogs eat X?" articles from the AKC sitemap,
  fetched the 63 for foods not yet covered (2 s apart), saved the article text, and had 3 agents classify them
  (safe = AKC says yes as an occasional treat; caution = small amounts / real risks; toxic = don't feed), each
  with a verbatim evidence quote. My audit script checked every quote against the page, AKC URLs, unique names,
  ≤ 120-char notes, no 8-word copying: all 62 passed (wheat skipped: article is about grain allergies).
  Added 24 safe, 29 caution, 9 toxic. Now 40 safe / 41 caution / 23 toxic. Audit trail:
  `docs/research/food_sources_akc_2026-12-21.json`. Judgement calls: citrus (grapefruit, lemons, limes) toxic
  (AKC: don't feed, rinds dangerous); walnuts toxic (black/moldy toxic); cherries caution (flesh only);
  popcorn / pumpkin spice / pork / potatoes caution.
  - Recipe ingredients 17 → 37 (20 new safe foods, each with an `fdc_query`); calories pending: the shared USDA
    DEMO_KEY is still rate-limited → run `python -m kyd_ml.recipes fdc` later or with `FDC_API_KEY`.
  - 27 app tests, typecheck ok.
- Owner: recipe image route **TBD, leaning to AI illustrations** (D-016 addendum). Added optional `image_prompt`
  (validated 20–400 chars, not shipped) so drafts can carry an illustration description for later batch
  generation.
- **Recipe batch 1: 38 new drafts (41 total).** Planned for variety first (frozen / baked / no-cook / stovetop;
  treats, toppers, special meals; summer/winter; birthday; training), then 2 writer agents (brief:
  scratchpad `recipe_brief.md`). Added baking ingredients `oats_dry` and `egg_for_baking` (map to the safe oatmeal
  / cooked-egg items; always baked through). Writers' choices: chicken is simmered before jerky/training bites
  (safer than drying raw); shrimp recipe uses 2 shrimp per batch (AKC "one or two"); puppy only on plain,
  soft, single-protein recipes (6). `check`: 0 errors; my 8-word copy check vs all AKC food pages: 0 hits.
  Stats: 27 treats / 10 toppers / 4 special meals; puppy 6, adult 41, senior 40; thin: sensitive_stomach (1),
  training_treat (2), birthday (2) → target in batch 2.
  - Removed zero-width characters copied from AKC page titles (foods.ts celery title, 2 recipes, audit file).
  - Still blocking `verified`: calories for 28 ingredients (USDA DEMO_KEY still rate-limited) and images
    (route TBD, leaning AI illustrations; every draft has an `image_prompt`).
- **Recipe batch 2: 40 new drafts (81 total)**, aimed at batch-1 gaps: bland/upset-stomach toppers, puppy,
  training treats, birthday/gotcha day, plus frozen/baked/topper/no-cook recipes using little-used ingredients
  (orange, kiwi, eggplant, bell pepper, quinoa, beets, mango). Rules added to the writer brief:
  `sensitive_stomach` only for chicken / white rice / pumpkin recipes (the foods AKC's upset-stomach page
  supports; turkey/cod bland toppers are `soft` only); no health claims (e.g. no teething claim on frozen carrot
  coins; "soothing" dropped from a title); orange kept to ~1 segment per portion (AKC "one or two segments").
  `check`: 0 errors; 8-word copy check of all recipe prose vs AKC food pages: 0 hits. Stats: 51 treats /
  23 toppers / 7 special meals; puppy 17, adult 81, senior 78; sensitive_stomach 4, training_treat 9,
  birthday 6. USDA DEMO_KEY still 429 → calories for 28 ingredients still pending. 27 app tests, ML tests,
  typecheck ok.
- **Recipe batch 3: 40 new drafts (121 total)**, past the ~100 launch target for "Try this meal today" (once
  calories + images + review make them `verified`). Focus: senior soft meals, low-calorie toppers, quinoa/shrimp/
  beef bowls, baked meatballs/frittata bites/pancakes/cookies, frozen treats, no-cook fruit cups, oven-dried
  chips and jerky (meat cooked through first; dried/chewy items adult only), winter stews, 2 birthday treats.
  Writers kept each recipe distinct from similar existing ones (e.g. beef broth with green beans vs chicken/
  carrot; shrimp ≤ 1 per portion; beet a small share per AKC sugar note). `check`: 0 errors; prose 8-word copy
  check vs AKC pages: 0 hits. Stats: 79 treats / 30 toppers / 12 special meals; puppy 18, adult 121, senior 108;
  sensitive_stomach 5, birthday 8, training 9. ML tests OK.
- **Recipe batch 4: 121 → 405 drafts (400+ target reached).**
  - Added the 4 remaining safe foods as ingredients: `cilantro`, `lettuce`, `radish`, `nori` (with `fdc_query`).
  - 7 writers × 40 by theme (brief addendum: scratchpad `recipe_brief_b4.md`): puppy + training, frozen,
    baked, toppers (15+ low-calorie), special meals (incl. sushi-style nori dishes with cooked fish only),
    no-cook (lick-mat spreads, snuffle-mat mixes, lettuce wraps), senior + bland + oven-dried.
  - New near-duplicate checker (scratchpad `dupcheck.py`: same kind + ingredient set + form, duplicate titles,
    AKC 8-gram prose, shared step text). Removed 10 same-dish-relabelled recipes (puppy_/senior_ copies of
    existing mashes, scrambles, muffins; cucumber-melon cup vs melon medley), then 1 writer added 14 replacements
    built on under-used ingredients (brussels sprouts, eggplant, cantaloupe, peach, kiwi, berries, beets).
    11 groups still share kind + ingredients + form but are different shapes (e.g. jerky strips vs training
    cubes, meatballs vs training squares) — kept.
  - `check`: 0 errors; AKC copy check: 0 hits; ML tests OK; 27 app tests pass.
  - Stats: 245 treats / 103 toppers / 57 special meals; puppy 64, adult 405, senior 373; sensitive_stomach 20,
    training 35, birthday 15, summer 118, winter 53.
  - USDA DEMO_KEY let one request through: chicken_breast = 165 kcal/100 g (fdc 171477). 31 ingredients still
    need calories (`python -m kyd_ml.recipes fdc`, best with `FDC_API_KEY`).
- **Daily dog facts (D-020): 481 facts, all evidence-checked.**
  - New pipeline `ml/kyd_ml/dog_facts.py` (fetch / check / build / stats) + `ml/dog_facts/` (README, `pages.txt`,
    `facts/D1–D6.json`) + `ml/tests/test_dog_facts.py` (10 tests). App: `lib/facts/dailyFacts.ts` (`factForDay`,
    one fact per local day, optional per-install offset), `lib/facts/dogFactsData.ts`, `tests/dogFacts.test.ts`
    (4 tests), `assets/data/dog_facts.json` (177 KB, topics interleaved).
  - Sources: 143 AKC expert-advice articles (senses, body, behavior, cognition, puppies, history, health), picked
    from AKC's article sitemaps (5,155 URLs); text extracted from `div.article-body` and cached in
    `ml/data/dog_facts/` (git-ignored).
  - 6 writer agents (~24 pages each, brief: scratchpad `dogfacts_brief.md`). Every fact has a word-for-word
    `evidence` quote that `check` finds on the cached page, and no 8-word run copied from the page. Writers
    skipped ads, product/event news and advice; breed trivia only when it illustrates a general point.
  - 486 written → removed 5 same-fact-different-words pairs (whiskers, vomeronasal organ, paw scent glands, head
    tilt) and tightened the near-duplicate threshold to 45% word overlap → 481. 142 pages cited.
  - ML tests OK; 31 app tests pass; typecheck ok.
- Reviewed "what else can be done now" with the owner; recorded the ordered data queue in PROGRESS
  ("Next steps: data queue"): commit; do & don't + training tips; ASPCA plants; health watchlist; breed facts at
  scale; more dog-fact sources; care guides. Blocked on the owner: FDC key, image route, vet reviewer, UKC.
- **Owner request → D-021 (planned):** new "Do & don't" section (how to treat a dog: what dogs like/dislike, how
  hitting, yelling/voice tone and other owner behavior affect them, good and bad) + **training tips** (humane,
  reward-based). Data first, UI TBD; it is the next data step. Plan: same evidence-checked pipeline as daily
  facts; reward-based only (punishment/aversive tools appear only as "don't" with reasons); proposed sources AKC,
  ASPCA, AVSAB, ACVB, RSPCA, HSUS, Merck behavior, vet-school behavior services. Added 2 PROGRESS rows (2c).
- Owner committed the session's data work as `1ea772a` ("data": recipes, dog facts, breed facts, food guide,
  pipelines, docs through the daily dog facts). The D-021 plan + data queue edits above came after it.
- **D-021 first batch: behavior guide = 207 do & don't items + 83 training tips, all evidence-checked and
  reviewed.**
  - Network: only www.akc.org reachable; avsab.org, aspca.org, rspca.org.uk, humanesociety.org,
    merckvetmanual.com, dacvb.org were denied by the network filter → batch 1 is AKC-only.
  - Reading list `ml/behavior_guide/pages.txt`: 62 do/don't pages + 83 training pages, hand-picked from AKC's 556
    training articles and behavior pieces (no news, sports, breed timelines). All 145 fetched.
  - New `ml/kyd_ml/behavior_guide.py` (+ 9 tests) reusing `dog_facts` fetch/evidence/copy helpers (made
    `run_fetch` / `cached` / `page_urls` take a pages list + cache dir). Reward-based rule in code (AVERSIVE).
    App: `lib/behavior/guide.ts` (`dosForTopic`, `tipsFor`), `guideData.ts`, `tests/behaviorGuide.test.ts` (3).
  - 7 writer agents (brief: scratchpad `behavior_brief.md`): 228 items + 96 tips. Writers refused aversive page
    advice (bitter/pepper/citronella sprays, "eh eh", scruffing, "OUCH", "everything belongs to you").
  - I removed "don't soothe with it's okay" (comfort-reinforces-fear myth; contradicts AVSAB and another item).
  - Independent review against full pages + AVSAB consensus: 207 do/don't (46 rewritten, 20 dropped), 83 tips
    (25 edited, 13 dropped; 19 tips got extra evidence quotes for steps that rested on text outside the quotes).
    E.g. "Don't hold a hard stare" was really about a dog's stare → "Don't ignore a dog's long, hard stare".
  - Fixed: the two new Python test files lacked the `sys.path` line, so `unittest discover -s ml/tests` from the
    repo root failed on import; now OK. 34 app tests pass; typecheck ok.
- Owner allowed www.dacvb.org in the network filter, but the site answers every automated request (pages,
  sitemap, robots.txt) with a Cloudflare bot challenge (HTTP 403, `cf-mitigated: challenge`). Not worked around;
  noted in `ml/behavior_guide/trusted_sources.json` as "cite by hand only" (like UC Davis VGL). Other expert sites
  (avsab.org, aspca.org, rspca.org.uk, humanesociety.org, merckvetmanual.com) are still not allowed.
- humanesociety.org now redirects to www.humaneworld.org (HSUS renamed Humane World for Animals); added both to `ml/behavior_guide/trusted_sources.json`. The new domain is not yet allowed in the network filter.
- **D-021 expert sources → behavior guide 506 do & don't + 114 training tips (all evidence-checked + reviewed).**
  - Owner allowed www.dacvb.org (Cloudflare bot challenge, HTTP 403 → cite by hand only), www.merckvetmanual.com,
    www.humaneworld.org (humanesociety.org redirects there), www.rspca.org.uk, www.aspca.org, avsab.org.
    robots.txt checked for each (none reserve AI use; ASPCA asks Crawl-delay 10 s → honored).
  - Fetcher upgrades (`ml/kyd_ml/dog_facts.py`): `<main>` fallback for non-AKC pages, per-host `CRAWL_DELAY`,
    PDF extraction (`extract_pdf`, pypdf) + `URL | Title` lines in reading lists.
  - Reading list +87 pages: Merck 7, Humane World 24, RSPCA 34 (some redirect to the same page), ASPCA 17, AVSAB 5
    position statements (humane training, dominance, puppy socialization, positive vet care, choosing a trainer).
  - 5 writers (M1, H1, R1, A1, V1): +429 do/don't, +61 tips. Refused aversive page advice (startle noises/cans of
    pennies, holding the muzzle, citronella/anti-bark/shock/prong/choke collars, squirts, bitter sprays, "punishment
    may be appropriate", holding down for nail trims); no drug names.
  - 3 reviewers (full page + AVSAB consensus): do/don't 636 → 506, tips 144 → 114, mostly cross-source duplicates;
    AVSAB socialization item now states all of AVSAB's conditions (1 set of vaccines ≥ 7 days before class, first
    deworming, no dog parks, don't overwhelm).
  - Final scan: no pair ≥ 40% word overlap; no aversive term in any "do" item or tip. 211 pages cited. ML tests
    OK; 34 app tests pass; typecheck ok. `assets/data/behavior_guide.json` 383 KB.
- **System design (D-022, `docs/SYSTEM_DESIGN.md`).** Owner's answers: accounts + cloud sync yes; content updates
  without a store release yes; only the owner edits content for now (maybe others later); small budget (hosting +
  developer accounts).
  - Supabase (Auth, Postgres + RLS, Storage, Edge Functions) on the free tier. Content stays in the repo pipelines
    (git as CMS) and ships as versioned, sha256-checked static files + `manifest.json`; the app bundles a baseline
    and downloads newer versions. Postgres + Supabase Studio only if non-technical editors join.
  - Optional accounts (Apple, Google, magic link), guest/offline keep working; local-first sync with household-owned
    rows (family sharing ready); RevenueCat; EAS Update; local notifications first.
  - D-002 partly superseded (no backend → backend for user data; on-device inference stays); D-017/D-018 folded in.
    AGENTS.md "On-device first" rule updated; PROGRESS has a new backend milestone with phases P0–P3.
- **Colab code upload without zip.** The owner's computer can't upload zip files, so `kyd_ml.pack_colab` now writes a
  plain-text bundle `ml/dist/KnowYourDog-colab.json` (`{format, sha256, files: {path: text}}`, 18 files, 193 KB);
  `--zip` keeps the old zip. The notebook Setup cell takes the newest `.json` or `.zip` from Drive or the Files
  panel, checks the sha256 and refuses paths outside `KnowYourDog/`. Unpacking was simulated locally (train.py
  present); the setup cell compiles. Not yet run in Colab.
- **Colab via GitHub (owner on a second device; this device can't upload files).** First run: "Could not get the
  code" with no detail. Setup now says whether `GH_TOKEN` was found (prefix + length only) and prints git's error
  with the token masked, with a hint for each case (no token vs. refused token).
- **Full Colab training run started** (second device, code cloned from GitHub). Steps 1–2 done; Step 3 (Train) ran
  until the free GPU limit disconnected it. Progress is on Drive (`know-your-dog/export/train_state.json`).
  Next: Step 1 → Step 3 again (`--resume` continues at the next epoch), then Step 5 → `install_model` → device test.
- **Plant safety list (D-023), in progress.** `ml/kyd_ml/plants.py` (fetch/check/build/stats) parses ASPCA's
  dogs plant list (985 plants: 416 toxic, 569 non-toxic) and each plant page's labeled fields; list vs. page must
  agree about dogs. `lib/plants/` (search: name > other names > scientific; toxic first on ties), 6 Python + 4 app
  tests. Full fetch started (10 s Crawl-delay → ~164 min, resumable). Signs kept as ASPCA wrote them (splitting broke phrases like "mouth, tongue and lips"); a 60-term glossary adds
  plain meanings for medical words found in them. Next: finish fetch, extend glossary, build, review.
- **Plant safety list done (D-023): `assets/data/plants.json`, 985 plants, 482 KB.** Fetch: 985/985 pages, 0
  failures (10 s Crawl-delay). Fixes found by `check`: 72 pages keep dog status in a separate "Non-Toxicity" field
  (parser read only "Toxicity") → now both; 0 list/page conflicts. 416 toxic (174 flagged serious after widening the
  rule to shock, multi-organ damage, bone marrow suppression, anemia…), 569 non-toxic (10 toxic to cats, e.g. tiger
  and Easter lily). Glossary 83 terms (incl. ASPCA's "salvation" typo for salivation). Spot check vs. known plants
  (sago palm, lily of the valley, azalea, oleander, foxglove, yew, aloe, pothos, spider plant, Boston fern) correct.
  5 toxic plants have no signs on ASPCA (app should say "no specific signs listed"). 7 Python + 4 app plant tests;
  38 app tests pass; typecheck ok.
- **Breed health watchlist (D-024), in progress.** Owner: start from AKC (already allowed). AKC breed pages embed a
  health record (AKC + breed club health paragraphs, club-recommended tests, health statement PDF). Cached pages from
  12-21 lacked it (AKC sometimes serves empty breed data) → new `kyd_ml.breed_health` fetches all 297 AKC breeds
  (fields only; empty data = retry). 152 map to taxonomy ids. 156 distinct test names → `tests_glossary.json` (exact
  + patterns), all explained. 6 writer agents drafting `conditions/H1–H6.json` (evidence-checked). `lib/health/`
  (healthFor, mixWatchlist) + tests; 7 Python tests pass.
- **Breed health watchlist done (D-024): `assets/data/breed_health.json`, 297 AKC breeds, 470 KB.**
  - 6 writers → 1,087 conditions; 13 duplicate keys unified across batches (e.g. scotty/scottie cramp).
  - 3 reviewers re-read every breed's full AKC + club text: ~770 notes reworded (mostly removing warning signs and
    advice the text never gives), 9 generic items removed ("as in all breeds": Vizsla cancer, Welsh Terrier glaucoma,
    weekly ear checks…), combined "hip and elbow" entries split so elbow dysplasia merges in mixes, 7 weak evidence
    quotes fixed. 56 breeds confirmed to name no specific condition.
  - Result: 241 breeds with a watchlist, 1,089 conditions, 158 → ~145 keys; top: hip dysplasia 164, eye disease 96,
    luxating patella 75, elbow dysplasia 59, heart disease 55, PRA 52, hypothyroidism 50, bloat 45, epilepsy 42.
  - Source quirks noted (not fixed in quotes): Border Collie "progressive renal atrophy" (= retinal), Polish Lowland
    "hip dyspepsia", "¿" for apostrophes on many pages, Hokkaido club text "add something!".
  - 8 Python tests + 3 app tests (healthFor, mixWatchlist, data shape); 41 app tests pass; typecheck ok; ML tests OK.
- **Breed care tips (D-025), in progress.** AKC care paragraphs (cached in the D-024 fetch) for 295 breeds:
  nutrition is mostly boilerplate (~200 pages share the same 4 sentences), grooming/exercise/training are
  breed-specific. `kyd_ml.breed_care` (check/build/stats; evidence from the same topic's paragraph, 8-word copy rule,
  aversive rule, near-duplicate check), `lib/care/` (careFor, mixCareTips) + tests. 6 writers drafting C1–C6.
  - 6 writers done: 2,014 tips (grooming 678, exercise 615, training 584, nutrition 137); 0 errors. Writers kept only
    the reward-based parts of AKC training text that says "firm", "pack leader", "dominant", "correct immediately".
  - Nutrition repeated breeders' diet advice (raw diet for Czechoslovakian Vlciak, grain-free for Hamiltonstovare,
    "avoid corn and soy", protein %, fish-based, supplements) → new `DIET_FLAG` rule in `kyd_ml.breed_care` (23 tips
    flagged); 3 reviewers fixing those + an accuracy pass like D-024.
  - AKC page errors found: Sussex Spaniel nutrition says "The Yorkshire Terrier should do well…", Hokkaido training
    "add something!", Drentsche training = copy of its exercise text, "LÃ¶wchen" encoding, hidden \x9d after quotes.
- **Breed care tips done (D-025): `assets/data/breed_care.json`, 1,989 tips, 296 breeds, 261 KB.**
  - 3 reviewers: 25 tips removed (all diet advice / boilerplate / Sealyham "correct" food guarding), ~60 reworded
    (overreach, invented details like "curly coat", brand name, "firm leadership" paraphrases), ~100 evidence quotes
    fixed (incl. hidden \x9d characters), numbers aligned with AKC (Malamute baths every 6–8 weeks).
  - Nutrition 137 → 114 vet-safe tips; raw / grain-free / protein-% / supplement advice gone.
  - Saarloos Wolfhond has no tips (all 4 AKC paragraphs empty). 4 Python + 3 app tests; 44 app tests pass;
    typecheck ok; ML tests OK.
- **Seasonal safety (D-026), in progress.** Owner asked whether general care guides are worth it → seasonal safety
  yes, exercise by size/age no (covered), puppy milestones later. Reading list from the AKC / ASPCA / RSPCA / Humane
  World sitemaps: 95 pages (1 AKC page redirects to a 404 → dropped), 94 cached. `kyd_ml.seasonal` (reuses the
  behavior guide's grounding + aversive rule), `lib/seasonal/` (itemsForDate, Easter/Thanksgiving dates, hemisphere
  shift) + 4 app tests, 5 Python tests. 5 writers drafting S1–S5.
- **Seasonal safety (D-026), done.** 5 writers drafted 544 items (S1 AKC heat/water/outdoors, S2 AKC cold/spring/
  ticks/storms/school, S3 AKC holidays, S4 ASPCA + Humane World, S5 RSPCA); 5 reviewers checked each item against
  its page and removed repeats from lower-numbered files → 402 items (S1 98, S2 116, S3 92, S4 61, S5 35), 16 urgent,
  0 errors. Notable: urgent removed where pages only say "as soon as possible"; RSPCA's "twist the tick off" dropped
  (conflicts with AKC/ASPCA); UK wording made general. `assets/data/seasonal.json` 209 KB. Checked Dec 22 north
  (144 items: antifreeze, frostbite, holidays) vs south (239: summer heat). npm test 48 pass, tsc 0, ML tests OK.
- **System design P0 (D-027), done.** `python -m kyd_ml.publish`: runs every dataset's check + build (refuses on
  failure), writes `ml/dist/content/content/<ds>/<sha12>.json` + `manifest.json` (git commit, dirty flag); unchanged
  runs keep the manifest. Datasets/formats shared with the app in `lib/content/formats.json`. `lib/content/`:
  `manifest.ts` (parse/validate incl. safe URLs, semver, planUpdates), `sha256.ts` (pure TS, matches node:crypto),
  `store.ts` (ContentStore: throttle, ETag/304, download → size + sha256 + JSON check → write → switch, removal,
  corrupt-copy and app-update fallback to bundled). `supabase/migrations/20261222000000_init.sql`: households +
  members, dogs, routine_settings, checklist_days (merge trigger), scans, health_events, reminders, favorites,
  entitlements; RLS; server cursor trigger. Parsed with libpg-query (PG 18) from npm in a temp folder (PyPI blocked).
  Tests: npm 54 pass, tsc 0, ML tests OK (+5 publish, +5 seasonal).
- **Supabase project (P1 start).** Owner created the project (us-east-2). Public URL + publishable key in `.env`
  (committed: public by design; secrets go to `.env.local` / Edge Function secrets) and `lib/config.ts`. No
  Firebase needed for auth (Supabase Auth: email, Apple, Google, email change, deletion via Edge Function); Firebase
  only later for the Android push credential. Next: owner applies the migration in the SQL Editor; RLS test.
- **Schema applied** (owner, SQL Editor). Verified live: tables exist; signed-out reads/inserts get 401
  "permission denied". `supabase/tests/rls_check.mjs` written (25 checks: isolation between households, no
  household hopping, soft delete only, server columns, checklist merge, read-only entitlements). Not run yet: the
  two test users weren't email-confirmed. Owner chose to defer; test must pass before P2 sync goes live.
  Note: Node fetch in the sandbox needs NODE_USE_ENV_PROXY=1.
- **RLS verified live.** First run: 15 failures, all fail-closed ("permission denied" for signed-in users; the
  project doesn't grant table privileges by default). Added `20261222010000_grants.sql` (owner applied). Rerun:
  24/24 pass (household isolation, no joining/adding members, no moving rows between households, soft delete only,
  server-set columns, checklist merge, read-only entitlements, signed-out blocked). `supabase/README.md` added.
- **Domain + hosting (planning).** Owner: will eventually need a domain and hosting. Added "Domain and web pages" to
  SYSTEM_DESIGN.md: one domain on Cloudflare (content subdomain, static site for privacy/support/account deletion,
  SMTP sender for auth emails). AGENTS.md supabase line updated (applied + RLS test).
- **Plans kept for later (owner).** PROGRESS: new "Launch setup checklist" (name/bundle id, developer accounts,
  domain, Cloudflare hosting, web pages, SMTP, sign-in keys, payments ×3, Supabase Pro, Firebase for push). SYSTEM_DESIGN
  §4: payment setup order (store agreements → products → RevenueCat → app paywall + restore → sandbox testing) and
  content on Cloudflare under our domain. Old "Supabase Storage for content" row marked superseded.
- **Stripe question.** Owner suggested Stripe. Recorded: stores require in-app purchase for digital subscriptions; Stripe only as an optional extra web checkout where rules allow (via RevenueCat). Open, verify rules before building.
- **Training class list (owner pasted Colab report.md).** 143 trainable breeds (not ~392 as planned: 40 thin
  breeds < 60 images excluded). Breed facts already cover 142/143 (4 designer crosses via parents); only APBT is a
  draft, so "breed facts at scale" isn't needed for this model. Health/care didn't handle designer crosses: added
  `lib/breed/designers.ts` (`expandDesigners`: split share evenly to parents, merge) used by `mixWatchlist` and
  `mixCareTips` (optional `designers` = BREED_FACTS.designers) + 2 tests. npm 56 pass, tsc 0. PROGRESS row 0a added.
- **Recipe calories.** `recipes fdc` with DEMO_KEY: 7 exact matches (salmon, egg, beets, bell pepper, blackberries, brussels sprouts, cantaloupe), then HTTP 429. Picked 3 from USDA candidates (turkey breast 171496, white rice 169757, oats cooked 173905) and fixed their fdc_query. 21 / 42 done; 21 left (rerun after the hourly limit or with a free FDC_API_KEY).
- **Sync groundwork (P2, no UI).** `lib/sync/rows.ts` (server-shaped rows, kv → rows migration, dog row ↔ profile,
  checklist merge), `lib/sync/engine.ts` (SyncEngine: household create/adopt, drops a blank placeholder dog on a
  second phone; pull with cursor + 10 s overlap; conflicts: checklist union, else newer updated_at wins; push with
  in-flight-edit guard; MemoryStore), `lib/sync/postgrest.ts` (fetch-only client). `tests/sync.test.ts` 6 tests on
  a fake server with the migration's rules. Live test `supabase/tests/sync_live.mts` written; first run stopped at
  sign-in (test user deleted). npm 62 pass, tsc 0. Known gap: the server accepts any upsert (no updated_at check),
  so a phone that pushes without pulling first could overwrite a newer edit; the engine always pulls first.
- **Live sync test passed 8/8**: household created, second phone joins + downloads dog/routine, blank placeholder not uploaded, offline checklist merge, newer dog edit wins on both, nothing left to send.
- **Stale-edit guard** `supabase/migrations/20261223000000_reject_stale.sql` (server keeps the newer row when an
  upload's updated_at is older; returns it so the phone adopts it; checklist days excluded). Parsed OK; owner to
  apply; `sync_live.mts` gained a direct stale-upload check.
- **Breed facts line-by-line review started (D-012).** 8 reviewer agents (R1–R8, 153 provisional files) check every
  fact / health note / fun fact against the cached FCI/RKC/CKC/AKC text, fix or remove, settle `_review_notes`
  conflicts, and log changes in `_review_notes`. They don't remove `_provisional` (owner sign-off).
- **Breed facts line-by-line review done (8 agents, 153 files).** ~150 fixes, ~25 removals, ~75 source conflicts
  settled, plus sourced additions (AKC weights for ~40 breeds, ~60 CKC/RKC health notes). Notable: false fun facts
  removed (Rembrandt/Dürer Schnauzer, 1100s Irish Water Spaniel), FCI *minimum* sizes shown as ranges (Irish
  Wolfhound, OES, Deerhound, Tibetan Mastiff, Caucasian weight), broken auto health notes ("DNA testing services"
  link, cut-off test names), wrong coat colours (Basenji, Staffy, Samoyed, Griffon). check OK, build OK, npm 62 pass.
  Consistency issues found across batches: energy/grooming from RKC bands disagree with AKC 1–5 scores for 59/150
  and 64/152 breeds; size rules differ (FCI tolerance, single per-sex values, mixed sources); lifespan conflicts.
  Proposed rules → owner. `_provisional` kept until owner sign-off.
- **D-028 applied.** Owner chose AKC levels, FCI-range-else-AKC sizes (one source, tolerances included, minimums dropped), AKC lifespan. 76 files' sizes fixed; ~270 level citations moved to AKC (~60 value changes); AKC parser no longer reads '& up' / one-sex / per-variety text as ranges; autofill prefers AKC levels. check/build OK, npm 62 pass, ML tests OK. Waiting on owner sign-off to clear `_provisional`.
- **Owner sign-off: breed facts.** `_provisional` removed from 153 files (reviewed_by: owner sign-off after the agent
  review, reviewed_on 2026-12-23); flagged items kept as a tracked list in PROGRESS "Known issues". Stale-edit
  migration applied by owner; live sync test 9/9 (incl. server refusing a stale edit).
## 2026-12-23 (later): tiers, recipe calories, login + email plan, recipe illustrations
- **D-029: free vs premium + daily drip.** Owner chose: health condition names free (plan/tests/reminders premium),
  1 free scan per day, do & don't fully free, saving cards to own lists/notes premium only. Added
  `lib/premium/plan.ts` (feature→access table, `NEVER_PAYWALLED`, `canSave`, `scansLeftToday`) and
  `lib/daily/daily.ts` (`itemForDay`, `tipForDay`, `breedFunFactForDay` weighted by breed mix), `tests/premium.test.ts`
  (7 tests). PROGRESS premium table updated. tsc 0, npm 69 pass.
- **Recipe calories done: 42 / 42 ingredients** from USDA FoodData Central (owner's free key in git-ignored
  `.env.local`; `recipes fdc` now reads it). Fixed the search for names with `%`, `/`, parentheses (API returns 400);
  a 400 skips one item instead of stopping. Shrimp uses SR Legacy 171971 (the only plain cooked entry). `recipes check`:
  405 drafts, the only remaining error is the missing image (D-016). ML tests OK.
- **D-030 planned: login + email.** Owner asked for own accounts + Gmail login, welcome email and support contact.
  Recorded: email + password, Google, Apple (iOS rule); account screens list; email plan (no-reply@ via custom SMTP
  + welcome Edge Function, support@/privacy@ via Cloudflare Email Routing, in-app support form, SPF/DKIM/DMARC).
  SYSTEM_DESIGN §2 + new "Email" section, 8 launch-checklist rows. Plan only, nothing built.
- **D-031: recipe illustrations.** Cute AI illustrations in our own style (not photo-real; no artist/studio names).
  `ml/recipes/image_style.json` (styles A storybook / B kawaii sticker / C cozy painted, shared rules, 10 pilot
  recipes), `python -m kyd_ml.recipes prompts`, `ml/recipes/pilot_prompts.md` (30 prompts). Validator: an
  `ai_illustration` needs `generator`, `terms_url`, `generated_on`; TS `RecipeImage` has the fields. Raw images go to
  git-ignored `ml/recipes/images_raw/`. Google Flow commercial terms unclear → owner checks before shipping.
- **Style A chosen** for recipe illustrations. `image_style.json` `chosen: A` (prompts command default); `ml/recipes/prompts_style_A.md` = all 405 prompts in 8 batches; raw files `images_raw/<id>.png`. ML tests OK.
- **D-032 planned: "What dog would you be?" quiz** instead of a face scan (biometric-law risk, cloud cost, model only knows dogs). ~6 questions → breed via existing trait levels, style A illustration, shareable, free. PROGRESS row added. Plan only.
## 2026-12-24: "What dog would you be?" quiz data
- **Quiz data + logic (D-032).** `lib/quiz/quiz.json` (6 questions, 52 result breeds chosen from 71 popular ones,
  one per distinct energy/trainability/barking/grooming/shedding/size profile), `lib/quiz/dogQuiz.ts` (`matchQuiz`,
  `breedProfile`, `sizeClass`), `tests/quiz.test.ts` (6 tests; all 729 answer sets, every breed reachable, wording
  check). `ml/kyd_ml/quiz_images.py` → `ml/quiz/prompts_style_A.md` (52 breed prompts, style A + `dog_rules` in
  image_style.json), `ml/tests/test_quiz_images.py`; `ml/quiz/images_raw/` git-ignored. tsc 0, npm 75 pass, ML OK.
- **Where things stand (end of 2026-12-24).** Waiting on the owner: Colab training (Step 1 → Step 3, then paste the
  eval report before `install_model`); recipe images (405, `ml/recipes/prompts_style_A.md`) and quiz breed images
  (52, `ml/quiz/prompts_style_A.md`) being generated in Google Flow; Flow commercial-use terms link; commit + push
  this work. Next for the agent: image processing (raw PNG → web images + `image` records) once images arrive;
  then premium logic (care plan, check-up schedule) or the SQLite local store (P2).
- **Model v1 installed.** Colab training finished: 141 classes, top-1 0.850, top-3 0.964 (3,027 test images; best
  checkpoint fine-tune epoch 8). Report saved to `docs/model_evals/2026-12-24_141_classes.md` (and `ml/export/`).
  `install_model` copied the tflite (12.2 MB, input 260) + labels into `assets/models/` and regenerated
  `lib/breed/customModel.ts`. Coverage: facts 140/141, health/care 139/141 (APBT; toy_terrier no AKC page), quiz
  pool all in the model. tsc 0, npm 75 pass. On-device check pending (needs a dev build).
- **Breed catalog (D-033).** Owner found the manual picker missing many breeds (it listed only the model's 141).
  New `kyd_ml.breed_catalog`: merges the cached AKC/RKC/CKC/FCI lists (601 raw names → 416 breeds) via taxonomy
  aliases, club matchers, a spelling key and reviewed rules in `ml/breed_catalog/merge.json` (~130 other-name and
  variety rules; FCI English names taken from page URLs). Akita naming made explicit; 6 designer crosses added to the
  taxonomy (17 total). App: `lib/breed/breedCatalog.ts` + `catalogData.ts`, `allBreeds()` and the picker search use
  it. Health/care builds map non-taxonomy AKC breeds through the catalog: 296 breeds (was 152). Tests: 4 TS + 3 ML.
  tsc 0, npm 79 pass, ML OK, publish dry run OK (9 datasets).
- **Facts for new catalog breeds: sources + drafts + Phase A writing started.** fact tools now include catalog breeds
  (`known_breeds()` reads the catalog; `add_catalog_pages` takes club pages from it). Fetched AKC/FCI/RKC/CKC pages
  for 244 breeds (owner allowed fci.be, royalkennelclub.com, ckc.ca); autofill made 244 drafts (1,693 values:
  origin 211, bred_for 216, height 206, weight 138, levels ~145–155, lifespan 133); 3 misparsed heights removed
  (Barbado da Terceira, Presa Canario, Swedish Lapphund). Sources per breed: 1 → 105, 2 → 56, 3 → 31, 4 → 51.
  Phase A (144 AKC-listed breeds): 6 writer agents (24 each) writing temperament, coat, fun facts under D-028 rules;
  files stay draft. Phase B (100 FCI-only breeds) after.
- **Phase A writing done; review started.** 6 writers finished 144 breeds: 1,113 fun facts (5–9 per breed), many
  autofill sizes corrected per D-028 (FCI tolerances added, min-only / per-variety sizes removed), conflicts logged in
  `_review_notes`. `breed_facts check` passes. Found: `check` does **not** flag 8+ word copies; a separate n-gram scan
  over all cached sources found 21 prose hits (plus allowed test-name lists). 6 reviewer agents now check each file
  line by line against sources and fix the copies; owner items are marked `OWNER:` in `_review_notes`.
- **Phase A review done.** 6 reviewers: 144 files checked, ~111 items fixed, ~10 removed, ~25 conflicts settled
  (e.g. Small Munsterlander RKC origin removed (FCI wins), Calupoh temple, Dogue "butcher's dog", Presa mask colours,
  Tibetan Spaniel merle, Cesky FCI colours). No size/level numbers were wrong except the cases below.
- **Copy check now enforced in `breed_facts check` (D-034)** + test. It also caught 15 copied phrases in older
  verified files (Pug motto, Cairn "best little pal", Kelpie name story, ...) and 1 draft value; all reworded.
- **Size details settled (D-034):** FCI ideal-only sizes → AKC (Icelandic Sheepdog, Lancashire, Manchester, Parson
  Russell, Wetterhoun); AKC unitless numbers = in/lb (Mountain Cur height, Kai Ken weight added); FCI "+ 3 cm" with
  an underline = ±3 (Kai 42–53, Kishu 46–55, Shikoku 46–55 cm). Phase A files stay `draft` until owner sign-off.
- **Owner signed off Phase A** → 144 files `verified` (reviewed_by owner, 2026-12-24), `breed_facts build`:
  297 / 416 catalog breeds have facts (was 153); `assets/data/breed_facts.json` 791 KB. tsc OK, npm test 79/79,
  ML tests OK. Next: Phase B (100 FCI-only breeds, `$TMPDIR/ids_rest.txt`).
- **Phase B started (owner: "yes").** 100 FCI-only breeds (87 have only the FCI standard; majorca_shepherd has no
  source). 4 writer agents × 25. Brief: FCI-only rules (no levels without RKC, no lifespan, FCI sizes per
  D-028/D-034, 2–6 fun facts from the FCI history section, "+ N" tolerances flagged for an owner check).
- **Phase B writing done; review started.** 4 writers: 99 breeds written (majorca_shepherd has no source), 402 fun
  facts (0–2 for ~10 breeds whose FCI standard has no history section); no levels unless RKC, no lifespan.
  `check` clean. Writer size questions settled as D-034 details (stated ranges count even if "ideal"/"average";
  unsigned tolerances both ways; fault limits aren't tolerances; per-variety sizes out). 4 reviewer agents running.
- **Phase B review done.** 99 files checked: ~38 fixes (coat colours vs FCI, overstated fun facts, Hungarian
  Greyhound height restored from its "ideal" ranges, Valencian Terrier ±1 cm), 3 dull fun facts removed, all
  writer `OWNER:` questions settled by the D-034 rules. Copy check now also reads the full FCI standard PDF (text cached
  as `std_N.txt` next to it) and exempts colour-word lists; + test. `check` clean, ML tests OK.
- **Owner signed off Phase B** → 99 files `verified`, built: **396 / 416 catalog breeds have facts**; still draft:
  american_pit_bull_terrier (UKC by hand), patterdale_terrier, majorca_shepherd (no trusted source). breed_facts.json
  907 KB. tsc OK, npm test 79/79, ML tests OK.
- **Owner signed off the catalog merge rules** (`ml/breed_catalog/merge.json`): Griffons one breed, Akita names as is,
  varieties folded, all 128 same-breed rules + 24 names + 1 distinct pair approved. Recorded in DECISIONS (D-033 follow-up).
- **Fix: catalog build no longer reads breed-facts files.** After Phase A/B, the 244 new facts files fed their ids
  back into `base_breeds()` with names made from the id ("Collie Smooth"), which broke club-name matching (duplicate
  Smooth Collie / Cirneco). Those ids all come from the catalog itself, so the input was dropped; rebuilt catalog is
  byte-for-byte the same 416 breeds. Checks: catalog OK, facts OK, ML tests OK, tsc OK, npm test 79/79.
- **Photo source check (Openverse).** Its terms (docs.openverse.org/terms_of_service.html, via summary): no scraping
  of the catalog, no getting around rate limits, apps must say "made using Openverse, not endorsed", and Openverse does
  not verify licences. Not a good fit for bulk training data → proposed Wikimedia Commons directly instead (per-file
  licences; we already have `kyd_ml.fetch_wikimedia`), extended to the 416 catalog breeds. Awaiting owner go-ahead.
- **Owner Q: thin breeds + other datasets.** Breeds under 60 training photos are dropped (`--min-per-breed 60`):
  why Coton etc. are missing. Searched for other datasets: Oxford-IIIT Pet (CC BY-SA 4.0, commercial OK, image
  copyright stays with owners), Open Images V7 (images CC BY 2.0 per Google, licences unverified; breed labels
  still to check), Kaggle Dog Breed Identification (labelled CC BY 4.0 but it is ImageNet/Stanford photos: same
  problem), AtharvaTaras FCI set (CC BY 4.0 collection, image sources unstated). Plan unchanged: Wikimedia Commons
  first, Open Images second (to check), opt-in user photos long term.
- **D-035: train every breed with photos.** Owner: wants the most precise model and no breeds ignored. Done:
  `Taxonomy(catalog=True)` (416 breeds + club names, used by fetch_wikimedia + build_manifest; default unchanged so the
  catalog build can't loop), floor 60 → 15 train photos (`train.py`, `build_manifest.py`, notebook Step 2), labels get
  `train_images` + `limited`, eval report splits well-covered vs limited accuracy, Commons licence filter now rejects
  NC/ND (it accepted "CC BY-NC"). Tests +2 (96 OK).
- **Owner chose max precision for model v2 (D-035).** Built: `kyd_ml/teacher.py` (DINOv2-large embeddings in resumable
  chunks + class-balanced linear head → `export/teacher_probs.npz` + `teacher_report.md`), `train.py`: `--backbone s`
  (EfficientNetV2-S, 300 px, batch 32, 24 ft epochs), `--teacher` (soft targets ½ label + ½ teacher @ T=2), label
  smoothing 0.1 otherwise, zoom −0.35, `--prepare-only` (classes + dog gate → `export/classes.json`), and a saved run
  with different settings (e.g. v1 B0) is archived to `export/archive_*` instead of resumed. Notebook: new Step 2b
  (teacher), Step 3/4 flags. `pack_colab` now ships `assets/data/breed_catalog.json` (needed by the photo pipeline).
  App: labels `limited` → `BreedInfo.limited`; `toShares` names a limited breed only at ≥ 25% (+ test).
  Smoke test locally (2 breeds, B0, fake teacher): prepare → distill → eval report with limited split → TFLite export
  OK; archive-on-change OK; v1 `ml/export` restored afterwards. Tests: ML OK (+3 teacher), npm 80/80, tsc OK.
  Colab bundle rebuilt: `ml/dist/KnowYourDog-colab.json` (27 files).
- **V2-S smoke test (storage.googleapis.com allowed).** Found + fixed: an old-script `export/best.keras` (v1 B0) was
  imported into the new V2-S model and crashed; `import_old_checkpoint` now skips a checkpoint with a different
  architecture. Then: V2-S + teacher targets → train, eval (limited split), TFLite export OK; **V2-S TFLite = 40.5 MB**
  (float16). v1 `ml/export` restored; Colab bundle rebuilt; ML tests OK.
- **Fix: dog-gate cache dropped new photos.** `train --clean` reused `data/dog_gate.csv` and inner-joined it, so every
  photo added after the first run (e.g. the new Wikimedia fill) was silently removed. Now only uncached photos are
  checked and appended (tested: 15 cached + 6 new → 21 kept). Owner question "delete Drive files first?": no; keep
  raw downloads (reused), the dog-gate cache and the v1 export (auto-archived); just replace the code bundle and run
  Step 2 with REDO = True. Colab bundle rebuilt.

## 2026-12-25
- **Planned (owner): health check-up guide by age + automatic age.** Added to the PROGRESS roadmap (priority 3, next
  to the breed health watchlist): check-ups/tests recommended per life stage, common age-related signs to watch and
  when to see the vet, merged with breed tests; age already auto-advances from the stored birth date, so the work is
  year-change events (birthday, new life stage) that refresh the plan / remind. Not built yet; design not ready.

- Fix: the notebook's Step 2 cell still passed `--min-per-breed 60` to `build_manifest` (missed in the D-035 edit). Changed both calls to 15. This only changed the report's "trainable" labels; the manifest keeps every image and `train.py` picks classes with its own `--min-per-breed` (default 15), so a Step 2 already run with 60 doesn't need re-running. The "need 200" in the Wikimedia log is the fill target (`--target 200`), not a minimum.
- Fix: Wikimedia fill resume (`fetch_wikimedia.py`). (1) It counted its own earlier downloads twice: `taxonomy.json` counts already include Wikimedia, and the photos on disk were subtracted again. It now counts other sources from `manifest.csv` (`other_source_counts`) and Wikimedia from disk. (2) Earlier downloads used up slots in `infos[:need]`; it now counts only new downloads. (3) It writes the licence `.json` first and the photo via a `.part` rename, so a stop never leaves a photo without its licence. Test added; ML tests 100 OK. Resume = Step 1, then Step 2 with REDO = True: downloads, extraction and clones skip what is already on Drive.
- Recipe images (style A, Google Flow): owner added 404 of 405 to `ml/recipes/images_raw/` with Flow's own file names. Matched to recipe ids by word overlap with each title and `image_prompt` (optimal one-to-one assignment), then checked the ~110 uncertain or generic-named ones by eye on contact sheets. Renamed to `<recipe_id>.jpg`; the original names are kept in `images_raw/_original_names.json`. Missing: `apple_carrot_oatmeal_topper`. Redo: `frozen_watermelon_blueberry_cubes` (shows blackberries, not blueberries). Two have an odd picture-in-a-frame border (`plain_chicken_shreds`, `sweet_potato_mash_topper`). Full per-image safety review still to do.
- Recipe images: owner added the missing `apple_carrot_oatmeal_topper` and a redone `frozen_watermelon_blueberry_cubes` (now shows blueberries); both checked by eye and renamed. Old blackberry version moved to `images_raw/_replaced/`. Images now cover all 405 recipes.
- Recipe images: owner added the missing `apple_carrot_oatmeal_topper` and a redone `frozen_watermelon_blueberry_cubes` (now shows blueberries; the owner had already deleted the blackberry version). Both checked by eye and renamed. Images now cover all 405 recipes.

## 2026-12-27
- Colab Step 2 disconnected during "Build dataset manifest": it re-reads and hashes every photo (~40k) from Google Drive and started from zero each time. Added `HashCache` to `build_manifest.py`: md5 / size / phash per file saved to `data/hash_cache.csv` as it goes (keyed by path + size + mtime; a line cut off by a disconnect is skipped), so a re-run only reads photos it hasn't seen, and the second build after the Wikimedia fill is fast. Prints progress every 2,000 photos. Same keep/drop rules as before. Test added; ML tests 101 OK. The log also showed the Wikimedia fill was already mostly done (10,130 photos kept).
- Taxonomy (before v2 Step 2 finishes): FCI photo-set folder `italian_segugio` now joins the catalog breed `segugio_italiano` (`CATALOG_ALIASES`) instead of becoming a separate class; `corgi` (Pembroke or Cardigan?) and `pinscher` (which pinscher?) are dropped (SKIP) rather than trained as made-up classes. Indian breeds from the FCI set (rajapalayam, indian_pariah, mudhol_hound, chippiparai, kombai, indian_spitz) aren't in the catalog; they stay auto classes for now (owner decision pending). Tests 102 OK. Needs a push before Colab Step 2 continues.
- Quiz images (owner: "all the dog colors look similar"): the prompts passed the coat fact cut at 160 characters, so colours were often missing or listed as several options, and the warm style pulled every dog to tan. Added `ml/quiz/colors.json`: one breed-standard colour per result breed (AKC/FCI; matches each coat fact where it lists colours), varied across the 52 (black, white, red, merle, brindle, grey, parti-colours). `quiz_images.py` now states that colour ("don't tint it tan or cream") and keeps only the coat texture. Regenerated `ml/quiz/prompts_style_A.md`. Tests OK.
- Food Guide image prompts (owner asked): `ml/food/image_prompts.json` = one hand-written, literal description per food (all 104 in `lib/data/foods.ts`), drawn so each is unmistakable (grapes on the stem with raisins, blueberries with their crown, safe foods in the safe form the item names). `python -m kyd_ml.food_images` writes `ml/food/prompts_style_A.md` (style A + description + rules: true colours, no people/dogs/text/labels/extra foods). Save as `ml/food/images_raw/<id>.png` (git-ignored). Test checks every food has a prompt and a unique id.
- Food Guide images: owner added all 104 (Google Flow). Matched to food ids by name (optimal one-to-one) and checked all 104 by eye on contact sheets; renamed to `ml/food/images_raw/<id>.jpg` (original names in `_original_names.json`). All recognisable; grapes vs blueberries clearly different. Redo: `alcohol` (grapes, bread and other foods drawn next to the glasses). Cosmetic: 7 have a picture-in-a-frame border (blueberries, cooked_eggs, fish, garlic, pistachios, raw_yeast_dough, walnuts).
- Food images: `alcohol` came out twice with fruit and snacks beside the glasses (Flow pairs wine with grapes). Rewrote its description to list only the two glasses and name what must not appear (plate, fruit, grapes, bread, cheese, snacks, bottles); regenerated `ml/food/prompts_style_A.md`.
- Food images: new `alcohol` checked: only a glass of red wine and a glass of beer, nothing else. All 104 food images done.

## 2026-12-29
- Owner: recipe images were made 2026-12-25 on the free Google Flow plan; keep images out of the app; a recipe card every 3 days or weekly; Indian breeds (already in the running v2 training as auto classes) stay. Recorded as D-036.
- New `ml/kyd_ml/content_images.py`: originals → 640 px WebP named by hash in `ml/dist/content/images/<set>/` (git-ignored). Recipes 405 → 12.2 MB (avg 30 KB); food 104 → 2.4 MB. `--records` wrote the `image` record into all 405 recipe files (`generated_on` from file dates: all 2026-12-25). `recipes check`: 0 errors; all 405 still drafts waiting for review.
- App: `imageUri` (recipe image url + content base URL) and `recipeForPeriod`/`itemForPeriod` (same recipe for a 3-day period, by life stage). Tests: ML 107 OK, app 82 pass, typecheck clean.
- Noted for the owner: `ml/kyd_ml/taxonomy.py` (corgi/pinscher dropped, Italian segugio alias) wasn't in the 12-27 push, so the current v2 run doesn't have it; small, applies at the next training.
- Owner signed off all 405 recipes ("reviewed by me, should be good"): `status: verified`, `reviewed_by` = owner sign-off after the automated safety checks (D-019) and image review (D-031), `reviewed_on` 2026-12-29. `recipes check`: 405 verified, 0 errors; built `assets/data/recipes.json` (405, 865 KB). App tests 82 pass. The vet review before launch stays open.
- Owner: no vet review needed (trusted sources); say instead that dogs differ and can be allergic. Added `RECIPE_NOTE` in `lib/recipes/recipes.ts` (+ test).
- Phone database + data layer + premium checks (D-037): `lib/db/sqliteStore.ts` (expo-sqlite, rows + meta, versioned schema, implements the sync `LocalStore`), `lib/db/userData.ts` (dogs, routine, checklist, scans, saved cards, health log, plan; one-time copy of `kyd.v1.*`), `lib/db/hooks.ts` (useDog/useDogs/useRoutine/useDayLog/useTier/useGate), `lib/premium/gate.ts` (`gate()`, `PremiumRequired`). Sync rows gained ScanRow/FavoriteRow/HealthEventRow; favorites + health_events added to SYNC_TABLES (server tables + RLS already exist). Access `weekly` → `featured`. Today/Dog/Food/Scan screens switched to the hooks; Scan saves each result. `tests/userData.test.ts` runs the real SQL on Node's built-in SQLite (`tests/node-sqlite.d.ts` types it, since @types/node is 20). Typecheck clean, app tests 91 pass, iOS bundle exports. Not yet run on a device.
- Owner checked the phone database on a phone (Expo Go): old dog photo/data carried over, edits save, survive a restart, scan works. Owner asked why Scan shows a crop step: intentional (model reads a square; keeps the dog in frame). Added its own PROGRESS row: automatic dog crop with an on-device detector after model v2, then remove the manual crop.
- Owner asked whether training must run again: the detector alone doesn't need it, but Stanford Dogs (non-commercial) must come out before a paid launch, so one final run bundles that + dog-cropped photos + the taxonomy fix. Added a PROGRESS row. Next: Open Images check.
- Open Images V7 check (Stanford Dogs replacement): matched catalog breeds to Open Images classes through the taxonomy (325 breeds, 328 classes; 9 ambiguous classes left out: Cardigan, Cavalier, Chin, Husky, Schnauzer, Pit bull, Bulldog, Fox terrier, Russell terrier). Human-verified positive labels: 37,692 photos, 13,337 with more than one breed label (dropped), 24,355 with one breed. Breeds with 15+ photos: 239 (94 of the 118 Stanford/ImageNet breeds); 60+: 48 (33/118); 200+: 23 (19/118). Top: golden 2.7k, pug 1.5k, labrador 1.1k. Weak or missing Stanford breeds: Malinois, Old English sheepdog, wire fox terrier (0), treeing walker 2, curly-coated 5, Kerry blue 7, komondor 7, and ~17 more under 15. Licence: annotations CC BY 4.0; images are *listed* as CC BY 2.0 but Google gives no warranty, so each photo needs its licence, author and original URL from the image-info file (credit kept in the manifest; photos since deleted from Flickr skipped). Verdict: a good commercial-use addition, not a full Stanford replacement by itself; the gap breeds need Wikimedia/other sources. Names to check by eye first: Pointer, Collie, Brittany, Newfoundland, Chinook, Boxer, Maltese, Papillon. Counts are in scratch only (not in the repo).
- v2 still in Colab Step 2 (manifest not final yet), so the taxonomy fix can go into v2 after all: rebuilt `ml/dist/KnowYourDog-colab.json` (29 files) for the owner to upload before resuming Step 2. If Step 2 says manifest already on Drive and skips, set REDO = True (downloads are skipped when present, the Wikimedia fill resumes, the hash cache makes the manifest rebuild fast).
- Owner can't upload the new bundle, so gave a one-time Colab cell that patches `taxonomy.py` inside the bundle already on Drive (rewrites the file + checksum; safe to run twice). Tested on a copy of the old bundle: result matches the pushed `taxonomy.py`.
- Correction: owner's Drive has no code bundle, so Colab Step 1 clones from GitHub; the push already carries the taxonomy fix. Patch cell not needed.
- Owner: too many changes delay training. v2 is frozen: no more changes to it; Step 2 resumes as it is (REDO only if Step 2 skips because a manifest exists). Everything new goes to the final pre-launch run.
- Breed facts for v2: checked the real state (PROGRESS row 0b was stale): 396/416 catalog breeds already verified; v1 model coverage 140/141. Gaps: 3 drafts without an English trusted page, 7 FCI-only hounds without fun facts, Indian auto classes, and health/care tips for the 103 non-AKC breeds. Updated row 0b.
- Majorca Shepherd facts written from the official Spanish FCI standard No. 321 (no English version): origin, use, height 62-73 cm, weight 25-50 kg (disqualification limits), coat, temperament, 4 fun facts. Left as draft for owner sign-off.
- Care tips for breeds without an AKC page: `breed_care.py` now also reads `ml/breed_care/tips_other/*.json`, checking evidence against the Royal / Canadian Kennel Club text cached in each breed's facts file. Wrote tips for 13 breeds (RKC exercise/grooming levels; CKC paragraphs for Braque Français, Greenland Dog, Smooth Collie). `breed_care.json`: 310 breeds, 2,020 tips; entries credit the club page (`also` when two clubs). App test now allows RKC/CKC urls. Health: those club pages name no conditions except Smooth Collie (CKC: Collie Eye Anomaly, MDR1), not added yet. Tests: ML 109 OK, app 91 pass, typecheck clean.
- Owner: "as you recommend". Majorca Shepherd signed off (facts 397/416 verified). Health: `breed_health.py` reads `ml/breed_health/conditions_other/*.json` (RKC/CKC text, same evidence check); Smooth Collie gets Collie eye anomaly + MDR1 from its CKC page (298 breeds with health data). Trusted list unchanged: Indian breeds 'more info coming soon', Pit Bull / Patterdale stay drafts. Recorded as D-038. Tests: ML 111 OK, app 91 pass, typecheck clean.
- Food Guide images linked (owner: do it now, domain later): `content_images build --set food --records` writes `assets/data/food_images.json` (104 food names -> `content/images/food/<id>.<sha12>.webp` + AI-illustration credit). App: `CONTENT_BASE_URL` in `lib/config.ts` (`EXPO_PUBLIC_CONTENT_BASE_URL`, empty until the domain exists), `lib/data/foodImages.ts` (`foodImageUri`), Food Guide rows show a small picture once the base URL is set (nothing shows before). Tests: app 93 pass, ML 112 OK, typecheck clean. To show images: buy domain -> host `ml/dist/content/` -> set the env value.
- Quiz images: owner generated the 52 result illustrations and dropped them in `ml/quiz/images_raw/` with Flow names; renamed to `<breed_id>.jpg` by a checked mapping (52/52, one per pool breed), reviewed on contact sheets (all look like their breed in the prompt colour; no text). Added a `quiz` set to `content_images` (`--records` writes `assets/data/quiz_images.json`, keyed by breed id), `lib/quiz/quizImages.ts` + tests. Typecheck clean, app tests 95 pass, ML tests 113 OK. App name discussed (not decided): Dogsplained (.app free) or Sniff & Tell (.app free); all .com taken, headtilt.app registered 2026-11.
- Colab v2 Step 2 finished (owner, 2026-12-30): manifest rebuilt after the Wikimedia fill: 36,807 images, 283 trainable classes (v1: 141). Colab GPU quota paused the session; next: Step 1 → 2b (teacher) → 3 (train), Step 2 not re-run.
- Docs check (owner: is everything kept?): SYSTEM_DESIGN image section updated to D-036 (content/images/<set>/<id>.<sha12>.webp, sets recipes/food/quiz, EXPO_PUBLIC_CONTENT_BASE_URL); PROGRESS top lines (stale "push taxonomy.py" removed, owner/agent next), app-name shortlist recorded in the launch table.
- UI phase started (owner: warm, easy to look at): made a sample page with three looks (A Picture book, B Sunny blocks, C Quiet home), each on Today / Scan result / Food guide, using our own quiz + food pictures. Waiting for the owner's pick; no app code changed.
- Theme agreed with the owner and recorded as D-039 (A + C tones, B dropped); one line added to AGENTS.md. Next: combined A + C sample with evening mode.
- Combined theme sample made (D-039): four screens in light and dark, hand-lettered or plain titles. "Evening mode" is now called dark theme in the docs. Waiting for the owner to approve colours + lettering.
- Theme sample: plum replaced by honey (next-up card) + cocoa brown (buttons) at the owner's request; hand-lettered titles kept; colour values recorded in D-039. Waiting for the final OK on the colours.
- Owner idea: explain what dog behaviours mean (licking, hugging, ...). Recorded as PROGRESS row 2d (planned); existing do & don't + fact data covers parts of it.
- D-040: content categories are independent, each with its own UI (owner). Dog behaviours: target about 120, `kyd_ml.dog_signals` checker + README + 5 tests, reading list about 195 pages.
- D-040 placements approved by the owner (do & don'ts beside training, plants with food safety, seasonal on Today). 195 behaviour pages cached; 4 writer agents started on about 125 behaviour cards (items/W1-W4.json).
- Dog behaviour cards: 4 writers delivered 191 drafts; all read against their quotes. 5 cut (4 duplicates, 1 speculative source), 6 reworded (one safety line for stares + bared teeth, pain note on growling, the conflicting yawn study added, invented tip removed). 186 left, check 0 errors, ML tests OK. Review page for the owner made. Still drafts: waiting for sign-off.
- Owner signed off the 186 behaviour cards, made them free (D-041) and approved the honey + cocoa colours; UI work waits. Cards marked verified, built to `dog_signals.json`, added `lib/signals/` + 4 tests, formats.json and plan entries. App tests 99 pass, ML 118 OK, typecheck clean. Open: review how much is free overall.
