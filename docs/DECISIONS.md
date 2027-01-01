# Decision Log

Append-only. Each entry: context → decision → consequences. To reverse a decision, add a new entry that
supersedes the old one (don't edit history).

---

## D-001: React Native with Expo for iOS + Android (2026-12-17)
**Context:** Need a single codebase for both platforms.
**Decision:** React Native via Expo (SDK 58), Expo Router, TypeScript.
**Consequences:** Native ML libs require dev builds (not Expo Go). EAS handles builds/OTA updates.

## D-002: On-device inference, local-first storage, no backend (2026-12-17)
_Partly superseded by D-022 (2026-12-21): on-device inference and local-first stay; "no backend" does not._
**Context:** Owner wants the app to be cost-effective.
**Decision:** Run the breed model on the phone (`react-native-fast-tflite`). Store all data locally
(`expo-sqlite/kv-store`). No server for v1.
**Consequences:** $0 per scan, works offline, photos stay on the device. The only fixed costs are the Apple
developer fee ($99/yr) and the Google Play fee ($25 once). Cloud sync can come later on a free tier.

## D-003: Start with an ImageNet-pretrained model, fine-tune later (2026-12-17)
**Context:** Need a working breed scan without collecting data first.
**Decision:** v1 uses Google's MobileNet v1 (quantized, ImageNet-1k), restricted to its 118 dog classes and
renormalized into breed shares. Downloaded from `storage.googleapis.com/download.tensorflow.org`.
**Consequences:** Accuracy is moderate (~70% ImageNet top-1 overall) and some popular breeds are missing.
Replace it in v1.x/v2 (see docs/BREED_MODEL.md).
_Note:_ EfficientNet-Lite0 was the first choice, but its download URL returned 403.

## D-004: Dataset and model origin policy (2026-12-17)
**Context:** The owner only wants datasets from the US, EU, Canada and South Korea.
**Decision:** Allowed: ImageNet (US), Stanford Dogs (US), Kaggle Dog Breed Identification (built from Stanford
Dogs and ImageNet), Google model architectures and weights trained on ImageNet only, AI Hub Korea (check its access
terms). Excluded: Tsinghua Dogs (China), PetFinder.my (Malaysia). **Pending:** Oxford-IIIT Pet (UK, not EU).
"Origin" means the publishing institution; the underlying web photos are global.
**Consequences:** Check the training-data provenance of any pretrained weights before adopting them.

## D-005: No "is this correct?" prompt; inform rather than quiz (2026-12-17)
**Context:** The owner wants the scan to feel like a revelation ("oh, I didn't know this"), not a quiz.
**Decision:** No correctness feedback prompt. Labeled data comes from (a) an optional
**"Add your DNA test results"** feature (Embark, Wisdom Panel) framed as a fun comparison, (b) opt-in photo
sharing, and (c) a possible future DNA-company partnership.
**Consequences:** Mixed-breed ground truth depends on DNA-linked photos, so the DNA feature is the top priority after v1.

## D-006: Honest framing of results (2026-12-17)
**Context:** Photo-based classification measures visual similarity, not genetics. Research on shelter dogs shows
that visual breed identification often disagrees with DNA.
**Decision:** Use the "resembles / looks like" wording and keep the disclaimer on the result screen.
**Consequences:** Reduces consumer-protection risk and is a natural upsell point for DNA kits (affiliate revenue).

## D-007: UK added to the allowed dataset origins (2026-12-17)
**Context:** D-004 left the UK pending because it is not in the EU.
**Decision:** The owner approved the UK. Allowed origins are now **US, EU, UK, Canada and South Korea**.
Oxford-IIIT Pet (University of Oxford; 25 dog breeds, CC BY-SA 4.0) can be used.
**Consequences:** Supersedes the "pending" note in D-004. Oxford-IIIT Pet is a useful extra source for
fine-tuning and evaluation.

## D-008: Dataset policy relaxed: exclude only Chinese sources (2026-12-17)
**Context:** More open dog datasets are needed to cover missing and look-alike breeds (Coton de Tulear,
Havanese, doodles…). Several useful sources don't state where they come from.
**Decision:** The owner decided that **only datasets from China are excluded** (e.g. Tsinghua Dogs). All other
sources may be used, including those with an unstated origin: the FCI 356-breed set, dog.ceo images, Wikimedia
Commons, Petfinder and PetFinder.my. **Supersedes D-004 and D-007.**
**Consequences:** Licensing still has to be tracked per image (the `source`/`license` columns in the dataset
manifest) because a monetized release needs a clean licensing position. Sources overlap (dog.ceo and Kaggle
reuse Stanford/ImageNet photos), so de-duplication is required before splitting train and test sets.

## D-009: Monetization: freemium with a care-focused subscription (2026-12-19)
**Context:** The owner wants premium features behind a monthly subscription. Breed facts and profiles were the
first idea, but static content is read once or twice and much of it is free online, so on its own it is weak
recurring value.
**Decision:**
- **Free (growth and goodwill):** daily checklist; Breed Scan with the donut chart, limited (about 3 scans or
  1 dog); shareable result card; daily breed fun fact; food safety guide and poison-control info.
  **Safety information is never paywalled.**
- **Premium (recurring value):** breed-based care plan (exercise, grooming, diet by breed mix, size and age,
  feeding the checklist); breed health watchlist with age-based check-up reminders ("ask your vet" wording);
  health log (weight trend, vaccine / flea-tick / heartworm reminders, vet notes, PDF export for the vet);
  puppy adult-size estimate from the breed mix; unlimited scans, multiple dogs, scan history; full breed profiles.
- **Non-subscription revenue:** DNA-test affiliate link on the scan result (fits D-006).
- **Pricing (initial):** about $3.99–4.99/month or $24.99–29.99/year, 7-day free trial, yearly plan promoted.
  Subscriptions through **RevenueCat** (works with Expo; iOS and Android). Apple and Google take 15% under their
  small-business programs.
- **Still on-device, no backend (D-002):** reminders are local notifications, logs use local storage.
  **Deferred:** an AI chat assistant (per-message cloud cost) and family sharing / cloud sync (needs a backend and
  accounts) until there is revenue.
**Consequences:** Premium features depend on breed profile content for all trained breeds and on local
notifications. Build order: shareable card and scan limits → health log and reminders → care plan and health
watchlist → growth estimate → paywall. Prices are a starting point to revisit after launch data.

## D-010: Meal guide = easy treat/topper recipes, not complete homemade diets (2026-12-19)
**Context:** The owner wants a meal guide with special but easy recipes. Veterinary studies of published
homemade dog-food recipes found most are nutritionally incomplete (e.g. calcium, some vitamins); feeding them as
the main diet long-term can harm dogs.
**Decision:**
- Recipes are **treats, food toppers and occasional special meals** (e.g. frozen pumpkin-yogurt bites, sweet
  potato chews, birthday "pupcake", plain chicken and rice for an upset stomach). No "complete diet" claims;
  full homemade diets only with "ask your vet" (vet-formulated services may be linked later).
- Easy by design: **3–5 ingredients, under 20 minutes**, photo, prep time, storage/shelf life, tags
  (puppy-safe, sensitive stomach, low-calorie, frozen).
- **Treats ≤ 10% of daily calories.** Portions use the existing calorie estimate (`lib/data/nutrition.ts`),
  e.g. "Mochi: up to 2 bites a day".
- **Safety guarantee:** every ingredient is checked against the food-safety list (`lib/data/foods.ts`) in a
  unit test, so a recipe with a toxic or caution ingredient cannot ship unnoticed.
- **Tiers (D-009):** about 5 starter recipes + a "recipe of the week" are free; the full library, personalized
  portions and breed-based suggestions are premium. Safety notes are always free.
- **Content:** first 10–15 recipes written from well-known safe ingredients; **vet review before launch**
  (also usable in marketing as "vet-reviewed").
**Consequences:** Needs recipe data + photos, an ingredient → food-safety mapping, and a vet reviewer before
release. Lives in the Food Guide tab. Scheduled after the health log in the v1.5 roadmap.

## D-011: Breed facts = bundled static data from trusted sources only (2026-12-20)
**Context:** The new model knows ~392 breeds, but only the 118 ImageNet breeds have (thin) hand-written info in
`lib/breed/breeds.ts`. Owners want to know their breed's characteristics; D-009 premium (care plan, health
watchlist, fun facts) depends on it. Breed content must be accurate: wrong health or temperament claims hurt
trust and can mislead owners.
**Decision:**
- **Storage:** a static JSON file bundled with the app (`assets/data/breed_facts.json`, loaded by
  `lib/breed/facts.ts`). No database or runtime API: the data is small (< 1 MB), read-only, identical for every
  user and works offline (D-002). Corrections ship via EAS Update (OTA). A hosted JSON on a CDN is the next step
  only if content changes often; a real database only for per-user/shared data (deferred, D-009).
