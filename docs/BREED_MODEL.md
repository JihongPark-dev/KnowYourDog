# Breed Scan: Model Design

## Current pipeline (v1)
```
photo (picker, square crop)
  → ImageManipulator resize 224×224 → JPEG base64 → jpeg-js decode → RGB uint8 [1,224,224,3]
  → MobileNet v1 quant (TFLite, on-device) → uint8[1001] softmax (scale 1/256)
  → postprocess (lib/breed/postprocess.ts):
       take indices 152..269 (118 dog classes; index 0 = "background")
       dogMass = sum → if < 0.2 → "no dog found"
       renormalize over dog classes → top ≤ 4 slices with share ≥ 8% → remainder = "Other breeds"
  → donut chart + breed cards (lib/breed/breeds.ts profiles)
```
- Model: `assets/models/mobilenet_v1_1.0_224_quant.tflite` (4.3 MB, Apache-2.0, Google).
- Labels: `assets/models/labels_mobilenet_quant_v1_224.txt` (1001 lines). Breed order is mirrored in `breeds.ts`.
- Fallback: `DemoBreedClassifier` when the native module is missing (Expo Go/web).
- Tunables: `POSTPROCESS` in `postprocess.ts`.

**Not yet verified on a device**: input normalization (raw 0..255 uint8 is correct for this quant model),
output scale, and the class-index offset. Test on known purebred photos in the first dev build.

## Fine-tuned model pipeline (built 2026-12-17, see ml/README.md)
```
photo → ImageNet MobileNet (gate: dog mass ≥ 0.2, else "no dog")
      → fine-tuned EfficientNetV2-B0 (float16 TFLite, float32 input 0..255, [1,260,260,3]) → softmax over N breeds
      → toShares() → donut
```
- Data: Stanford Dogs + Oxford-IIIT Pet + FCI 356 + dog.ceo + Wikimedia Commons, merged through one taxonomy
  (`ml/kyd_ml/taxonomy.py`: ~390 classes, including designer crosses like Maltipoo and Goldendoodle shown as "A cross of X × Y").
- De-duplication by md5 + perceptual hash *before* the deterministic 80/10/10 split (dog.ceo re-hosts Stanford).
- Class balance: per-class cap (600) + 1/√n class weights; breeds with < 60 training images aren't trained yet.
- Optional `--clean` pass drops non-dog photos using an ImageNet model.
- Eval report lists the most-confused pairs, which is where to look for Maltese / Coton / Bichon / Havanese.
- **Status:** pipeline verified end to end on a tiny sample (2 breeds, 21 Wikimedia photos): training, eval,
  TFLite export (matches Keras to within 1e-4), install, and app bundling. **The full training run hasn't happened yet**
  (needs Colab). The float32-input path hasn't been tested on a device yet.

## Why this isn't "real" mixed-breed detection yet
The model was trained on single-label purebred photos. On a mixed dog its probability mass spreads across
visually similar breeds. Sometimes that matches the parents and sometimes it doesn't. True mixed-breed recognition
needs **photos labeled with DNA breed percentages**.

## Roadmap
### v1.x: better base model (no new data)
- Swap to EfficientNet-Lite0/4 or MobileNetV3 (ImageNet-only weights, Google, US).
- Fine-tune on **Stanford Dogs** (120 breeds, US) for better purebred accuracy.
- Add a dog detector and crop step.
- Ship model updates remotely: `loadTensorflowModel({ url })` + version check.

### v1.x: data collection (no "is this correct?" prompt, see D-005)
- **DNA results import**: the user enters or uploads Embark / Wisdom Panel percentages → stored with the photo.
  Shown to the user as "Photo scan vs. DNA" (fun comparison).
- **Opt-in sharing** toggle (off by default). Upload the cropped dog only, strip EXIF/GPS, support deletion.
  Disclose in the App Store and Google Play privacy labels.
- Prefer uploading photos where the model was uncertain or that have DNA labels (keeps storage cost tiny).

### v2: soft-label mixed-breed model
- Targets = DNA percentage vectors; loss = KL divergence / soft cross-entropy (sigmoid multi-label is an alternative).
- Train on Stanford Dogs (one-hot) + DNA-labeled user photos (soft).
- Expand the class list beyond ImageNet (e.g. Australian Shepherd, American Pit Bull Terrier, Cane Corso) and
  add an explicit "village dog / other" class.
- Keep a **fixed eval set** (with DNA labels) and only ship a new model if it beats the current one.
- Balance training classes (Labradors and Goldens will dominate).

## Dataset policy (see DECISIONS D-008: only Chinese sources excluded)
| Dataset | Origin | Allowed |
|---|---|---|
| ImageNet-1k | US | ✅ |
| Stanford Dogs | US | ✅ |
| Kaggle Dog Breed Identification | US (built from ImageNet) | ✅ |
| AI Hub pet datasets | South Korea | ✅ origin; check access terms |
| Oxford-IIIT Pet | UK | ✅ |
| FCI 356-breed set, dog.ceo images | not stated | ✅ (D-008) |
| Tsinghua Dogs | China | ❌ |
| PetFinder.my | Malaysia | ✅ (D-008) |

### Candidate sources to cover breeds missing from ImageNet (researched 2026-12-17)
| Source | Coverage | License | Origin | Notes |
|---|---|---|---|---|
| Oxford-IIIT Pet | 25 dog breeds (~200/breed); adds Havanese, Shiba Inu, American Pit Bull Terrier, American Bulldog | CC BY-SA 4.0 | UK ✅ | Easy win |
| [AtharvaTaras/Dog-Breeds-Dataset](https://github.com/AtharvaTaras/Dog-Breeds-Dataset) | 356 FCI breeds, **35 images/breed**, 2–7% duplicates; has Coton, Bichon, Aussie | CC-BY-4.0 (collection) | **not stated** | Too few photos per breed to use alone; image sources not stated |
| [dog.ceo images](https://github.com/jigsawpieces/dog-api-images) | Stanford Dogs + user PRs; has Coton, Havanese, Bichon, Aussie, Labradoodle, Cavapoo, Cockapoo; no Maltipoo | GPL-3.0 (repo) | not stated | Photos per breed unknown; GPL on images is legally unclear |
| Wikimedia Commons breed categories | Most recognized breeds | Per-image CC/PD | US (Wikimedia Foundation) | Cleanest licensing; needs a scraper + per-image license manifest |
| Petfinder API | Very large, US shelters, includes mixes ("Maltese Mix") | Check the API terms | US | Labels come from shelters and are noisy; ML use of photos not confirmed |
| Hugging Face `drzraf/petfinder-dogs` | unknown | unknown | unknown | Blocked by the corporate network proxy; check off-network |

Plan: Stanford Dogs + Oxford-IIIT as the base, add the missing breeds from Wikimedia Commons (plus the 356-breed set and dog.ceo
if their origin/license are accepted), keep a per-image `source`/`license` manifest, and target ≥200 photos per breed.

**Licensing:** ImageNet and Stanford Dogs images are research/non-commercial. Before a monetized release,
confirm the licensing position for weights trained on them, and favor consented user photos plus DNA-partner data.
