# ml/: breed model pipeline

Builds a training set from several open dog datasets, fine-tunes a breed classifier, and installs it in the app.
Design and rationale: [`docs/BREED_MODEL.md`](../docs/BREED_MODEL.md). Dataset policy: DECISIONS D-008 (all sources except Chinese).

```
kyd_ml/taxonomy.py        canonical breed list; maps every source's labels to one id (single source of truth)
kyd_ml/sources.py         Stanford Dogs, Oxford-IIIT Pet, FCI 356, dog.ceo, Wikimedia (download + iterate)
kyd_ml/download.py        download raw sources → data/raw/
kyd_ml/fetch_wikimedia.py fill thin/missing breeds (all 416 catalog breeds) with Commons photos: CC0/PD/CC BY/BY-SA only (+ license sidecars)
kyd_ml/teacher.py         DINOv2 teacher for distillation (D-035): embeddings + linear head → soft labels for train.py
kyd_ml/build_manifest.py  dedupe (md5 + perceptual hash), map labels, split 80/10/10 → data/manifest.csv, report.md
kyd_ml/train.py           EfficientNetV2-B0 fine-tune, class-balanced; eval report; TFLite export → export/
kyd_ml/install_model.py   copy export/ into assets/models/ and switch the app to it
train_colab.ipynb         runs the whole pipeline on a free Colab GPU
```

## Quick start (Colab, recommended)
Open `train_colab.ipynb` in Colab with a GPU runtime and run all cells. Set `USE_DRIVE` in the first cell: `True` keeps data on Google Drive (resumable), `False` uses Colab's temporary disk (no Drive access, restart from scratch on disconnect). For the private repo, add a `GH_TOKEN` secret (fine-grained, Contents: read-only).
Then download `breed_model.tflite` + `breed_labels.json` and run locally:
```bash
ml/.venv/bin/python -m kyd_ml.install_model --from ~/Downloads   # run from ml/
npx expo start                                                    # no new dev build needed
```

## Local
```bash
python3 -m venv ml/.venv && ml/.venv/bin/pip install -r ml/requirements.txt   # + tensorflow to train
cd ml
.venv/bin/python -m kyd_ml.download                  # ~8 GB
.venv/bin/python -m kyd_ml.build_manifest
KYD_CONTACT=<url-or-email> .venv/bin/python -m kyd_ml.fetch_wikimedia --target 200
.venv/bin/python -m kyd_ml.build_manifest
.venv/bin/python -m kyd_ml.train --prepare-only --clean              # classes (≥ 15 photos, D-035) → export/classes.json
.venv/bin/python -m kyd_ml.teacher                                   # DINOv2 teacher (PyTorch, GPU) → export/teacher_probs.npz
.venv/bin/python -m kyd_ml.train --clean --resume --mixed-precision --backbone s --teacher   # GPU; continues after a disconnect
.venv/bin/python -m kyd_ml.train --export-only     # eval + TFLite from the best checkpoint so far (PARTIAL if unfinished)
.venv/bin/python -m unittest discover -s tests      # taxonomy tests
```

## Colab without GitHub
1. On your computer: `cd ml && .venv/bin/python -m kyd_ml.pack_colab` → `ml/dist/KnowYourDog-colab.json`
   (a plain-text bundle, because zip uploads can be blocked; training code + `lib/breed/breeds.ts` + ImageNet labels;
   includes uncommitted changes). `--zip` writes `KnowYourDog-colab.zip` instead, if zip uploads are allowed.
2. Upload it to Google Drive `My Drive/know-your-dog/` (replace the old one whenever the code changes).
3. Open `train_colab.ipynb` in Colab. **Run Step 1 (Setup) every time you connect**, then the step you need.
   Setup uses the newest bundle, .json or .zip (Drive or 📁 Files panel), checks its sha256, and falls back to
   GitHub only if there is none.

## Interrupted training (Colab GPU limit)
Progress is saved to `export/` after every epoch: `last.weights.h5`, `best.weights.h5` (best validation accuracy)
and `train_state.json` (classes, settings, epochs done). In Colab, `export/` is on Google Drive (`USE_DRIVE = True`).
- **Continue:** run the same train command with `--resume`; it picks up at the next epoch with the saved classes and
  settings (pass larger `--epochs-ft` to train longer).
- **Ship what you have:** `--export-only` evaluates and exports the best checkpoint. It's a usable model; the
  eval report marks it PARTIAL. Check top-1/top-3 before installing.
- Without `--resume`, a run starts fresh and deletes the old checkpoints.
- An epoch interrupted halfway is lost (only whole epochs are saved).
- A `best.keras` from the old script (before resume support) is picked up by `--resume` / `--export-only`:
  the head phase counts as done and fine-tuning continues from it. Pass the same `--clean --img` as that run.

## Adding a breed
1. Add it to `_EXTRA` (or `_DESIGNER` for crosses) in `kyd_ml/taxonomy.py` with aliases and a Commons category.
2. `fetch_wikimedia --breeds <id>`, rebuild the manifest, check `data/report.md`, retrain.
3. Optional: add a profile row to `lib/breed/breeds.ts` so the app shows group/size/energy/blurb.
   Breeds without a profile show only their name. Note that `breeds.ts` row order is tied to the ImageNet model,
   so append profiles for new breeds in a separate list rather than inserting rows.

## Gotchas (learned the hard way)
- Keep augmentation out of the model: Keras random layers export ops that TFLite can't run.
- Export via `keras.export.ExportArchive` with a fixed `[1,H,W,3]` signature. `from_concrete_functions`
  silently dropped the weights (NaN output).
- Pass `model.compile(optimizer=…, loss=…, metrics=…)` as keywords; the third positional arg is `loss_weights`.
- dog.ceo re-hosts Stanford Dogs photos. De-duplication runs *before* splitting so test photos don't leak into training.
- Wikimedia rate-limits aggressively; the fetcher backs off automatically, so a full run takes a while.

## Publishing content (D-022 / D-027)
`.venv/bin/python -m kyd_ml.publish` runs every dataset's `check` and `build` (stops if any fails), then writes
versioned files and `manifest.json` to `ml/dist/content/` (git-ignored). Upload to the CDN comes in P1. The dataset
list and formats are in `lib/content/formats.json`; add a dataset there when you add one to `assets/data/`.