- **Trusted sources only:**
  - Size, weight, height, coat, origin, original purpose: official breed standards (FCI, AKC, The Kennel Club UK,
    UKC, CKC).
  - Lifespan and health: veterinary sources (peer-reviewed studies e.g. RVC VetCompass, OFA, breed-club health
    statements, Merck Veterinary Manual, university vet schools).
  - Temperament/traits: breed standards and breed-club descriptions, rewritten in our own words.
  - Designer mixes: no official standard; described from their parent breeds, and the app says so.
- **Not sources on their own:** Wikidata/Wikipedia (allowed only to pre-fill values that are then verified
  against a trusted source), AI-drafted text (wording only; every fact needs a source), blogs, breeder sites,
  forums, unverified scraped datasets.
- **Enforcement:** every fact stores its source (name + URL) in the JSON; a unit test fails on a fact without a
  source. Facts only, never copied text or third-party trait-rating scores (copyright). Health content is worded
  "commonly reported" with "ask your vet" and gets human/vet review before launch.
- **Mixes:** traits are combined by scan share, with honest wording (looks don't guarantee temperament).
**Consequences:** Needs a fact schema, a pipeline in `ml/` (Wikidata pre-fill → verification → JSON), and a
content review pass per breed. Unblocks v1.5 fun facts, care plan and health watchlist.
**Addendum (2026-12-20):** The Kennel Club is now The Royal Kennel Club (`royalkennelclub.com`; the old domain
redirects), added to the trusted list. Automated fetching is limited to sites whose robots.txt allows it: FCI (no
robots.txt) and royalkennelclub.com (allow all). UKC's robots.txt reserves AI use, so UKC is only cited by hand.
Auto-filled values are limited to short facts (origin, purpose, sizes, exercise/grooming/shedding levels,
recommended health tests); longer descriptions and fun facts are written in our own words from the excerpts.
**Addendum 2 (2026-12-20, session 6): value rules used for batch 1.**
- Sizes are `[min, max]` over both sexes from the standard's stated values, **without tolerances**. Per-sex single
  values ("Dogs 67 cm, bitches 61 cm") become a range. A lone open bound ("up to 3.2 kg", "not more than 27 cm",
  "over 30 kg") or a single "approximately X" with no female value is **left out** rather than shown as `[x, x]`.
- Multi-variety standards (Poodle No. 172): each of our ids takes only its own variety. Dachshund (sized by chest
  girth) has no height.
- **Lifespan is left out** until a vet source gives a range: RKC only states "over N years" and Wikidata is not a
  source.
- Fun facts must be stated in the cited source's text (no model memory), paraphrased; a check flags any 10+ word
  run shared with the source excerpts. Where FCI and RKC disagree (Poodle origin, Coton recognition year), the
  draft uses FCI and the conflict is listed in `_review_notes` for the human reviewer.

**Addendum 3 (2026-12-21): Canadian Kennel Club is fetched automatically.** ckc.ca was already a trusted
domain; its robots.txt allows all crawling, so `fact_sources` now fetches CKC breed pages (2 s between requests,
cached) like FCI/RKC. CKC text goes to `_extracted.ckc_text` (never shipped); writers cite `"ckc"`. When CKC
contradicts FCI/RKC, the CKC claim is left out and logged in `_review_notes`. A lifespan range stated by CKC may be
used (cite `ckc`), pending a vet source.

**Addendum 4 (2026-12-21): American Kennel Club is fetched automatically; AKC fills gaps.** akc.org robots.txt
allows `/dog-breeds/` (blocks only admin, tags, puppy listings). Each breed page gives life expectancy, per-sex
height/weight (converted from inches/pounds) and 1–5 trait scores, mapped 1–2 → low, 3 → moderate, 4–5 → high
for energy, shedding, grooming, trainability, barking. AKC values never replace an FCI/RKC value and never add
sizes to a verified file. **Lifespan now ships from the AKC range** (supersedes "lifespan left out until a vet
source" in addendum 2); a vet source (VetCompass) can still refine it later. AKC breed history is loaded by
JavaScript and not available; the summary + standard excerpts go to `_extracted.akc_text`.

## D-012: Batch 1 breed facts ship as provisionally verified (2026-12-20)
**Context:** D-011 requires a human review of every breed file before it ships. The 58 batch-1 drafts were written
from FCI / Royal Kennel Club sources (session 6) and machine-checked (validator, copy check, grounding spot-checks),
but not reviewed line by line.
**Decision:** The owner chose to treat them as verified for now and fix issues as they're found. 57 files are
`status: "verified"` with `reviewed_by: "JihongPark-dev (provisional: …)"` and `"_provisional": true`.
American Pit Bull Terrier stays a draft (no trusted source, no content).
**Consequences:** Facts show in the app now (scan + profile). Before a public launch, each provisional file still
needs the D-011 review: find them with `grep -l '"_provisional": true' ml/breed_facts/breeds/*.json`, check against
sources and `_review_notes` (open conflicts: Poodle origin, Coton recognition year, Lhasa arrival, German Shepherd
club year, Husky origin wording), then remove `_provisional` and put the reviewer's name. Health text is still
"commonly reported" with "ask your vet". Corrections ship via `build` + EAS Update.
**Addendum (2026-12-21):** The same rule applies to batch 2: the 91 drafts with FCI/RKC source text passed the
validator, the 8-gram copy check and a grounding check of every fun fact (numbers and names must appear in the
cited source), and ship as provisional (`reviewed_on: 2026-12-21`). Files without a trusted source stay drafts.
Open conflicts to settle in the real review are in each file's `_review_notes` (notably Dalmatian, Bloodhound,
Borzoi, Saint Bernard, Schipperke, Japanese Chin, Chow Chow, Leonberger, Scottish Terrier, Tibetan Mastiff).

## D-013: Breed facts coverage must match the model's breeds (2026-12-20)
**Context:** The model will grow from the batch-1 breeds to ~392 classes after retraining. A scan result for a
breed with no facts is a dead end, and many empty cards would undercut the "oh, I didn't know that!" goal.
**Decision:** After every model training/install, the number of breeds with facts should match the number of breeds
the model can predict. A few rare breeds may lack info (no trusted source), but gaps must stay small:
- Target: ≥ 90% of model classes have shipped facts (designer crosses count when a parent has facts).
- Shipped breeds shouldn't be thin: at least 4 facts and 1 fun fact each.
**Enforcement:** `python -m kyd_ml.breed_facts check|build` prints a "model coverage" line (⚠ BELOW TARGET) with
the missing and thin breeds; `install_model` prints the same right after installing a model
(`MODEL_COVERAGE_TARGET`, `THIN_MIN_FACTS` in `ml/kyd_ml/breed_facts.py`). Filling facts is part of finishing a
model release, not a later task.
**Consequences:** Batch 0b (all classes) is required before shipping a new large model. Rare breeds without a
trusted source show the existing short blurb only.

## D-014: Premium "Try this meal" suggestions, which need a larger recipe dataset (2026-12-20)
**Context:** The owner wants a premium feature that suggests a meal to try, with its recipe, instead of only a
recipe library to browse. D-010 planned about 10–15 recipes, which is enough to browse but too few for regular
suggestions: the same few would repeat within weeks.
**Decision:**
- **Premium "Try this meal" card** (Today tab and Food Guide): a suggested recipe for *this* dog with the
  personalized portion (D-010: treats ≤ 10% of daily calories), prep time, and the full recipe. It's still a
  treat, topper or occasional special meal, never a complete diet (D-010 safety rules unchanged).
- **Picked on-device** (D-002) by simple rules from the dog profile: size and calorie estimate, life stage
  (puppy / adult / senior, `lib/dog.ts`), tags (sensitive stomach, low-calorie, frozen), optional breed-mix hints,
  season. No repeats until the pool is used up; "not for us" hides a recipe for this dog.
- **More recipe data is needed:** aim for **~60 recipes before this launches** (about 2 months of weekly
  suggestions without repeats, with enough per tag and life stage) and grow to 100+. Each recipe has structured
  fields for matching: ingredients (mapped to `lib/data/foods.ts`), kcal per serving, serving size,
  life-stage suitability, tags, season, prep/storage, photo, and source/reviewer.
- **Free vs premium (D-009):** free users keep the ~5 starter recipes plus a "recipe of the week" and all safety
  notes; personalized suggestions and the full library are premium.
**Consequences:** Recipe content becomes the main work item for this feature: writing, photos, kcal per serving,
and vet review before launch (D-010). The ingredient safety test (every ingredient checked against the
food-safety list) has to cover the whole dataset. Build after the D-010 recipe data model exists.

## D-015: Recipes and food safety cite trusted web sources, like breed facts (2026-12-20)
**Context:** D-010/D-014 plan a recipe library (~60 → 100+). The owner wants recipe content backed by trusted
websites, the same standard as breed facts (D-011). The food safety list (`lib/data/foods.ts`), which every recipe
ingredient is checked against, currently names ASPCA only in a code comment, with no source per item.
**Decision:**
- **Every recipe cites trusted sources** for (a) each ingredient's safety for dogs, (b) the portion/treat rule
  (≤ 10% of daily calories) and calorie figures, and (c) the recipe itself when it is adapted from a published one.
  Recipe text is written in our own words (ingredient lists are facts; wording is not copied).
- **Every food-safety item** in `lib/data/foods.ts` gets its own source (name + URL), so the safety check that
  recipes rely on is itself sourced.
- **Initial trusted sites for food/recipes** (a separate list from breed facts; adding a site is a reviewed change):
  ASPCA Animal Poison Control (aspca.org), Pet Poison Helpline (petpoisonhelpline.com), Merck Veterinary Manual
  (merckvetmanual.com), FDA pet food / animal health (fda.gov), WSAVA nutrition guidelines (wsava.org), American
  College of Veterinary Nutrition (acvn.org), vet schools (tufts.edu incl. Petfoodology, cornell.edu, ucdavis.edu),
  AKC (akc.org), peer-reviewed papers (ncbi.nlm.nih.gov, doi.org). USDA FoodData Central (fdc.nal.usda.gov) for
  ingredient calories.
- **Not sources on their own:** recipe blogs, pet-food brand sites, social media, AI-drafted text (wording only).
- **Enforcement:** recipe data stores sources per recipe/ingredient like breed facts; a unit test fails when a
  recipe or a food-safety item lacks a source on the trusted list, or uses an ingredient that is toxic/caution.
  Vet review before launch still applies (D-010).
**Consequences:** Recipe writing includes finding a trusted source per ingredient and calorie figure. Retrofit
sources onto the existing 42 food-safety items first (also strengthens the free safety guide). The recipe data
model (D-010/D-014) needs `sources` + per-ingredient `src` fields from the start.

## D-016: Daily "Try this meal today": 400+ recipes, each with a sourced image (2026-12-20)
**Context:** The owner wants a daily recommendation ("Try this meal today!") rather than a weekly one. A year of
daily suggestions without obvious repeats needs far more than D-014's ~60 recipes. Each recipe also needs an image,
and images need a clear source and license for a paid app.
**Decision (updates D-014's targets):**
- **Target 400+ recipes** (more than a year of daily suggestions with no repeat), built up in batches;
  "Try this meal today" can launch once there are enough per life stage and tag to avoid repeats for a few months
  (~100), with new batches shipped as content updates.
- **Still a topper, treat or occasional special meal (D-010):** a daily suggestion must not read as "replace the
  dog's food". The card states the portion within the ≤ 10% treat budget (or the topper amount) and keeps
  "ask your vet" for full homemade diets. Copy says "try this today", not "today's diet".
- **Every recipe has an image with a recorded source:** image URL or file, author/owner, license, and
  link to the license, stored with the recipe (same idea as the training-image manifest, D-008). Allowed: our
  own photos, images under licenses that allow commercial use in an app (e.g. Unsplash/Pexels licenses, CC0,
  CC BY with attribution shown), or AI-generated images that we label as illustrations. Not allowed: images
  copied from recipe sites or social media without a license. A unit test fails on a recipe without image
  source + license.
- **Variety at scale:** recipes can share a base with documented variations (e.g. swap pumpkin for sweet potato),
  each variation checked against the food-safety list and with its own kcal figure. Ingredient and calorie
  sources still follow D-015.
**Consequences:**
- **App size:** 400+ photos can't all be bundled (≈ 40 MB+ even at ~100 KB each). Bundle small thumbnails (or
  the first batch) and load full images from a static CDN, cached on the phone; recipe text stays bundled and
  works offline. A static CDN is not a backend (no per-user data), so D-002 still holds.
- **Content pipeline:** recipes need a structured source format + validator like `ml/breed_facts` (status,
  sources, image license, kcal, tags), likely `ml/recipes/` → generated app JSON. Vet review of 400+ recipes is
  a real cost: review base recipes first, then variations as a batch.
- Free tier unchanged (starter recipes + recipe of the week); daily personalized suggestions are premium.

**Addendum (2026-12-21): image route TBD, leaning to AI illustrations.** The owner hasn't decided how recipe
images are made, but currently leans toward AI-generated illustrations (allowed above when labelled; the app
shows "Illustration (AI-generated)" via `imageCredit`). Recipe drafts are written now without images and carry an
optional `image_prompt` (a description of the dish) so illustrations can be generated in one batch later.
Images still block `verified` until the route is chosen.

## D-017: Plan: fetch recipe content from static file hosting, no database (2026-12-20, planned)
_Folded into D-022 (2026-12-21): static content files kept; a backend now exists for user data._
**Context:** 400+ recipes with images (D-016) would make the app heavy if all were bundled. The owner asked whether
to fetch content from a database instead. Status: **plan**, to confirm when the recipe feature is built.
**Plan:**
- Host the recipe JSON + images as **static files** (e.g. Cloudflare R2, Amazon S3 + CDN, Firebase Hosting; pick
  when building). The app downloads them, caches them on the phone, and checks for a newer version occasionally.
- **Bundle a starter set** (~20–30 recipes + thumbnails) so recipes work on first launch and offline.
- New recipe batches ship by uploading files, with no app store release. Breed facts can move to the same host later
  (D-011 already named this as the next step).
- **No database/backend yet:** this content is the same for every user and read-only. A real backend
  (e.g. Supabase/Firebase) only when per-user features need it (accounts, cloud sync, family sharing), which D-009
  defers until there is revenue. D-002 (no backend, on-device) still holds: a static file host stores no user data.
**Open:** which host; cache/update rules; whether the content files need a signature or checksum.

## D-018: Backend plan: Supabase preferred; notifications via Expo; Firebase optional (2026-12-21, planned)
_Confirmed by D-022 (2026-12-21)._
**Context:** Follow-up to D-017. The owner asked whether to use Supabase or Firebase (or both) as the app grows,
and wants push notifications eventually. What actually makes the app heavy is recipe images (D-016); the model
(~4 MB now, ~12 MB fine-tuned) and data (breed facts 88 KB) stay small, and training data never ships.
Status: **plan**, confirm when each piece is built.
**Plan:**
- **Stays in the app:** breed model(s) (on-device scan, offline, photos never leave the phone), breed facts, a
  starter set of recipes.
- **Supabase (preferred):** Storage public bucket for recipe JSON + images now (D-017: fetched by URL, cached on
  the phone, no SDK or login needed). Later, when per-user features arrive (accounts, sync, family sharing,
  D-009 deferred until revenue): Supabase Postgres with row-level security, and Edge Functions to send pushes.
- **Notifications via `expo-notifications`:**
  - **Local first (no server):** daily "Try this meal today", vaccine / flea-tick / heartworm / check-up
    reminders, checklist nudges. Works offline, keeps D-002.
  - **Remote push later:** Expo Push Service (APNs on iOS via EAS credentials; FCM on Android), sent from a
    Supabase Edge Function with push tokens in a Supabase table. Only for server-side events (new recipe batch,
    family-sharing activity, announcements).
- **Firebase is optional:** only a Firebase *project* is needed, as Android's FCM credential for remote push
  (no Firebase SDK, database or code). Use more of Firebase (Crashlytics, Analytics) only if wanted later;
  alternatives that sit beside Supabase exist (e.g. Sentry for crashes).
- **Cost fallback:** if image downloads get expensive, Cloudflare R2 (no egress fees) for the image files.
**Open:** check current free-tier limits at setup; whether to add analytics/crash reporting and with what.

## D-019: Recipe data format + validator (2026-12-21)
**Context:** D-014/D-015/D-016 need a structured recipe pipeline before writing 400+ recipes.
**Decision:**
- Source files in `ml/recipes/recipes/<id>.json` + shared `ml/recipes/ingredients.json`; `python -m kyd_ml.recipes
  check|build|stats`; build writes `assets/data/recipes.json` (verified only), read by `lib/recipes/`.
- **Safety has one source of truth:** each ingredient maps to an item in `lib/data/foods.ts`, which the Python
  validator reads directly; only `safe` items are allowed (caution items such as plain yogurt or peanut butter
  are out). The app test re-checks the built JSON against `FOODS`. New ingredients need a sourced `foods.ts`
  entry first, which also grows the free safety guide.
- **Calories are computed** from per-ingredient USDA FoodData Central values (`kcal_per_100g` + `fdc_id`), never
  typed per recipe. Portion = whole units within 10% of the dog's daily calories (`treatPortion`).
- **Easy rule clarified:** 1–5 ingredients (water not counted), not D-010's "3–5": D-010's own example (sweet
  potato chews) has one. Active prep ≤ 20 min; baking/freezing is `passive_minutes`.
- Image license enum (own, labelled AI illustration, CC0, CC BY, CC BY-SA, Unsplash, Pexels) with author /
  source / license URL where the license needs attribution; the app shows the credit (`imageCredit`).
- Drafts may be incomplete; `check` lists blockers (missing calories, image, storage). Verified = reviewed;
  as with breed facts the owner may sign off provisionally for development, but **vet review before launch**
  (D-010) stays.
**Consequences:** Recipe batches are blocked on (1) USDA FoodData Central access for calories, (2) more safe
ingredients in `foods.ts` (16 today), (3) an image source/workflow.

## D-020: Daily dog facts: evidence-checked, one per day (2026-12-21)
**Context:** The retention plan (D-013 content plan) calls for ~365 general dog facts for daily rotation, next to
breed facts and recipes. The owner wants a large volume, but every item from a trusted source.
**Decision:**
- Pipeline like recipes/breed facts: reading list `ml/dog_facts/pages.txt` → `python -m kyd_ml.dog_facts fetch`
  (cached extracted article text in `ml/data/dog_facts/`, 2 s between requests) → facts in
  `ml/dog_facts/facts/*.json` → `check` / `build` / `stats` → `assets/data/dog_facts.json` → `lib/facts/`.
- Sources: the union of the breed-facts trusted list and the food trusted list. First pass: ~140 AKC
  "expert advice" articles on senses, body, behavior, communication, cognition, puppies, history, health.
- **Every fact carries an `evidence` quote copied word for word from its page; `check` finds it in the cached page
  text** (quote/space normalization only). The fact text is in our own words: no 8-word run shared with the page.
  This automated grounding check is the verification step (`status: verified`), as with the food guide's
  evidence audit (D-015); facts whose page isn't cached can't be verified. Evidence is not shipped.
- Near-duplicates (≥ 45% word overlap of the fact text, stop words removed) across all files are errors.
- Facts, not advice; health facts state only what the page states; hedges are kept ("one study found…").
- The app shows `factForDay(facts, date, offset)`: one fact per local day, walking a list the build interleaves
  by topic; an optional per-install offset so users don't all see the same fact. Source link shown with it.
**Consequences:** The daily fact is free content (no paywall needed; it's a reason to open the app). More
sources (vet schools, Merck, peer-reviewed papers) can be added to `pages.txt` later; fetch caches them.

## D-021: "Do & don't" (how to treat a dog) + training tips sections (2026-12-21)
**Context:** Owner request: a section on what dogs like and dislike and how owner behavior affects them, good and
bad (violence/hitting, voice tone, etc.), i.e. how to treat a dog properly, plus useful training tips for raising
and training a dog. UI is TBD; gather the data first (next data step).
**Decision (planned):**
- Two datasets, built like the daily dog facts (D-020): trusted pages → cached text → items with a word-for-word
  `evidence` quote checked by a validator → app JSON.
  - **Do & don't:** each item = `do` or `dont`, a short title, why it matters (the effect on the dog), topic
    (handling, voice and body language, play, home and routine, stress signals, kids and dogs, …), source.
  - **Training tips:** each tip = goal (e.g. recall), life stage (puppy/adult/senior), short steps, common
    mistakes, source.
- **Humane, reward-based content only.** Physical punishment, intimidation, alpha rolls and aversive tools
  (shock, prong, choke) appear only as "don't", with the reason. The words "tame/domesticate" from the request
  are framed as training and socialization (pet dogs are already domesticated).
- **Sources:** AKC training/behavior articles and ASPCA (already trusted); proposed additions, each a reviewed
  change to the trusted list: AVSAB (veterinary behavior position statements, e.g. on punishment and
  dominance), ACVB / DACVB (board-certified veterinary behaviorists), RSPCA, Humane Society of the US, Merck
  Veterinary Manual behavior chapters, vet-school behavior services (Cornell, UC Davis, Tufts).
- **Tier (proposal):** do & don't is welfare information and stays free like safety info; basic training tips
  free, structured training programs a premium candidate. To confirm when the UI is designed.
**Consequences:** Needs the new domains allowed in the network filter before fetching. Not veterinary or
behaviorist advice: aggression or severe anxiety items point to a vet or certified behaviorist.

**Addendum (2026-12-21, implemented):** `ml/kyd_ml/behavior_guide.py` (fetch / check / build / stats; reuses the
daily-facts fetch, evidence and copy checks), `ml/behavior_guide/` (README, `pages.txt`, `trusted_sources.json`
with the proposed extra sites, `dos/`, `training/`), `assets/data/behavior_guide.json`, `lib/behavior/`.
- The reward-based rule is enforced in code: an `AVERSIVE` word list (punish, hit, yell at, alpha roll, scruff,
  shock/prong/choke, spray bottle, leash correction, dominance…) is an error in a "do" item or a training tip
  unless negated ("never…", "avoid…", "instead of…").
- **Second review pass:** the evidence check proves the quotes exist but not that every claim/step is covered,
  so independent reviewers re-read each item against its full page and against veterinary behavior consensus
  (AVSAB): 227 → 207 do/don't (46 rewritten, 20 dropped, mostly duplicates) and 96 → 83 tips (25 edited, 13
  dropped). Removed before review: an AKC-sourced "don't comfort a scared dog, it rewards fear" item (consensus:
  comfort does not reinforce fear). Writers also refused page suggestions that are aversive (bitter/pepper sprays
  for biting, citronella collars, "eh eh" interrupters, scruffing, "everything belongs to you").
- First batch is AKC-only; the expert sites need network access before batch 2.

**Addendum 2 (2026-12-21, expert sources):** the owner allowed the expert sites. Added to the reading list and
fetched: Merck Veterinary Manual (dog-owner behavior chapters), Humane World for Animals (HSUS renamed;
humanesociety.org → humaneworld.org), RSPCA dog advice, ASPCA dog care (robots.txt `Crawl-delay: 10` honored:
`CRAWL_DELAY` in `dog_facts.py`), AVSAB position statements (PDFs; fetcher now extracts PDF text, reading-list
lines may be `URL | Title`). dacvb.org serves a Cloudflare bot challenge to automated requests: not worked around,
"cite by hand only". Same write → full-page review loop; reviewers dropped ~160 cross-source duplicates and a few
consensus conflicts (e.g. "flooding by professionals", "keep puppy from all dogs until vaccinated" vs AVSAB's
conditional socialization). Result: 506 do/don't + 114 tips; no pair ≥ 40% word overlap; no aversive method in
any "do" item or tip.

## D-022: Backend for accounts, cloud sync and over-the-air content (2026-12-21)
**Context:** The owner wants (1) accounts with cloud sync, (2) content updates without a store release, (3) only
the owner edits content for now, maybe others later, (4) a small budget: hosting plus developer accounts.
This changes D-002 (no backend) and confirms the plans in D-017/D-018. Full design: `docs/SYSTEM_DESIGN.md`.
**Decision:**
- **Supabase** (free tier to start): Auth, Postgres with row-level security, Storage, Edge Functions.
- **Content = static files, not database rows.** The repo pipelines stay the source of truth (git is the CMS for a
  single editor). A new `kyd_ml.publish` step runs every check, then uploads versioned, sha256-checked dataset files
  plus a `manifest.json` to a public Storage bucket. The app bundles a baseline and downloads newer versions.
  If non-technical editors join, content moves to Postgres + Supabase Studio and the same files are exported.
- **Accounts are optional**; guest mode and offline keep working. Sign in with Apple, Google, email magic link.
  In-app account deletion and data export.
- **Local-first sync:** phone SQLite is primary; Postgres mirrors it. Rows have client-made uuids, soft deletes,
  server-set cursors, last-write-wins per row. Data belongs to a household so family sharing is a membership row.
- **Kept from D-002:** breed inference on the device, no per-scan cloud cost, photos stay local unless the user opts
  in. **Replaced from D-002:** "no backend" and "all data local only".
- RevenueCat for subscriptions (entitlements mirrored by webhook); EAS Update for JS fixes; local notifications
  first, remote push later (D-018).
**Consequences:** Needs a privacy policy, store privacy labels, and account deletion before P2 ships. Free-tier
limits (e.g. paused inactive projects) must be checked when the project is created. P0 (publish script, content
loader, schema) costs nothing and needs no accounts.

## D-023: Plant safety list from ASPCA Animal Poison Control (2026-12-22)
**Context:** Data queue item 3. Dogs chew house and garden plants; owners need a fast "is this plant safe?" check.
ASPCA's Animal Poison Control Center publishes a toxic / non-toxic plant list for dogs (~985 plants) with a page
per plant. It is free safety content (never paywalled, D-009) that sits beside the food safety guide.
**Decision:**
- New dataset `ml/plants/` → `python -m kyd_ml.plants fetch|check|build` → `assets/data/plants.json` → `lib/plants/`.
- **Parsed, not written:** all fields come mechanically from ASPCA's labeled fields and stay as written (short
  factual records: names, scientific name, family, toxicity per species, toxic principles, clinical signs), each
  with a link to its ASPCA page. Unlike D-020/D-021 there is no paraphrasing step, so there is nothing to drift.
