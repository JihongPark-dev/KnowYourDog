# AGENTS.md: Know Your Dog

Start here. This file is the entry point for any AI agent (or new teammate) working on this repo.

## Read before you start
1. **This file**: product context, rules, commands.
2. [`docs/PROGRESS.md`](docs/PROGRESS.md): what's done, what's next. **Update it when you finish work.**
3. [`docs/DECISIONS.md`](docs/DECISIONS.md): why things are the way they are. **Don't re-open a decision without a new reason; add a new entry instead.**
4. [`docs/SESSION_LOG.md`](docs/SESSION_LOG.md): chronological history of work sessions. **Append an entry at the end of every session.**
5. [`docs/BREED_MODEL.md`](docs/BREED_MODEL.md): breed-scan ML design, dataset policy, retraining plan.
6. [`docs/SYSTEM_DESIGN.md`](docs/SYSTEM_DESIGN.md): backend, accounts/sync, content delivery (D-022).

## Product in one paragraph
"Know Your Dog" (working name) is a cross-platform (iOS + Android) dog-care app built with React Native / Expo.
It has a daily care checklist (meals, walks, play), nutrition info (calorie estimate) and a food safety guide
(okay / caution / don't feed). The signature feature is the **Breed Scan**: take or upload a photo and see a
donut chart of which breeds the dog resembles, with percentages and breed descriptions. The goal is an
"oh, I didn't know that!" moment, especially for **mixed-breed dogs**.

## Non-negotiable product rules
- **Inform, don't quiz.** The scan never asks the user "is this correct?". Results are presented as insight.
- **Honest wording.** Photo results = *visual resemblance*, not genetic ancestry. Keep the disclaimer on the
  result screen; never claim DNA-level accuracy (consumer-protection risk in the US and EU).
- **On-device first.** Inference runs on the phone (TFLite); no per-scan cloud cost. Data is stored locally first
  (expo-sqlite). A Supabase backend for optional accounts/sync and over-the-air content is planned (D-022,
  [`docs/SYSTEM_DESIGN.md`](docs/SYSTEM_DESIGN.md)); the app must keep working as a guest and offline.
- **Dataset and model origin policy:** any source is allowed **except datasets from China** (e.g. Tsinghua Dogs).
  Track each image's source and license in the dataset manifest. See docs/DECISIONS.md D-008 (supersedes D-004/D-007).
- **User data for training** is opt-in only, never default-on. Strip EXIF/GPS before upload.
- Food and nutrition content is general guidance. Keep the "ask your vet" and poison-control notes.
- **Monetization (D-009):** freemium subscription. Never paywall safety info (food safety guide,
  poison control) or the scan disclaimer. Premium features stay on-device (no backend).

## Tech stack
- Expo SDK **58**, React Native 0.88, React 19, TypeScript, Expo Router (file-based routes in `app/`).
- **Node ≥ 22.13** is required (`.tool-versions` pins 22.23.5 for asdf). Node 20 fails with
  `styleText is not a function`.
- On-device ML: `react-native-fast-tflite` (Nitro modules) + `expo-image-manipulator` + `jpeg-js`.
- Charts: `react-native-svg` (custom donut in `components/DonutChart.tsx`).
- Storage: expo-sqlite database `kyd.db` via the data layer in `lib/db/` (hooks in `lib/db/hooks.ts`, D-037).
- **Native modules mean Expo Go is not enough** for the real model: use a dev build
  (`npx expo run:ios|android` or `eas build --profile development`). In Expo Go and on web, the scan
  automatically falls back to a clearly-labeled **demo classifier**.

## Repo map
```
app/                    Expo Router screens
  (tabs)/index.tsx      Today: dog card (→ profile) + daily checklist + routine settings
  dog.tsx               My dog profile: photo, name, breed (from scan or picked), age, weight, sex, neutered
  (tabs)/scan.tsx       Breed Scan: picker → classifier → donut + breed cards
  (tabs)/food.tsx       Food Guide: calorie estimate + food safety search
components/             UI (ui.tsx primitives, DonutChart.tsx, Themed.tsx)
constants/Colors.ts     Theme tokens (light/dark) + ChartPalette
lib/breed/              Breed engine: ImageNet gate + optional fine-tuned model (customModel.ts, generated), demo, postprocess, profiles
lib/data/               Static content (foods.ts, nutrition.ts)
lib/breed/breedCatalog.ts Breed catalog + search (D-033): data = assets/data/breed_catalog.json, generated from the AKC/RKC/CKC/FCI
                        lists by `python -m kyd_ml.breed_catalog build` (never hand-edit; merge rules in ml/breed_catalog/merge.json)
lib/breed/facts.ts      Breed facts lookup + mix traits (D-011); data = assets/data/breed_facts.json, generated
                        from ml/breed_facts/breeds/*.json by `python -m kyd_ml.breed_facts build` (never hand-edit);
                        drafts are auto-filled by `python -m kyd_ml.fact_sources autofill` (see ml/breed_facts/README.md)
lib/recipes/             Recipe model + portion rule (D-019); data = assets/data/recipes.json, generated from
                        ml/recipes/ by `python -m kyd_ml.recipes build` (never hand-edit; see ml/recipes/README.md)
lib/facts/               Daily dog fact picker (D-020); data = assets/data/dog_facts.json, generated from
                        ml/dog_facts/ by `python -m kyd_ml.dog_facts build` (never hand-edit; see ml/dog_facts/README.md)
lib/behavior/             Do & don't + training tips (D-021); data = assets/data/behavior_guide.json, generated from
                        ml/behavior_guide/ by `python -m kyd_ml.behavior_guide build` (never hand-edit; see its README)
lib/plants/              Plant safety for dogs (D-023); data = assets/data/plants.json, generated from the ASPCA list by
                        `python -m kyd_ml.plants build` (never hand-edit; see ml/plants/README.md)
lib/health/              Breed health watchlist + recommended tests (D-024); data = assets/data/breed_health.json, generated
                        from AKC breed pages by `python -m kyd_ml.breed_health build` (never hand-edit; see ml/breed_health/README.md)
lib/care/                Breed care tips (D-025); data = assets/data/breed_care.json, generated from AKC breed pages (RKC/CKC for 13 non-AKC breeds) by
                        `python -m kyd_ml.breed_care build` (never hand-edit; see ml/breed_care/README.md)
lib/seasonal/            Seasonal safety (D-026); data = assets/data/seasonal.json, generated from ml/seasonal/ by
                        `python -m kyd_ml.seasonal build` (never hand-edit; see ml/seasonal/README.md)
lib/premium/plan.ts      Free vs premium table (D-029): what each tier gets; safety is never paywalled (tested)
lib/daily/               Daily-drip pickers (D-029): one item per local day per stream (tips, breed fun facts, ...)
lib/quiz/                "What dog would you be?" quiz (D-032): quiz.json (hand-written questions + 52 result breeds),
                        dogQuiz.ts matcher on breed_facts trait levels; result art prompts by `python -m kyd_ml.quiz_images`
lib/content/             Over-the-air content (D-022/D-027): manifest checks, ContentStore (download, sha256, bundled
                        fallback); datasets + formats in lib/content/formats.json; files made by `python -m kyd_ml.publish`
lib/dog.ts              Dog profile model (pure: breed from scan/manual, age, life stage) + lib/dogPhoto.ts
lib/routine.ts          Checklist model
lib/db/                 Phone database (D-037): sqliteStore.ts (kyd.db, rows + meta), userData.ts (data layer: dogs, routine,
                        checklist, scans, saved cards, health log, plan), hooks.ts (useDog, useDayLog, useGate, ...)
lib/premium/gate.ts     gate(tier, feature) → open or why not (premium / quota / not today / not featured)
lib/storage.ts          Old key-value store (`kyd.v1.*`): now only read once to copy into lib/db
assets/models/          .tflite model + ImageNet labels
tests/                  node:test unit tests (pure logic only)
supabase/               Postgres migrations + row-level security (D-022/D-027), applied to the live project (us-east-2);
                        tests/rls_check.mjs = live access-rule checks (see supabase/README.md)
ml/                     Python breed-model pipeline: datasets → train → TFLite (see ml/README.md)
docs/                   Progress, decisions, session log, ML design
```

## Commands
```bash
npm install
npx expo start               # dev server (Expo Go → demo classifier)
npx expo run:ios             # dev build with real on-device model (needs Xcode)
npx expo run:android         # dev build (needs Android Studio / SDK)
npm run typecheck            # tsc --noEmit
npm test                     # unit tests (node:test + tsx)
npx expo export --platform ios --platform android   # verify bundling
npx expo install <pkg>       # ALWAYS use for Expo/RN packages (SDK-compatible versions)
```
ML pipeline (Python 3, `ml/.venv`): see `ml/README.md`. Tests: `ml/.venv/bin/python -m unittest discover -s ml/tests`.

Run `npm run typecheck` and `npm test` before declaring work done.

## Expo gotchas (from the template; still true)
- Expo changes every SDK. Before touching an Expo API, check the installed version in `package.json` and read
  the matching docs: `https://docs.expo.dev/versions/v58.0.0/` (index: https://docs.expo.dev/llms.txt).
  Don't trust memory. Example: image manipulation uses the new `ImageManipulator.manipulate(...).renderAsync()` API.
- `ios/` and `android/` are generated (CNG) and git-ignored. Configure native behavior via `app.json` plugins.
- Adding a native library requires a new dev build.

## Conventions
- Keep pure logic (e.g. `lib/breed/postprocess.ts`) free of React Native imports so it's unit-testable in Node.
- User data goes through `lib/db/userData.ts` (screens use `lib/db/hooks.ts`), never raw storage keys. Row columns
  match Postgres (`lib/sync/rows.ts`, `supabase/migrations`); a new column needs a server migration too. A local
  schema change = bump `SCHEMA_VERSION` with a new step in `MIGRATIONS` (`lib/db/sqliteStore.ts`).
- `lib/breed/breeds.ts` row order is tied to the ImageNet gate model; don't reorder it.
- A fine-tuned model is installed with `python -m kyd_ml.install_model` (rewrites `lib/breed/customModel.ts`).
  Never hand-edit that file. Breed names must come from `ml/kyd_ml/taxonomy.py` ids.
