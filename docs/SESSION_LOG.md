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
