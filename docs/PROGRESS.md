# Progress

Status legend: ✅ done · 🟡 in progress / partially verified · ⬜ not started

_Last updated: 2026-12-30 (quiz images; v2 Step 2 done; app name shortlist; phone database D-037; images D-036)_

**Now:** model v1 installed (141 breeds, top-1 85%, top-3 96%); **model v2 (D-035) in Colab**: Step 2 done 2026-12-30
(36,807 images, 283 trainable classes); next Step 2b (teacher) + Step 3 (train); owner sends the reports when done. Breed catalog 416 breeds (D-033), facts 397/416. **Recipe images 405/405 and food images 104/104 are
app-size** (D-036: 640 px WebP, ~30 KB, downloaded from the content server, not bundled; `python -m kyd_ml.content_images`)
and every recipe has its `image` record; **all 405 recipes verified** (owner sign-off). **Quiz images 52/52** done (2026-12-30, `assets/data/quiz_images.json`). Owner next: finish v2 (2b + 3);
pick the app name; buy the domain. **Phone database + data layer + premium checks done (D-037)**: screens read user data through `lib/db/hooks.ts`.
Agent next: v2 report review/install; Open Images importer (per-image licence + author) for the final run. Needs a device check of the database start-up.

## Milestone v1: MVP (on-device, local-only)
| Item | Status | Notes |
|---|---|---|
| Expo SDK 58 project (TS, Expo Router, tabs) | ✅ | Node ≥ 22.13 required |
| Today tab: dog name, meal/walk/play checklist, per-day log, routine settings | ✅ | Persists via expo-sqlite kv-store; resets daily by date key |
| Food Guide tab: food safety list (toxic / caution / safe), search + filter | ✅ | 104 items in `lib/data/foods.ts`. Pictures linked 2026-12-29 (`assets/data/food_images.json`, D-036); they appear once `EXPO_PUBLIC_CONTENT_BASE_URL` is set (needs the domain + hosting of `ml/dist/content/`) |
| Calorie estimate (RER × factor), lb/kg | ✅ | `lib/data/nutrition.ts` |
| Breed Scan UI: camera/upload, square crop, donut chart, legend, breed cards, disclaimer | ✅ | |
| Breed engine: TFLite MobileNet v1 (ImageNet, 118 dog classes) | 🟡 | Bundles OK; **not yet run on a real device**. Verify preprocessing and index offset on device |
| Demo classifier fallback (Expo Go / web) | ✅ | Clearly labeled "Demo result" |
| "No dog found" handling | ✅ | Threshold `minDogConfidence = 0.2`; tune on real photos |
| **Final training run before the paid launch** (one more run after v2) | ⬜ | Bundles: (1) Stanford Dogs out (non-commercial licence) + replacement photos that allow commercial use (Open Images checked 2026-12-29: ~24k single-breed photos, 94/118 Stanford breeds with 15+, only 33 with 60+, so it adds to Wikimedia rather than replacing Stanford alone; each photo's licence + author must be read from its image-info row); (2) training photos cropped by the dog detector; (3) the taxonomy fix (corgi/pinscher dropped, Italian segugio alias). Faster than v2: photos + hash cache already on Drive. v2 is used until then |
| Automatic dog crop (find the dog, crop around it) → remove the manual square-crop step in Scan | ⬜ | D-035 to-do. Needs a small on-device dog detector; also crop training photos the same way. Do after model v2 is installed. Until then the picker's square crop (`app/(tabs)/scan.tsx`, `allowsEditing`) stays: it keeps the whole dog in the square the model reads |
| Unit tests for postprocessing | ✅ | `npm test` |
| App icon, splash, branding | ⬜ | Still Expo template assets |
| **Content categories (D-040):** each independent with its own UI | 🟡 | Six categories decided 2026-12-31. Do & don'ts, plants and seasonal placed (D-040). Open: care + health together or apart; navigation |
| **App theme (D-039):** warm, chill, clean, readable, comfortable | 🟡 | Colours (honey + cocoa) approved by the owner 2026-12-31. **UI work is on hold until the owner says so**; then `constants/Colors.ts`, `components/ui.tsx` → screens |
| Bundle IDs, EAS config (`eas.json`) | ⬜ | Needs owner's choice of bundle id / Apple team |
| Lint setup (`expo lint`) | ⬜ | Not configured yet |
| Dog profile: photo, name, breed (save from scan or pick manually), age, weight, sex, neutered | 🟡 | `app/dog.tsx`, `lib/dog.ts`; Today card links to it; Food tab life stage defaults from it. Device check pending |
| Save scan history | 🟡 | D-037: each scan result (never the photo) saved in the phone database; history screen not built (premium) |
| Reminders (local notifications) | ⬜ | expo-notifications, no server |

## Milestone v1.x: better model and DNA data collection
| Item | Status | Notes |
|---|---|---|
| Dataset pipeline (5 sources, unified taxonomy, dedupe, license manifest) | ✅ | `ml/`; verified on a sample |
| Wikimedia fetcher for missing breeds (Coton, Havanese, doodles…) | ✅ | Category lookup with dog-category check; rate-limited |
| Training script + Colab notebook (EfficientNetV2-B0, class-balanced) | 🟡 | Smoke-tested locally; **full Colab run started 2026-12-22 (code from GitHub, `GH_TOKEN`); disconnected at the GPU limit, resume with Step 1 → Step 3**. Survives disconnects (session 7): saved every epoch, `--resume`, `--export-only` (PARTIAL label), `--mixed-precision`, imports old `best.keras`. No GitHub needed: `kyd_ml.pack_colab` plain-text `KnowYourDog-colab.json` on Drive (zip uploads blocked; `--zip` still available) + notebook Setup cell (run every time) |
| App support for a fine-tuned model (ImageNet gate + custom model, designer crosses) | 🟡 | Bundles with a model installed; on-device check pending |
| **Breed catalog for the manual picker (D-033, 2026-12-24): 416 breeds** (AKC + Royal KC + Canadian KC + FCI lists, 17 designer crosses; was 141 model classes) | 🟡 | `python -m kyd_ml.breed_catalog build` → `assets/data/breed_catalog.json` (136 KB, also in `formats.json` for content updates); merge rules `ml/breed_catalog/merge.json` (agent-reviewed, **owner signed off 2026-12-24**); app: `lib/breed/breedCatalog.ts` (`searchBreeds` over names + other names), `allBreeds()` uses it. Health + care now for **296** breeds (was 152). Tests: `tests/breedCatalog.test.ts`, `ml/tests/test_breed_catalog.py`. **Facts for the 244 new breeds (2026-12-24):** sources fetched + autofill drafts done; Phase A (144 AKC-listed) written (1,113 fun facts) + agent-reviewed line by line (6 reviewers, ~110 fixes); `check` now enforces the 8-word copy rule (D-034); **owner signed off 2026-12-24 → verified + built: facts for 297 / 416 catalog breeds** (breed_facts.json 791 KB, was 442 KB); Phase B (100 FCI-only, 87 with only the FCI standard) written (402 fun facts, 4 agents), agent-reviewed (4 reviewers, ~38 fixes) and **owner signed off 2026-12-24 → facts for 396 / 416 catalog breeds** (the other 20 = 17 designer crosses described from their parents + APBT, Patterdale, Majorca Shepherd with no trusted source yet); breed_facts.json 907 KB. Next also: **model v2 (D-035, max precision)**: Wikimedia photos for all 416 catalog breeds, floor 15 photos (`limited` flag, app gate 25%), EfficientNetV2-S 300 px + DINOv2 teacher. Code ready + smoke-tested; owner runs Colab: upload new bundle, Step 2 with REDO = True, Step 2b (teacher), Step 3. Dog cropping after |
| **Fine-tuned model v1 installed (2026-12-24): 141 classes, top-1 0.850 / top-3 0.964** on 3,027 held-out images | 🟡 | `assets/models/breed_model.tflite` (12.2 MB, input 260) + `breed_labels.json`; report `docs/model_evals/2026-12-24_141_classes.md`. Data coverage: facts 140/141, health + care 139/141 (missing APBT; `toy_terrier` has no AKC page); all 52 quiz breeds are model classes. Weakest: eskimo_dog 0.22, cockapoo 0.38, greyhound 0.40, labradoodle 0.50; most confused: Staffy → AmStaff, kuvasz → Great Pyrenees, eskimo → husky. **Next:** on-device check in a dev build; next round: more images for the weakest + look-alike pairs |
| Breed profiles (group/size/energy/blurb) for non-ImageNet breeds | ⬜ | New breeds show only their name for now |
| Photo-quality check (blur, darkness, dog too small) | ⬜ | Suggested after owner testing |
| Dog detection and crop before classification | ⬜ | Improves accuracy on full-body or busy photos |
| "Add your DNA test results" feature (Embark / Wisdom Panel) | ⬜ | Placeholder card already in `scan.tsx`. Main source of mixed-breed labels |
| Opt-in photo sharing for model improvement | ⬜ | Off by default; strip EXIF; deletion support |
| Remote model updates (download newer .tflite) | ⬜ | `loadTensorflowModel({ url })` supports this |

## Milestone v1.5: Premium (freemium subscription, see D-009, tiers revised by D-029)
Tier rules live in one table: `lib/premium/plan.ts` (`FEATURES`, `NEVER_PAYWALLED`, `canSave`, `scansLeftToday`); daily-drip pickers in `lib/daily/daily.ts`; `tests/premium.test.ts`. Free = safety/welfare in full + one card a day per stream + 1 scan a day; premium = whole library, personalized plans, **saving cards to own lists / notes**, tools.
Build in this order. Everything stays on-device (local storage + local notifications, no backend).
| # | Item | Tier | Status | Notes |
|---|---|---|---|---|
| 1 | Shareable scan result card (image export + share sheet) | Free | 🟡 | `components/ShareResult.tsx`; react-native-view-shot + expo-sharing (**needs a new dev build**). Hidden for demo results. On-device check pending |
| 1 | Scan limits (**1 scan per day** free, D-029) + scan history storage | Free / Premium | 🟡 | Rule done: `scansLeftToday` (`lib/premium/plan.ts`). Storage: `KEYS.scans` reserved in `lib/storage.ts`; UI later |
| 0 | **Breed facts review (2026-12-23):** 8 agents checked all 153 provisional files line by line against cached FCI/RKC/CKC/AKC text (~150 fixes, ~25 removals, ~75 conflicts settled, sourced additions); D-028 rules applied (AKC levels + lifespan, one-source sizes). Owner signed off 2026-12-23 (`_provisional` removed). | n/a | ✅ | `_review_notes` log every change per file. Open items below |
| 0 | Breed facts dataset, batches 1 + 2 (153 breeds, 1,357 fun facts; FCI + RKC + CKC + AKC) | n/a | 🟡 | D-011, **D-012** (+ addendum). **153 / 166 known breeds shipped as provisionally verified** (`"_provisional": true`) in `assets/data/breed_facts.json` (422 KB; AKC added lifespans (148 breeds), trainability + barking levels, 5 US breeds; CKC pass added 555 fun facts; 2026-12-21 batch 3 added RKC pages for 23 breeds + 98 fun facts): batch 1 = 57 breeds / 152 fun facts (2026-12-20), batch 2 = 91 breeds / 537 fun facts (2026-12-21). Own-words temperament + coat, FCI sizes, RKC levels + health screening. Shown via `components/BreedFacts.tsx`. **Next:** (1) real review of provisional files before public launch (`_review_notes` list conflicts); (2) 7 breeds without FCI/RKC page still drafts (APBT, American Bulldog, Patterdale, Bluetick/Plott/Redbone/Treeing Walker coonhounds): cite AKC/UKC by hand; (3) ~~thin files~~ fixed (all ≥ 4 fun facts where sources allow); (4) CKC + AKC done. Remaining: APBT + Patterdale (no FCI/RKC/CKC/AKC page; UKC by hand); US coonhounds + American Bulldog have only 2–4 AKC fun facts (AKC history is JS-loaded); check robots.txt → AKC as 3rd source per breed + the 7 US breeds + Border Collie / Bolognese / Coton (2 fun facts each, no CKC page); (5) lifespan + health from vet sources; (6) look at the screens on a device.
| 0a | **Coverage for the model in training (Colab, 2026-12-22): 143 trainable breeds** (31,003 images; 40 thin breeds < 60 left out) | n/a | 🟡 | Facts: **142 / 143** (138 own + 4 designer crosses via parents; D-013 ≥ 90% met). Missing: `american_pit_bull_terrier` (draft; UKC by hand). Health + care: 137 via AKC + 4 designers via parents (`lib/breed/designers.ts`); no AKC page: APBT, `toy_terrier`; AKC lists no conditions for lakeland_terrier, appenzeller, kelpie, eskimo_dog, caucasian_shepherd. **Next model round:** thin breeds incl. bearded collie, welsh terrier, portuguese water dog, coton, bolognese, belgian tervuren, miniature american shepherd, cavapoo/maltipoo/bernedoodle (Wikimedia fill added little); FCI auto-classes `corgi`/`pinscher` need aliases |
| 0b | Breed facts at scale (all ~392 model classes; mixes covered via `mixTraits` + designer parents) | n/a | 🟡 | **Status 2026-12-29: 396 / 416 catalog breeds verified** (all except 17 designer mixes, described from parents, and 3 drafts with no FCI/RKC/CKC/AKC English page: American Pit Bull Terrier and Patterdale Terrier (UKC only), Majorca Shepherd (FCI standard only in FR/DE/ES)). 7 rare FCI-only hounds have no fun fact (their standards have no history section). Left for v2: auto classes outside the catalog (the six Indian breeds) once v2's class list is known. Majorca Shepherd written from the Spanish FCI standard and signed off (397 / 416 verified). Care tips: 296 AKC breeds + 13 non-AKC breeds from Royal / Canadian Kennel Club pages (2026-12-29); the other 90 non-AKC breeds are FCI-only (no care or health text). Health watchlist: 296 AKC breeds + Smooth Collie (CKC: eye anomaly, MDR1); the other club pages name no breed conditions. D-038: Indian breeds show "more info coming soon" (no trusted source); Pit Bull / Patterdale stay drafts (UKC only). | **Required with every model release (D-013):** facts for ≥ 90% of model classes, each with ≥ 4 facts + 1 fun fact; `breed_facts check` and `install_model` print the coverage gap. **Content plan (retention):** per breed ~8–10 sourced fun facts, traits, care tips, health watchlist; plus ~365 general dog facts for daily rotation. **How:** after installing the new model, run `fact_sources autofill --all` (cached, 2 s/request; FCI ~350 breeds, RKC ~220), then the same writing + review loop as batch 1. Health issues need vet sources (VetCompass/RVC, OFA; UC Davis VGL blocks automated requests, 403). UKC is cited by hand only (robots.txt reserves AI use). Expect ~20–40 rare breeds without a trusted source ("more info coming soon").
| 1 | Daily breed fun fact on the Today tab | Free (daily) | 🟡 | Picker done: `breedFunFactForDay` (`lib/daily/daily.ts`, weighted by breed shares, designer crosses via parents). UI later. Old note: | Needs a fun-fact set per breed (D-011). Rotation: weighted by the dog's breed shares, then the general pool; no repeats (seen ids in local storage) |
| 2 | Health log: weight trend chart, vet visit notes | Premium | ⬜ | Local storage; versioned keys |
| 2 | Reminders: vaccines, flea/tick, heartworm, check-ups | Premium | ⬜ | expo-notifications (local), no server |
| later | Remote push (new recipes, family sharing, announcements) via Expo Push + Supabase Edge Function; Firebase project only for Android FCM credentials | n/a | ⬜ | D-018 (planned). Needs accounts first |
| 2 | PDF export "share with your vet" | Premium | ⬜ | |
| 2b | Meal guide: easy treat/topper recipes (3–5 ingredients, <20 min, photo, storage, tags) in the Food Guide tab | Free (5 + recipe of the week) / Premium (full library) | ⬜ | D-010. Not complete diets; "ask your vet" for homemade diets |
| 2b | Recipe safety test: every ingredient checked against `lib/data/foods.ts` | n/a | ✅ | D-019. Python validator reads `foods.ts` (safe only) + app test `tests/recipes.test.ts` re-checks the built JSON |
| 2b | Sources on every food-safety item (`lib/data/foods.ts`, 42 items) + trusted food/recipe site list + test | Free (safety) | ✅ | D-015. Done session 7: each item cites 1–2 opened-and-checked pages (AKC, ASPCA, Pet Poison Helpline, Merck, FDA); list in `lib/data/foodSources.ts`; `tests/foods.test.ts`; Food Guide shows source links; audit trail `docs/research/food_sources_2026-12-21.json`. **2026-12-21: 42 → 104 items** (62 from AKC "Can dogs eat X?" pages, evidence-checked; audit `docs/research/food_sources_akc_2026-12-21.json`); 40 safe / 41 caution / 23 toxic |
| 2b | Personalized treat portions (≤ 10% of daily calories, from the calorie estimate) | Premium | ⬜ | Uses `lib/data/nutrition.ts` |
| 2b | Vet review of recipe content before launch | n/a | ✅ | Not required (owner, D-037): every recipe shows `RECIPE_NOTE` (dogs differ, allergies, ask your vet) + Terms of Use. Don't market as "vet-reviewed" |
| 2b | **"Try this meal today"**: daily personalized topper/treat suggestion + recipe + image on the Today tab and Food Guide (picked on-device from profile: size, life stage, tags, season; no repeats for a year) | Premium | ⬜ | D-014, D-016. Launch at ~100 recipes; needs the recipe data model first |
| 2b | **Daily dog facts**: one general dog fact per day, each citing a trusted page (data only; UI provisional) | Free | 🟡 | D-020. **481 facts, all evidence-checked** (2026-12-21): `ml/dog_facts/` (reading list `pages.txt` = 143 AKC expert-advice articles, `facts/*.json`), `python -m kyd_ml.dog_facts fetch/check/build/stats`, `assets/data/dog_facts.json`, `lib/facts/dailyFacts.ts` (`factForDay`), `tests/dogFacts.test.ts`. Topics: health 76, body 70, behavior 66, senses 64, mind 61, communication 52, puppies 40, history 36, care 16. Next: Today-tab card; more sources (vet schools, Merck, papers) to widen beyond AKC |
| 2c | **Do & don't: how to treat a dog** (**free, full: D-029**) — what dogs like / dislike and how owner behavior affects them, good and bad (hitting / physical punishment, yelling and harsh voice tone, staring, hugging, teasing, sudden handling vs. calm voice, praise, predictable routine, reading body language, consent-based petting); each item = do/don't + why (effect on the dog) + trusted source | Free (proposal: welfare info is never paywalled, like safety) | 🟡 | D-021. **506 items (329 do / 177 don't) from 6 sources, all evidence-checked + reviewed** (2026-12-21): AKC 290 (incl. tips), Humane World 107, ASPCA 63, AVSAB 59, RSPCA 57, Merck 44 (items + tips by source); 211 pages. Topics: routine/home 76, training approach 65, vet/care 50, play 47, stress/fear 42, body language 38, handling 37, socialization 28, gear 26, kids 25, punishment 25, greetings 24, voice 23. UI TBD |
| 2d | **What is my dog telling me?**: dog behaviours → what they usually mean, what to look for, what to do, when to call the vet | Free (owner, 2026-12-31; how much is free overall gets revisited later) | 🟡 | **186 cards, owner signed off 2026-12-31**, built to `assets/data/dog_signals.json`; app side in `lib/signals/` (filter, search, safety check) + tests, over-the-air entry, `dog_signals: 'full'` in the plan. Source: `ml/dog_signals/`. Left: screen (with the UI phase), links to body-language do & don'ts, drawings |
| 2c | **Training tips** — humane, reward-based basics: name, sit/down/stay, recall, loose-leash walking, house training, crate, socialization, handling, and fixing common problems (jumping, nipping, chewing, barking, pulling, separation stress); puppy vs. adult; short steps + common mistakes | Free (tip of the day) / Premium (all tips + programs), D-029 |  🟡 | D-021. **114 tips, all evidence-checked + reviewed**: 31 goals (rewards basics 9, house training 8, handling/grooming 7, barking 6, leash 6, play 6, socialization 6, …); puppy 105 / adult 95 / senior 59. Validator blocks aversive methods outside "don't" items. `python -m kyd_ml.behavior_guide`, `assets/data/behavior_guide.json` (383 KB), `lib/behavior/`. UI TBD |
| 2b | Recipe dataset: **400+ recipes** in batches (~100 to launch daily suggestions), structured pipeline like `ml/breed_facts` (ingredients → `foods.ts`, kcal/serving, life stage, tags, season, sources, **image + source/license**) | n/a | 🟡 | D-014, D-015, D-016. Images: own / commercially licensed / labeled AI illustrations; thumbnails bundled, full images from a static CDN. Vet review per base recipe. **Format + validator done (D-019):** `ml/recipes/` (README, `ingredients.json` = 16 safe foods + water), `python -m kyd_ml.recipes check/build/stats`, `lib/recipes/` (types, `treatPortion` 10% budget, `imageCredit`), **405 drafts — 400+ target reached** (batches 1–4, 2026-12-21; each with `image_prompt`; 245 treats / 103 toppers / 57 special meals; puppy 64, senior 373, sensitive_stomach 20, training 35, birthday 15, summer 118, winter 53). Ingredients: 42 + water; calories: **42 / 42 from USDA FDC (SR Legacy, done 2026-12-23)**; key in git-ignored `.env.local`. **Images (D-031):** cute AI illustrations, own style; **style A (soft storybook) chosen**; all 405 prompts in `ml/recipes/prompts_style_A.md` (8 batches of ≤ 50); **all 405 generated in Google Flow (2026-12-25)** → `ml/recipes/images_raw/<id>.jpg` (Flow names matched to ids by title/prompt words + visual check of ~110 generic names; original names in `_original_names.json`; watermelon-blueberry redone). Flow terms: Google claims no ownership of generated content (support.google.com/flow/answer/16353333); owner to state plan (free/paid) + date. Owner: free Flow plan, made 2026-12-25. **App-size images + `image` records done (D-036, 2026-12-29):** 640 px WebP (12.2 MB total, avg 30 KB) in `ml/dist/content/images/recipes/`, downloaded on demand, never bundled. **All 405 verified (owner sign-off 2026-12-29)** → `assets/data/recipes.json` (405 recipes, 865 KB). Vet review before launch still open. Featured recipe every 3 days: `recipeForPeriod` in `lib/daily/daily.ts` (UI not built) |
| 2b | Remote content: recipe JSON + images, cached on the phone; starter set bundled for offline | n/a | ⬜ | Superseded by the backend milestone below (D-022/D-027): content files on Cloudflare under our own domain, not Supabase Storage |
| 3 | Breed-based care plan (exercise, grooming, diet by breed mix, size, age) → feeds the checklist | Premium | ⬜ | Needs breed profile fields for all trained breeds |
| 3 | Breed health watchlist: **condition names free** (D-029); age-based check-up plan, recommended tests, reminders premium | Free / Premium | ⬜ | General info + "ask your vet"; never diagnostic |
| 3 | **Health check-up guide by age (planned 2026-12-25; design not ready):** what check-ups and tests are recommended at the dog's age / life stage (puppy series, young adult, mature adult, senior: e.g. how often to see the vet, vaccines, dental, blood/urine tests), plus the **common signs to watch for at that age** and when they mean "see your vet"; merged with the breed's recommended tests (`lib/health/`). **Age updates itself:** the profile already stores a birth date (`lib/dog.ts`), so age and life stage move on by themselves; add year-change events (birthday, entering a new life stage, e.g. "now a senior") that refresh the plan and can trigger a reminder | Proposal: urgent warning signs free (safety), full age plan + reminders premium (matches D-029) | ⬜ | Data first, same pipeline as seasonal (D-026): items grounded in trusted vet pages (e.g. AAHA life-stage guidelines, WSAVA vaccination guidelines, AVMA, Merck, vet schools) with word-for-word evidence, own-words text, never diagnostic, "ask your vet". Senior age depends on size (giant breeds earlier): use weight / breed size. Screens last |
| 3 | Full breed profiles (history, temperament, training tips) | Premium | ⬜ | Content work; source/licence per text |
| 4 | Puppy adult-size estimate from the breed mix | Premium | ⬜ | Show as a range, not a promise |
| 4 | Multiple dogs | Premium | ⬜ | Storage shape change → bump keys / migration |
| 5 | Paywall + subscriptions (RevenueCat), 7-day trial, monthly + yearly | n/a | ⬜ | Needs bundle IDs, store accounts, dev build |
| 1 | Save cards to own lists + notes (facts, tips, recipes, care tips) | Premium | ⬜ | D-029. Uses the `favorites` table (sync) / local storage; free users read today's card but can't save |
| 4 | **"What dog would you be?" quiz** (~6 questions → one of ~40–60 breeds via trait levels; style A breed illustration + sourced facts; shareable card; "just for fun") | Free | 🟡 | D-032 (replaces the face-scan idea). **Data + logic done (2026-12-24):** `lib/quiz/quiz.json` (6 questions: energy, trainability, barking, grooming, shedding, size; 52 result breeds, one per distinct trait profile, from 71 popular candidates), `lib/quiz/dogQuiz.ts` (`matchQuiz`: weighted distance to breed_facts levels, stable tie-break, 2 "also like"), `tests/quiz.test.ts` (all 729 answer sets checked: every breed reachable). Illustration prompts: `python -m kyd_ml.quiz_images` → `ml/quiz/prompts_style_A.md` (52); owner generated all 52 (Google Flow, 2026-12-30), reviewed (breed look + prompt colour, no text) → `ml/quiz/images_raw/<id>.jpg`; `content_images build --set quiz --records` → 52 WebP (1.5 MB) + `assets/data/quiz_images.json`, lookup `lib/quiz/quizImages.ts` (`quizImageUri`, shown once `EXPO_PUBLIC_CONTENT_BASE_URL` is set). Next: quiz screen (last, UI provisional) |
| – | DNA-test affiliate link on scan result | Free | ⬜ | Non-subscription revenue (D-006) |
| later | AI chat assistant | Premium | ⬜ | Deferred: per-message cloud cost |
| later | Family sharing / cloud sync | Premium | ⬜ | Deferred: needs backend + accounts |

Never paywall: food safety guide, plant safety, seasonal safety, poison-control info, the scan disclaimer, do & don't, breed health condition names (D-029; enforced by `NEVER_PAYWALLED` + test).

## Milestone v2: real mixed-breed recognition
| Item | Status | Notes |
|---|---|---|
| Train soft-label model on DNA-labeled mixed-breed photos (+ Stanford Dogs) | ⬜ | See docs/BREED_MODEL.md |
| Fixed evaluation set and ship gate | ⬜ | Only ship if it beats the current model |

## Milestone: backend, accounts, over-the-air content (D-022, `docs/SYSTEM_DESIGN.md`)
| Item | Status | Notes |
|---|---|---|
| System design agreed | ✅ | Supabase; content = static versioned files + manifest; optional accounts; local-first sync |
| P0: `kyd_ml.publish` (check + build all → versioned .json + manifest in `ml/dist/content/`) | ✅ | D-027; 8 datasets, 2.4 MB; rebuilds are byte-identical |
| P0: `lib/content` loader (bundled baseline → manifest → sha256 → swap) + tests | ✅ | Pure TS + 6 tests; wiring to expo-file-system and screens in P1 |
| P0: SQL schema + RLS policies (`supabase/migrations/`) | ✅ | Parsed with the Postgres 18 parser; apply + RLS test with a 2nd account in P1 |
| P1: Supabase project + content bucket + EAS Update | 🟡 | Project created 2026-12-22 (us-east-2); URL + publishable key in `.env` → `lib/config.ts`. Schema + grants applied 2026-12-22; **RLS verified live: 24/24 checks** (`supabase/tests/rls_check.mjs`). Next: content on Cloudflare + publish upload, wire `lib/content`, EAS Update |
| P2 groundwork: sync engine (pure) + kv → rows migration + PostgREST client | 🟡 | `lib/sync/` (rows, engine, postgrest) + 6 unit tests (fake server). **Live 2-phone test passed 8/8** on the real project (2026-12-23, `supabase/tests/sync_live.mts`). Todo: server rule rejecting stale `updated_at`; SQLite LocalStore + wiring in P2. Not wired to screens (UI last) |
| P2: Auth (Apple/Google/magic link), kv → SQLite migration, sync, account deletion, privacy policy | ⬜ | Needs developer accounts, bundle ids |
| P3: RevenueCat entitlements, family sharing, photo backup, remote push | ⬜ | |

### Launch setup checklist (owner accounts; plan kept 2026-12-23, do later)
| Item | Status | Notes |
|---|---|---|
| App name final → bundle id (`com.<you>.<app>`, can't change after release) | ⬜ | Set in `app.json` (`ios.bundleIdentifier`, `android.package`). Shortlist (2026-12-30, web + domain checks only): **Dogsplained** (dogsplained.app free; note the "mansplained" root) or **Sniff & Tell** (sniffandtell.app free); backups Heckin', Belly Rub (.app free). Ruled out: Dogsy, Wagly, Barkly, Pawzy, Fetchly, Pupwise, Dogwise, Zoomies, Pupdate, Mlem, Pup Culture, Fur Real, Head Tilt (headtilt.app registered 2026-11), Muttsy (toy trademark). All .com taken. Before deciding: USPTO class 9 search |
| Apple Developer ($99/yr) + Google Play Console ($25 once) | ⬜ | Needed for sign-in keys, TestFlight, store listing |
| Domain (~$10–15/yr, Cloudflare Registrar) | ⬜ | SYSTEM_DESIGN "Domain and web pages" |
| Hosting on Cloudflare (free): `content.<domain>` (R2/Pages) + static site | ⬜ | Content URL must be our own domain before the first build that ships it |
| Web pages: privacy policy, support, account deletion, terms | ⬜ | Store requirements (Apple + Google; Google needs a web deletion link) |
| **Login (D-030):** Supabase Auth: email + password on, email confirmation on, min length 8, leaked-password check, secure email change | ⬜ | SYSTEM_DESIGN §2. Our own accounts; Supabase keeps only hashes |
| **Login:** Google OAuth client ids (iOS, Android + signing SHA-1, Web) in Google Cloud Console → Supabase Google provider | ⬜ | "Continue with Google"; needs bundle id + dev build |
| **Login:** Sign in with Apple (service id / key in Apple Developer) → Supabase Apple provider | ⬜ | Required on iOS when Google sign-in is offered (guideline 4.8) |
| **Email:** transactional provider account (e.g. Resend / Brevo / SES), domain verified; SPF + DKIM + DMARC in Cloudflare DNS | ⬜ | SYSTEM_DESIGN "Email". API key only in Supabase secrets |
| **Email:** Supabase Auth custom SMTP (`no-reply@<domain>`) + templates: confirm, reset password, email change, reauth | ⬜ | Built-in mailer is testing only (rate-limited) |
| **Email:** welcome email (Edge Function `welcome-email`, sent once on first confirmed account) + account-deleted email | ⬜ | Transactional only; marketing needs separate opt-in |
| **Email:** `support@` + `privacy@` via Cloudflare Email Routing → owner inbox; reply as `support@` (Gmail "Send mail as") | ⬜ | Support URL + address required by both stores |
| **Email:** in-app "Contact support" form → Edge Function `support` (reply-to user, app version, rate limit) + mailto fallback | ⬜ | UI last |
| **Payments:** Apple Paid Apps agreement + tax + bank; Google Play payments profile | ⬜ | Required before any paid product can be sold |
| **Payments:** subscription products (monthly + yearly, 7-day trial) in both stores | ⬜ | Prices TBD; apply for Apple Small Business Program (15% fee) |
| **Payments:** RevenueCat project, entitlement `premium`, public SDK keys in `.env`, webhook secret in Supabase secrets | ⬜ | SYSTEM_DESIGN §4 |
| Payments (optional, later): Stripe web checkout as an extra option where store rules allow | ⬜ | Not a replacement for in-app purchase; SYSTEM_DESIGN §4 |
| Supabase Pro (~$25/mo) at public launch | ⬜ | Backups, no pausing |
| Firebase project (only for the Android push credential) | ⬜ | P3, remote push only |

## Next steps: data queue (2026-12-21)
Owner: data first, all UI provisional. In order:
1. ~~Commit the session's work~~ done: `1ea772a` (owner).
2. ~~Do & don't + training tips~~ done: 506 + 114 from AKC, Merck, Humane World, RSPCA, ASPCA, AVSAB (dacvb.org
   blocks bots; cite by hand).
3. ~~ASPCA toxic / non-toxic plants list~~ done (D-023): 985 plants (416 toxic, 174 with serious signs; 569 non-toxic,
   10 of them toxic to cats). Data only; UI to come (Food tab → Safety guide?).
4. ~~Breed health watchlist~~ done (D-024, AKC): 297 breeds, 241 with a watchlist (1,089 conditions, evidence-checked
   + reviewed), club-recommended tests for 202 breeds (all explained). Vet sources (OFA, RVC VetCompass, Merck) later
   to confirm and add how common each condition is; need those domains allowed.
5. Breed facts at scale for the next model's ~392 classes (drafts from FCI/RKC/CKC/AKC standards).
6. Widen daily dog fact sources beyond AKC (Merck, vet schools, papers).
7. Care guides: ~~per-breed care tips~~ done (D-025): 1,989 tips for 296 breeds (grooming 678, exercise 615,
   training 582 reward-based, nutrition 114 vet-safe). Seasonal safety (D-026): 402 items (heat 43, cold 61, water 37, pests 30,
   garden 19, noise 25, disaster 34, outdoors 30, holidays 123; 16 urgent signs), every month covered, Southern
   Hemisphere shift + Easter/Thanksgiving dates in `lib/seasonal/`.
   Exercise by size/age dropped (covered); puppy milestones after the profile UI.

Blocked on the owner: USDA `FDC_API_KEY` (31 ingredient calories → all 405 recipes); recipe image route
(leaning AI illustrations; 405 prompts ready); vet reviewer for recipes; APBT + Patterdale via UKC by hand.

## Known issues / open questions

**Breed facts: open items (owner: keep tracked, 2026-12-23)**
- *Wording to confirm:* Keeshond origin ("Netherlands; FCI groups it with the German Spitz"); Akita "unchanged for
  centuries" (RKC) vs FCI crossbreeding history, both kept with their sources.
- *Left out on purpose:* Tibetan Mastiff 1950 dog culls history (sensitive); Bull Terrier / Boston Terrier sizes
  (Boston: cached AKC height looks wrong).
- *Fun facts that are really care tips:* Doberman, English Bulldog (pools, air conditioning, first-time owners).
- *Thin sources (AKC only):* American Bulldog, Treeing Walker, Plott, Redbone; APBT still a draft (UKC by hand).
- *Mixed-coat entries:* Dachshund grooming (smooth vs long coat); Xoloitzcuintli size covers all three varieties.
- *Lifespan:* AKC for now; replace with vet data (VetCompass) when that source is added.
- The ImageNet class list lacks some popular US breeds (e.g. Australian Shepherd, Cavapoo-type doodles,
  American Pit Bull Terrier as a named class). These need the fine-tuned model.
- `expo-doctor`: 18/20 pass; the 2 failures were network-only (sandbox couldn't reach exp.host). Re-run with network.
