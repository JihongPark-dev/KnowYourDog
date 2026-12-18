# ml/: breed model pipeline

Builds a training set from several open dog datasets, fine-tunes a breed classifier, and installs it in the app.
Design and rationale: [`docs/BREED_MODEL.md`](../docs/BREED_MODEL.md). Dataset policy: DECISIONS D-008 (all sources except Chinese).

```
kyd_ml/taxonomy.py        canonical breed list; maps every source's labels to one id (single source of truth)
kyd_ml/sources.py         Stanford Dogs, Oxford-IIIT Pet, FCI 356, dog.ceo, Wikimedia (download + iterate)
kyd_ml/download.py        download raw sources → data/raw/
kyd_ml/fetch_wikimedia.py fill thin/missing breeds with free-licensed Commons photos (+ license sidecars)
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
.venv/bin/python -m kyd_ml.train --clean            # needs a GPU to be practical
.venv/bin/python -m unittest discover -s tests      # taxonomy tests
```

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