- `check` refuses a plant whose page disagrees with the list about dogs, or whose page is missing.
- Extras derived in the open: `serious` (ASPCA's signs include e.g. death, seizures, organ failure; a display
  hint, not an ASPCA grade); `terms` (plain meanings of medical words found in the signs, from an editorial `glossary.json`; the signs text
  itself is shown unchanged); `also_toxic_to`
  so plants that are only toxic to cats (true lilies) can warn homes with cats.
- Fetching honors robots.txt `Crawl-delay: 10` (about 3 hours for the full list, resumable).
- Always shown with ASPCA Poison Control (888) 426-4435 (fee may apply) and "contact your vet".
**Open:** UI (the Food tab could become a general Safety guide); ASPCA's plant photos are not used (copyright).

## D-024: Breed health watchlist from AKC breed pages (2026-12-22)
**Context:** Data queue item 4. Owners (especially of mixed breeds) want to know what to watch for. The owner asked
why vet sites were needed; AKC (already allowed) covers every AKC breed, so AKC goes first and vet sources later.
**Decision:**
- New dataset `ml/breed_health/` → `python -m kyd_ml.breed_health fetch|check|build` →
  `assets/data/breed_health.json` → `lib/health/`. Covers all 297 AKC breeds (not only the model's classes).
- **Recommended tests:** the national breed club's list as AKC shows it, plus an editorial plain explanation
  (`tests_glossary.json`).
- **Watchlist:** conditions in our own words, each with evidence quotes checked word for word against the breed's
  AKC/club health text (same method as D-020/D-021); shared `key`s so a mix can be merged.
- **Mix watchlist** (`mixWatchlist`): combines the conditions of the breeds a scan resembles (≥ 10% share), weighted
  by share. Wording must say "breeds your dog resembles can be prone to…", never a risk for this dog (D-006);
  always "ask your vet". Free or premium: decide with the UI (D-009 lists breed health reminders as premium; the
  watchlist itself is safety-adjacent, lean free).
**Limits:** AKC/breed-club text says what a breed "can be prone to"; it gives no prevalence. Add OFA / RVC VetCompass
/ Merck later (need those domains allowed) to confirm and quantify.

## D-025: Breed care tips from AKC breed pages (2026-12-22)
**Context:** Data queue item 7 (care guides). The AKC breed health fetch (D-024) also cached each breed's nutrition,
grooming, exercise and training paragraphs, so per-breed care needs no new fetch or domain.
**Decision:**
- New dataset `ml/breed_care/` → `python -m kyd_ml.breed_care check|build` → `assets/data/breed_care.json` →
  `lib/care/` (`careFor`, `mixCareTips` for mixes: tips per resembled breed, labeled with the breed, D-006).
- Same grounding as D-020/D-021/D-024: our words + word-for-word evidence from the same topic's paragraph.
- Skip AKC boilerplate shared by most pages (nutrition is ~80% boilerplate); nutrition tips only when
  breed-specific. Training tips reward-based only (aversive rule from D-021).
- **Nutrition tips stay vet-safe:** the checker rejects raw feeding, grain-free / grain / corn / soy advice, fish or
  lamb diets, low-carb, supplements and protein/fat levels (unless negated). AKC breed pages repeat breeders' diet
  preferences (e.g. raw diet for the Czechoslovakian Vlciak, grain-free for the Hamiltonstovare); these conflict with
  our FDA-sourced food content (raw food risks; grain-free diets under FDA review for DCM). Kept: weight tendency,
  slow growth for big puppies, small meals / bloat, picky or eager eaters, no cooked bones, table scraps.
- General care guides (puppy milestones, exercise by size/age, seasonal safety) come next from AKC / ASPCA /
  RSPCA / Humane World pages, once, instead of per breed.

## D-026: Seasonal safety guide (2026-12-22)
**Context:** The owner asked whether general care guides are worth having. Recommendation accepted: seasonal safety
yes (nothing covered it; real safety content; date-driven, so it feeds daily tips and notifications), exercise by
size/age no (covered by D-025 breed care + D-021), puppy milestones later (needs the profile/age UI first; vaccine
and spay/neuter timing need vet sources and vary by country).
**Decision:**
- New dataset `ml/seasonal/` (94 pages: AKC, ASPCA, RSPCA, Humane World) → `python -m kyd_ml.seasonal` →
  `assets/data/seasonal.json` → `lib/seasonal/` (`itemsForDate`, `nearOccasion`, `occasionDate` incl. Easter and
  US Thanksgiving).
- Items: do / don't / warning sign (`urgent` when the page says to see a vet right away), category, occasion,
  months (Northern Hemisphere; the app shifts weather months by 6 for the Southern Hemisphere).
- Same evidence rules as D-020/D-021. Free safety content (D-009).
- `urgent` only when the page says to see a vet right away / immediately ("as soon as possible" is not urgent).
  When sources disagree (RSPCA says twist a tick off; AKC/ASPCA say don't twist), we keep the majority advice and
  drop the conflicting item, so the app never gives opposite instructions.
- Result: 402 items (544 drafted, 142 removed in review as cross-source repeats, generic or overreaching).

## D-027: Content delivery and user-data schema details (P0 of D-022) (2026-12-22)
**Context:** Building P0 of the system design raised a few choices the design left open.
**Decision:**
- **Plain `.json` files**, not `.json.gz`: the CDN compresses in transit, React Native's fetch decodes it, and the
  app checks the sha256 of exactly the bytes it stores. Version = first 12 hex of sha256.
- **One shared list of datasets** in `lib/content/formats.json` (`file`, `format`, `min_app`), read by both
  `kyd_ml.publish` and the app. Bump `format` when an old app couldn't read the new shape.
- **Publish refuses** if any dataset's `check` or `build` fails; it records the git commit and warns when content
  files are uncommitted. Upload (manifest last) is P1.
- **App update drops downloaded content** (the new build's bundled data is the baseline); the next check downloads
  anything newer. Simpler than tracking bundled versions; costs one re-download per app update at most.
- **sha256 in plain TypeScript** (no new native module); manifest URLs restricted to `content/<dataset>/<hex>.json`.
- **Schema:** household-owned rows; RLS via `is_member()` (security definer); soft deletes only (no client delete
  policy); `server_updated_at` set by a trigger is the sync cursor; `household_id` can't change; checklist days
  keyed (dog_id, day) and merged by a trigger (union of checked slots, earliest time; unchecking doesn't sync);
  entitlements read-only to the app; no anon access.
- **Explicit table grants** (addendum, same day): the live project gave `authenticated` no table privileges by
  default, so `20261222010000_grants.sql` grants exactly select/insert/update (no delete) on synced tables,
  select/delete on members, select on entitlements. Verified live with `supabase/tests/rls_check.mjs` (24/24).

## D-028: One rule per breed fact: levels, sizes, lifespan (2026-12-23)
**Context:** The line-by-line review of the 153 provisional breed files (D-012) found the reviewers handling the same
facts differently, and the autofill mapping disagreeing with AKC: energy and grooming from the Royal Kennel Club's
coarse bands ("up to 1 hour", "once a week") differed from AKC's 1–5 ratings for 59/150 and 64/152 breeds; sizes mixed
sources, showed FCI *minimums* or single ideal values as ranges, and treated tolerances differently; lifespans
conflicted between AKC and RKC bands. The AKC parser also read "& up" / "slightly smaller (female)" as ranges.
**Decision (owner, the three recommended options):**
- **Levels** (energy, shedding, grooming, trainability, barking): AKC 1–5 ratings (1–2 low, 3 moderate, 4–5 high)
  for every breed that has them; RKC bands only where AKC has none. Autofill follows the same priority.
- **Sizes** (height, weight): one source per range, never mixed. FCI when it gives a real range covering both sexes,
  including stated limits and tolerances (e.g. Akita 67/61 cm ± 3 → 58–70); otherwise AKC's both-sex figures; if
  neither gives a usable range (minimums only, "up to", one sex only), the size is left out.
- **Lifespan:** AKC range; replace with vet data (VetCompass) when that source is added.
**Consequences:** 135 energy and 137 grooming values now cite AKC (about 60 changed value), 76 files had sizes
corrected or removed, AKC parser fixed (`parse_akc_measure`), `_review_notes` record each change.
**Sign-off:** owner approved the reviewed files the same day (`_provisional` removed); open items are tracked in
PROGRESS "Known issues".

## D-029: Free vs premium tiers with a daily drip (2026-12-23)
**Context:** Most content data is done (breed facts, health, care, food/plant/seasonal safety, 481 dog facts,
506 do & don't, 114 training tips, recipes in progress). Giving everything at once leaves free users no reason to
come back and premium no clear value; D-009's split predates most of this content.
**Decision (owner):**
- **Always free, full and searchable (never dripped):** food safety, plant safety, seasonal safety (urgent alerts),
  poison control, the scan disclaimer, **do & don't** (welfare), and **breed health condition names**.
- **Daily drip:** free users get one card a day per stream (dog fact, training tip, breed fun fact for their dog's
  mix, care tip; recipe of the week). Premium gets the whole library at once, personalized plans and programs.
- **Saving is premium:** saving any card to the user's own lists / notes is premium only; free users read today's
  card but can't keep it.
- **Breed Scan:** free = **1 scan per local day** (replaces "about 3 scans"); premium unlimited + history.
- **Premium tools (from D-009):** health watchlist plan (age-based check-ups, tests, reminders), full breed profile,
  care plan, training programs, meal of the day, treat portions, multiple dogs, health log, reminders, vet PDF,
  adult-size estimate, family sync.
**Consequences:** One table, `lib/premium/plan.ts`, holds the rules (`NEVER_PAYWALLED` is checked by a test);
pickers in `lib/daily/daily.ts`. The drip never holds back something needed right now: safety search stays full.
Supersedes D-009's free/premium lists where they differ (scan limit, health watchlist names).

## D-030: Login with email + password, Google and Apple; account, welcome and support emails (2026-12-23)
**Context:** The owner wants their own ("custom") accounts and Gmail login, plus a welcome email and a way to
contact support. D-022 planned Apple, Google and email magic link only.
**Decision:**
- **Login:** email + password (Supabase Auth; only hashes stored, email confirmation required), "Continue with
  Google", and Sign in with Apple on iOS (App Store guideline 4.8 requires it once Google is offered). Accounts stay
  optional (guest mode default). Account screens: sign up, sign in, forgot / change password, change email
  (confirm both addresses), sign out, delete account.
- **Email:** one transactional-mail provider on our domain. `no-reply@` sends Supabase account emails (custom
  SMTP) and a **welcome email once** per account (Edge Function); `support@` and `privacy@` are received with
  Cloudflare Email Routing and forwarded to the owner, who replies as `support@`. In-app "Contact support" form →
  Edge Function → `support@`. No marketing mail without opt-in.
**Consequences:** Needs the domain, bundle ids, Google Cloud OAuth clients, Apple sign-in key, a mail provider and
DNS records (SPF/DKIM/DMARC); all in PROGRESS "Launch setup checklist". Native Google/Apple sign-in needs a dev
build. Plan in SYSTEM_DESIGN §2 and "Email". Built in P2; screens last.

## D-031: Recipe images are cute AI illustrations in our own style (2026-12-23)
**Context:** D-016 needs an image (author + license) for every recipe; the owner considered realistic AI food photos
vs a cute anime-like style, and plans to use Google Flow (free).
**Decision:**
- **Illustrated, not photo-realistic:** reads as a drawing, so no "looks like a real photo of the result" mismatch
  (fits D-006 honest framing), easier to check for unlisted foods, consistent across 405 recipes, fits the brand.
  Shown with an "Illustration (AI-generated)" label (`imageCredit`).
- **Our own style:** never "in the style of" an artist, studio or show. Three variants (A soft storybook, B bold
  kawaii sticker, C cozy painted) piloted on 10 recipes; the owner picks one before generating the rest.
- **Record per image:** `generator`, `terms_url`, `generated_on` (validator-enforced for `ai_illustration`).
- **Google Flow** for the pilot. Its commercial-use terms for free output are unclear (third-party reports
  conflict; older Google community answer called Labs tools non-commercial previews), so the owner confirms the
  terms in the tool before any image ships; otherwise the same prompts go to a tool that allows commercial use.
- Every image is reviewed: only listed ingredients, nothing resembling toxic foods, no text or watermark.
**Style chosen (owner, same day): A, soft storybook** (`"chosen": "A"` in `image_style.json`).
**Consequences:** `image_style.json`, `recipes prompts` command, `pilot_prompts.md`; originals in git-ignored
`ml/recipes/images_raw/`. Next: image processing (web sizes) and the `image` records once a style is chosen.

## D-032: "What dog would you be?" quiz instead of a face scan (2026-12-23, planned)
**Context:** The owner suggested scanning a person's face and showing "what if you were a dog". Face analysis is
biometric data (Illinois BIPA, Texas, Washington, GDPR; children's photos under COPPA), draws App Review scrutiny,
would need a cloud image generator (face photos leave the phone, per-use cost: against on-device first), and the
breed model only knows dogs (results on a human face would be random: against honest wording).
**Decision:** a short opt-in personality quiz, no photo:
- ~6 light questions (energy, social, morning/night, favourite activity, tidiness/grooming, noise) mapped to breed
  trait levels we already have (`breed_facts.json`: energy, trainability, barking, grooming, shedding, size).
- Result = one breed card: style A illustration (D-031) + sourced facts for that breed; shareable image like the
  scan card. Framed "just for fun"; no claim of science.
- Free (growth / sharing feature, D-029). Fully on-device, no data sent.
- "Inform, don't quiz" (D-005) is about the breed scan; this is a separate, opt-in game and never asks about the
  user's dog.
**Consequences:** Needs a result pool of ~40–60 well-known, varied breeds with complete trait levels, a question →
trait mapping with a deterministic matcher + tests, and one illustration per result breed (generated with the
recipe images; no real dog photos, no named artist style). Data and logic first, screen last.
**Built (2026-12-24):** 52-breed pool = one breed per distinct trait profile (more popular breed kept when two
match, e.g. Labrador over German Shepherd / Doberman / Dalmatian), so every result is reachable; "also like" shows
the next two closest. Questions are hand-written fun content; all breed data comes from the reviewed breed facts.

## D-033: Breed catalog from the four kennel-club lists, independent of the model (2026-12-24)
**Context:** The manual breed picker offered only the scan model's 141 classes (plus ImageNet's 118), so owners of
many real breeds (e.g. Boykin Spaniel, German Spitz) couldn't pick their dog's breed; the model's coverage should not
limit the profile.
**Decision:**
- `assets/data/breed_catalog.json`, generated by `python -m kyd_ml.breed_catalog build` from the cached breed lists of
  the AKC (297), Royal Kennel Club (230), Canadian Kennel Club (224) and FCI (364), plus the taxonomy (designer
  crosses, model classes) and every breed with reviewed facts: **416 breeds (17 designer crosses)**, one entry each,
  with the club pages that list it and other names (native FCI names, UK word order) for search.
- Merging: taxonomy aliases and the existing club matchers first, then a spelling key (word order, hyphens, "dog"
  ignored), then reviewed rules in `ml/breed_catalog/merge.json` (`same`: other names for one breed, `varieties`:
  coat/size varieties folded into the breed, `names`: display names, `distinct`: look-alike ids kept apart). FCI
  breeds use the English name from their page address. The build fails on duplicate names or near-identical ids
  that aren't listed as distinct.
- Akita naming made explicit: `akita` = "Japanese Akita Inu", `american_akita` = "Akita (American Akita)", as AKC,
  RKC and CKC use "Akita" for the American type.
- 6 more designer crosses in the taxonomy (Sheepadoodle, Aussiedoodle, Schnoodle, Chiweenie, Cavachon, Goldador).
- The picker uses the catalog (`allBreeds`) with search over names and other names (`searchBreeds`, accents
  ignored, breeds before designer crosses). Breed health / care builds now take ids for non-taxonomy breeds from the
  catalog (matched by AKC page URL): **296 breeds** with health and care data (was 152).
**Consequences:** Breeds without facts show name, clubs and (for AKC breeds) health + care; facts for more breeds
are content work. The catalog is the target list for collecting training photos. Merge rules were reviewed by the
agent; owner sign-off pending (same as D-012).

## D-034: Size-rule details for D-028, and the copy check is enforced (2026-12-24)
**Context:** writing facts for the 144 AKC-listed catalog breeds (D-033) hit three size cases D-028 did not spell out,
and showed that `breed_facts check` never flagged 8+ word copies although the README said it did.
**Decision:**
- FCI **ideal** heights/weights per sex with no stated tolerance are "single ideal values", not a range (as D-028's
  context says), so the AKC both-sex figures are used, else the size is left out.
- AKC **one figure per sex** (e.g. "29 in male, 27 in female") is a both-sex figure and forms the range.
- AKC size numbers **without a unit** are inches / pounds: AKC states those units in 281 of its 282 size fields.
- FCI PDFs may draw "±" as "+" with a separate underline; text extraction loses the underline. Checked by drawing
  commands: Kai, Kishu and Shikoku tolerances are ±3 cm.
- `python -m kyd_ml.breed_facts check` now fails on any run of 8+ words in a text fact or fun fact that appears in the
  breed's `_extracted` text, cached AKC/RKC/CKC page or full FCI standard PDF (health notes exempt: they name
  conditions and tests; runs made only of colour words are exempt: colour lists).
- Phase B (FCI-only) details: any two-number range the FCI states counts, even worded "ideal", "approximately" or
  "on average"; one number per sex does not. Unsigned tolerances ("a tolerance of 2 cm") apply both ways, one-sided
  ones to that side only; fault / disqualification limits and unquantified "small deviations" are not tolerances.
  Per-variety-only sizes are left out. Source dates that look like typos (Serbian Hound "1005") are not used.
**Consequences:** 15 older verified fun facts and one draft value were reworded to pass; Wetterhoun sizes moved to
AKC; Mountain Cur height and Kai Ken weight added from AKC.

**D-033 follow-up (2026-12-24, owner sign-off of merge.json):** Brussels Griffon stays one breed (Griffon Belge and
Petit Brabançon are other names), Akita display names stay "Japanese Akita Inu" / "Akita (American Akita)", size and
coat varieties are folded into one breed (poodles stay split for the scan model), all other rules approved.

## D-035: Train every breed we have photos of; aim for the most precise model (2026-12-24)
**Context:** v1 left out every breed with < 60 training photos, and the photo tools only knew the 172 built-in
breeds, so 275 catalog breeds could never be learned (Coton, most FCI-only breeds). The owner wants the model to tell
breeds apart as precisely as possible and doesn't want breeds ignored just for having fewer photos.
**Decision:**
- Every catalog breed is a possible class: the photo pipeline (`fetch_wikimedia`, `build_manifest`) loads the
  catalog breeds and their club names (`Taxonomy(catalog=True)`), so Commons is searched for all 416 and source
  folders like "Cirneco dell'Etna" land on the catalog id.
- The floor drops from 60 to **15 training photos** (below that a breed can't even be tested). Classes under 60 are
  exported as `"limited": true` with their `train_images` count; the eval report gives accuracy for well-covered and
  limited breeds separately, so adding rare breeds can't hide a drop for common ones.
- Photo licences for new data must allow commercial use and changes: CC0 / public domain / CC BY / CC BY-SA only
  (the Commons filter used to let NC/ND names through; fixed + tested).
- **Owner chose "max precision"** (2026-12-24): the phone model moves from EfficientNetV2-B0 (12 MB) to
  **EfficientNetV2-S at 300 px** (~25–45 MB model file), trained 24 fine-tune epochs with stronger zoom and label
  smoothing, and learns from a **DINOv2-large teacher** (Meta, Apache-2.0; `kyd_ml.teacher`, Colab only) through
  knowledge distillation (target = ½ true label + ½ teacher at temperature 2). The teacher's own accuracy is reported
  as a reference (`export/teacher_report.md`).
- The app names a "limited" breed only at ≥ 25% share (`POSTPROCESS.minLimitedShare`); unsure ones go to "Other".
- Still to do: **dog cropping** (find the dog before classifying, in training and on the phone; needs a small
  on-device detector), and confirming the DINOv2 licence on its model card before the next run.

## D-036: Recipe and food images are downloaded, not bundled; a featured recipe every few days (2026-12-29)
**Context:** 405 recipe and 104 food illustrations (Google Flow, free plan; recipes made 2026-12-25, food 2026-12-28).
The originals are 281 MB; the owner wants the app to stay small.
**Decision:**
- Images live on the content server next to the JSON (D-022/D-027), never in the app bundle. `python -m kyd_ml.content_images
  build --set recipes|food` makes 640 px square WebP (quality 82, no metadata; recipes 12.2 MB total, food 2.4 MB) named
  `<id>.<sha12>.webp`, so each file is immutable and the phone can cache it forever. With `--records` it writes each recipe's
  `image` record: relative `url`, `license: ai_illustration`, `generator: Google Flow`, Flow terms URL, `generated_on`
  (the original's file date). The app joins the url to the content base URL (`imageUri` in `lib/recipes/recipes.ts`); with
  no base URL or offline before the first download it shows no picture, never a broken one.
- Food images are matched by food id (`food_images.food_id`); the Food Guide hook-up comes with the screen work.
- **Featured recipe:** one recipe per period, shown as a card or popup (UI provisional). `recipeForPeriod` in
  `lib/daily/daily.ts`, default every **3 days** (`RECIPE_EVERY_DAYS`; owner may choose 7 = weekly), filtered by the dog's
  life stage. Only verified recipes ship, so this shows nothing until recipes are reviewed.
- Free Flow plan: Google claims no ownership of generated content and allows commercial use under its prohibited-use
  policy (support.google.com/flow/answer/16353333). Pure AI images may not be copyrightable, so others could reuse them.
- Kept the six Indian breeds from the FCI photo set (Rajapalayam, Indian Pariah, Mudhol Hound, Chippiparai, Kombai,
  Indian Spitz) as scan classes (owner, 2026-12-29); their info pages come later from trusted sources.

## D-037: User data in the phone's database behind one data layer; premium checks in one place; no vet review (2026-12-29)
**Context:** the owner wants the data side ready before the UI is designed. User data lived as key-value blobs
(`kyd.v1.*`), which can't hold scan history, several dogs, saved cards or a health log, and the free/premium table
(D-029) wasn't connected to anything.
**Decision:**
- **Phone database** (`lib/db/sqliteStore.ts`, file `kyd.db`, expo-sqlite): synced rows stored as JSON with the same
  columns as Postgres (D-022 §3), plus a `dirty` flag and a `meta` table; schema versions via `PRAGMA user_version`.
  It implements the sync engine's `LocalStore`, so the P2 sync runs on it unchanged. Tables: dogs, routine_settings,
  checklist_days, scans, and now favorites and health_events (the server already has both, with RLS).
- **Data layer** (`lib/db/userData.ts`, pure, tested on Node's built-in SQLite): dogs (active dog, add/remove),
  routine, checklist days and ranges, scans (results only, never the photo), saved cards, health log, plan. Every
  edit stamps `updated_at` and marks the row for sync; deletes are soft. The old `kyd.v1.*` data is copied in once
  at start-up. A fresh install gets one blank dog that isn't sent to the server until it's filled in.
- **Hooks for screens** (`lib/db/hooks.ts`): `useDog`, `useDogs`, `useRoutine`, `useDayLog`, `useTier`, `useGate`, all
  tabs kept in step through change events. Today, Dog profile, Food and Scan now use them; Scan saves each result.
- **Premium checks** (`lib/premium/gate.ts`): `gate(tier, feature, ctx)` answers open/closed with a reason
  (premium, quota, not today's item, not the featured recipe). The data layer refuses premium-only additions for free
  users (second dog, saved cards, health log); data saved while premium stays readable after a downgrade. Deleting a
  scan doesn't give the free scan back. The plan is a local setting for now; RevenueCat sets it later (D-009).
  The access level `weekly` became `featured` (recipes: one every 3 days, D-036).
- **No vet review** (owner): recipes come from trusted sources and pass the automated checks. Instead every recipe
  shows `RECIPE_NOTE` (dogs differ; allergies to common ingredients; start small; ask a vet for puppies, illness or
  special diets), never paywalled, and the same point goes in the Terms of Use. Don't market recipes as
  "vet-reviewed".


## D-038: Breed info for breeds without an AKC page (2026-12-29)
- **Care tips and health watchlist** may also come from The Royal Kennel Club or Canadian Kennel Club breed pages (both
  already trusted, D-011), with the same word-for-word evidence check as AKC, against the club text cached in each
  breed's facts file. 13 breeds got care tips; Smooth Collie got its two conditions (CKC). FCI-only breeds (about 90)
  have no care or health text in their standards and stay on general guidance.
- **A standard only in another language** (Majorca Shepherd, FCI No. 321, Spanish) may be used: facts in our own
  English words, cited to the official FCI file.
- **Trusted list unchanged** (owner: "as you recommend"): the Kennel Club of India is not added; the six Indian breeds
  in the model (auto classes) show "more info coming soon" until a trusted source is found. American Pit Bull Terrier
  and Patterdale Terrier (UKC only; UKC can't be fetched automatically) stay drafts.


## D-039: App theme: warm, chill, clean, readable, comfortable (2026-12-31)
**Idea:** a calm home with a picture book on the table. The interface stays quiet and clean; the drawings bring the
warmth. Chosen by the owner from three samples (A Picture book, B Sunny blocks, C Quiet home): A's and C's tones,
B dropped. Samples: https://claude.ai/artifact/MEK2Zzt9od33ASwxkYskmf (private to the owner).
- **Warm:** cream paper background, dark brown text instead of black, our own dog and food drawings.
- **Chill:** no streaks, guilt or red badges; a missed task just stays unticked. Slow, small motion.
- **Clean:** one main thing per screen, one large picture at most (small ones only in lists), few lines and boxes.
  No ink outlines or dashed lines (from A).
- **Readable:** large plain text, strong contrast.
- **Comfortable:** big buttons, soft corners, the same layout on every screen, a dark theme in warm dark brown
  (follows the phone's setting; choice in settings: Light, Dark, Match my phone; pictures framed and slightly dimmed).
- **Colours:** cream background, white panels, honey (the "next up" card, chart bars), cocoa brown (buttons), leaf
  green (done). Plum/berry was tried and dropped (owner: off against the cream; it is a cool colour on a yellow one).
  Light: background #fbf3e3, panel #fffdf8, text #3d2b1f, muted #6d5a49, honey #f6d598, bar #d9983f, button #5a3a24,
  active tab #97580f, green #3f6b3a, caution #7e5200, warning #b3201a on #fbdcd6.
  Dark: background #2a1e17, panel #3a2b21, text #f7ecdc, muted #cdb9a4, card #5b4223, bar #d9a252, button #e9bd74,
  green #a5cc92, caution #f0c066, warning #ffab9c on #5c241c.
- **Safety is the exception to "chill":** "never feed" and poison warnings are clear and direct, in a strong red used
  nowhere else, always with an icon and a word, not colour alone.
- **Wording:** short, kind sentences, like a friend who knows dogs ("Dinner's next", not "3 incomplete tasks").
- **Lettering:** hand-lettered greetings and screen titles (Grandstander); everything else plain (Figtree, Bricolage
  Grotesque for card titles).

**Consequences:** `constants/Colors.ts` and `components/ui.tsx` change to match when UI work starts.
**Approved:** the owner OK'd the honey + cocoa colours on 2026-12-31; UI work itself comes later.
Combined sample: https://claude.ai/artifact/XSgvaVntwcPJRyrgFatJzx (private to the owner).


## D-040: Content categories are independent, each with its own UI (2026-12-31)
**Owner:** recipes, food safety, dog behaviours, training tips, care / health and fun facts are separate categories;
each gets its own UI (screen, modal, ...). The UI form itself is undecided.
- **One job per category**, asked as the owner's question, so an item has exactly one home:
  | Category | Question | Data |
  |---|---|---|
  | Food safety | Can my dog eat this? | `lib/data/foods.ts` (plants: `plants.json`, placement open) |
  | Recipes | What can I make? | `recipes.json` |
  | Dog behaviours | What is my dog telling me? | `dog_signals.json` |
  | Training tips | How do I teach this? | `behavior_guide.json` → `training` |
  | Care + health | What does my dog need? | `breed_care.json`, `breed_health.json` |
  | Fun facts | Did you know? | `dog_facts.json`, breed `fun_facts` |
- **Independent** = own data, own code folder, own screen, own search / filters; changing one doesn't touch another.
  They share only the theme (D-039), common UI parts and the saved list. Items may link across categories, but are never
  copied into another one.
- **Already true in the data and code**, except that do & don'ts and training tips share one file and folder. They are
  separate lists inside it; split them if they ever need separate updates.
- **Placement (owner OK, 2026-12-31):** do & don'ts sit next to training tips as their own list (the body-language ones
  linked from behaviour cards); toxic plants go with food safety ("Is this safe?"); seasonal safety shows on Today when
  it's relevant.
- **Open:** care + health as one category or two; navigation (suggested: few tabs + an Explore page, food safety one
  tap away).

## D-041: Dog behaviour cards are free (2026-12-31)
**Owner:** the "What is my dog telling me?" cards are free for everyone.
- `dog_signals: 'full'` in `lib/premium/plan.ts`. The warning and see-a-vet cards are safety info and stay free whatever
  happens to the rest (`isSafetySignal`).
- **Open (owner):** are we giving too much away for free overall? Talk about the free / premium split (D-029) before launch.
