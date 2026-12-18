# Decision Log

Append-only. Each entry: context → decision → consequences. To reverse a decision, add a new entry that
supersedes the old one (don't edit history).

---

## D-001: React Native with Expo for iOS + Android (2026-12-17)
**Context:** Need a single codebase for both platforms.
**Decision:** React Native via Expo (SDK 58), Expo Router, TypeScript.
**Consequences:** Native ML libs require dev builds (not Expo Go). EAS handles builds/OTA updates.

## D-002: On-device inference, local-first storage, no backend (2026-12-17)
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
