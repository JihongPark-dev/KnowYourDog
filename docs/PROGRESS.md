# Progress

Status legend: ✅ done · 🟡 in progress / partially verified · ⬜ not started

_Last updated: 2026-12-17 (session 2)_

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
