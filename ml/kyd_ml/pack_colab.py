"""
Pack the code Colab needs into one zip, for uploading to Google Drive (no GitHub needed).

    python -m kyd_ml.pack_colab            # → ml/dist/KnowYourDog-colab.zip

Upload the zip to `My Drive/know-your-dog/` (same folder the notebook uses). The notebook's Setup cell unzips it.
Includes uncommitted changes. Leaves out data, exports, virtualenvs and caches (the datasets live on Drive).
"""
from __future__ import annotations

import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "ml" / "dist" / "KnowYourDog-colab.zip"

# Everything the dataset + training steps read (kyd_ml.taxonomy also reads breeds.ts and the ImageNet labels).
INCLUDE = [
    "ml/kyd_ml/*.py",
    "ml/requirements.txt",
    "ml/train_colab.ipynb",
    "lib/breed/breeds.ts",
    "assets/models/labels_mobilenet_quant_v1_224.txt",
]


def files() -> list[Path]:
    out: list[Path] = []
    for pattern in INCLUDE:
        hits = sorted(REPO.glob(pattern))
        if not hits:
            raise SystemExit(f"missing: {pattern}")
        out += hits
    return out


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fs = files()
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for f in fs:
            z.write(f, f"KnowYourDog/{f.relative_to(REPO).as_posix()}")
    print(f"wrote {OUT.relative_to(REPO)} ({len(fs)} files, {OUT.stat().st_size // 1024} KB)")
    print("upload it to Google Drive: My Drive/know-your-dog/  (replace the old one), then run the notebook's Setup cell")


if __name__ == "__main__":
    main()
