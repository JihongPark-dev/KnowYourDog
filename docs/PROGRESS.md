# Progress

Status legend: ✅ done · 🟡 in progress / partially verified · ⬜ not started

_Last updated: 2026-12-19 (session 3)_

## Milestone v1: MVP (on-device, local-only)
| Item | Status | Notes |
|---|---|---|
| Expo SDK 58 project (TS, Expo Router, tabs) | ✅ | Node ≥ 22.13 required |
| Today tab: dog name, meal/walk/play checklist, per-day log, routine settings | ✅ | Persists via expo-sqlite kv-store; resets daily by date key |
| Food Guide tab: food safety list (toxic / caution / safe), search + filter | ✅ | 42 items in `lib/data/foods.ts` |
| Calorie estimate (RER × factor), lb/kg | ✅ | `lib/data/nutrition.ts` |
| Breed Scan UI: camera/upload, square crop, donut chart, legend, breed cards, disclaimer | ✅ | |
| Breed engine: TFLite MobileNet v1 (ImageNet, 118 dog classes) | 🟡 | Bundles OK; **not yet run on a real device**. Verify preprocessing and index offset on device |
| Demo classifier fallback (Expo Go / web) | ✅ | Clearly labeled "Demo result" |
| "No dog found" handling | ✅ | Threshold `minDogConfidence = 0.2`; tune on real photos |
| Unit tests for postprocessing | ✅ | `npm test` |
| App icon, splash, branding | ⬜ | Still Expo template assets |
| Bundle IDs, EAS config (`eas.json`) | ⬜ | Needs owner's choice of bundle id / Apple team |
| Lint setup (`expo lint`) | ⬜ | Not configured yet |
| Save scan history | ⬜ | `KEYS.scans` reserved in `lib/storage.ts` |
| Reminders (local notifications) | ⬜ | expo-notifications, no server |

## Milestone v1.x: better model and DNA data collection
| Item | Status | Notes |
|---|---|---|
| Dataset pipeline (5 sources, unified taxonomy, dedupe, license manifest) | ✅ | `ml/`; verified on a sample |
| Wikimedia fetcher for missing breeds (Coton, Havanese, doodles…) | ✅ | Category lookup with dog-category check; rate-limited |
| Training script + Colab notebook (EfficientNetV2-B0, class-balanced) | 🟡 | Smoke-tested locally; **full run on Colab pending** |
| App support for a fine-tuned model (ImageNet gate + custom model, designer crosses) | 🟡 | Bundles with a model installed; on-device check pending |
| Breed profiles (group/size/energy/blurb) for non-ImageNet breeds | ⬜ | New breeds show only their name for now |
| Photo-quality check (blur, darkness, dog too small) | ⬜ | Suggested after owner testing |
| Dog detection and crop before classification | ⬜ | Improves accuracy on full-body or busy photos |
| "Add your DNA test results" feature (Embark / Wisdom Panel) | ⬜ | Placeholder card already in `scan.tsx`. Main source of mixed-breed labels |
| Opt-in photo sharing for model improvement | ⬜ | Off by default; strip EXIF; deletion support |
| Remote model updates (download newer .tflite) | ⬜ | `loadTensorflowModel({ url })` supports this |

## Milestone v1.5: Premium (freemium subscription, see D-009)
Build in this order. Everything stays on-device (local storage + local notifications, no backend).
| # | Item | Tier | Status | Notes |
|---|---|---|---|---|
| 1 | Shareable scan result card (image export + share sheet) | Free | 🟡 | `components/ShareResult.tsx`; react-native-view-shot + expo-sharing (**needs a new dev build**). Hidden for demo results. On-device check pending |
| 1 | Scan limits (about 3 scans or 1 dog) + scan history storage | Free / Premium | ⬜ | `KEYS.scans` reserved in `lib/storage.ts` |
| 1 | Daily breed fun fact on the Today tab | Free | ⬜ | Needs a fun-fact set per breed |
| 2 | Health log: weight trend chart, vet visit notes | Premium | ⬜ | Local storage; versioned keys |
| 2 | Reminders: vaccines, flea/tick, heartworm, check-ups | Premium | ⬜ | expo-notifications (local), no server |
| 2 | PDF export "share with your vet" | Premium | ⬜ | |
| 2b | Meal guide: easy treat/topper recipes (3–5 ingredients, <20 min, photo, storage, tags) in the Food Guide tab | Free (5 + recipe of the week) / Premium (full library) | ⬜ | D-010. Not complete diets; "ask your vet" for homemade diets |
| 2b | Recipe safety test: every ingredient checked against `lib/data/foods.ts` | n/a | ⬜ | Unit test blocks toxic/caution ingredients |
| 2b | Personalized treat portions (≤ 10% of daily calories, from the calorie estimate) | Premium | ⬜ | Uses `lib/data/nutrition.ts` |
| 2b | Vet review of recipe content before launch | n/a | ⬜ | Needs a reviewer; marketing: "vet-reviewed" |
| 3 | Breed-based care plan (exercise, grooming, diet by breed mix, size, age) → feeds the checklist | Premium | ⬜ | Needs breed profile fields for all trained breeds |
| 3 | Breed health watchlist with age-based check-up prompts | Premium | ⬜ | General info + "ask your vet"; never diagnostic |
| 3 | Full breed profiles (history, temperament, training tips) | Premium | ⬜ | Content work; source/licence per text |
| 4 | Puppy adult-size estimate from the breed mix | Premium | ⬜ | Show as a range, not a promise |
| 4 | Multiple dogs | Premium | ⬜ | Storage shape change → bump keys / migration |
| 5 | Paywall + subscriptions (RevenueCat), 7-day trial, monthly + yearly | n/a | ⬜ | Needs bundle IDs, store accounts, dev build |
| – | DNA-test affiliate link on scan result | Free | ⬜ | Non-subscription revenue (D-006) |
| later | AI chat assistant | Premium | ⬜ | Deferred: per-message cloud cost |
| later | Family sharing / cloud sync | Premium | ⬜ | Deferred: needs backend + accounts |

Never paywall: food safety guide, poison-control info, the scan disclaimer.

## Milestone v2: real mixed-breed recognition
| Item | Status | Notes |
|---|---|---|
| Train soft-label model on DNA-labeled mixed-breed photos (+ Stanford Dogs) | ⬜ | See docs/BREED_MODEL.md |
| Fixed evaluation set and ship gate | ⬜ | Only ship if it beats the current model |
| Accounts and cloud sync (Supabase/Firebase free tier) | ⬜ | Only if needed |

## Known issues / open questions
- The ImageNet class list lacks some popular US breeds (e.g. Australian Shepherd, Cavapoo-type doodles,
  American Pit Bull Terrier as a named class). These need the fine-tuned model.
- `expo-doctor`: 18/20 pass; the 2 failures were network-only (sandbox couldn't reach exp.host). Re-run with network.
