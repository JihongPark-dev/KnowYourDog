"""
Pack the code Colab needs into one file, for uploading to Google Drive (no GitHub needed).

    python -m kyd_ml.pack_colab            # → ml/dist/KnowYourDog-colab.json  (plain text, default)
    python -m kyd_ml.pack_colab --zip      # → ml/dist/KnowYourDog-colab.zip   (if zip uploads are allowed)

The .json is a plain-text bundle {"files": {"KnowYourDog/<path>": "<text>"}}, for computers where uploading
zip files is blocked. Upload it to `My Drive/know-your-dog/` (same folder the notebook uses). The notebook's Setup
cell unpacks the newest bundle (.json or .zip). Includes uncommitted changes. Leaves out data, exports,
virtualenvs and caches (the datasets live on Drive).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DIST = REPO / "ml" / "dist"

# Everything the dataset + training steps read (kyd_ml.taxonomy also reads breeds.ts and the ImageNet labels).
INCLUDE = [
    "ml/kyd_ml/*.py",
    "ml/requirements.txt",
    "ml/train_colab.ipynb",
    "lib/breed/breeds.ts",
    "assets/models/labels_mobilenet_quant_v1_224.txt",
    "assets/data/breed_catalog.json",  # D-035: the photo pipeline trains every catalog breed (Taxonomy(catalog=True))
]


def files() -> list[Path]:
    out: list[Path] = []
    for pattern in INCLUDE:
        hits = sorted(REPO.glob(pattern))
        if not hits:
            raise SystemExit(f"missing: {pattern}")
        out += hits
    return out


def bundle(fs: list[Path]) -> dict:
    """Text bundle: archive path → file text, plus a sha256 so the notebook can detect a damaged upload."""
    texts = {f"KnowYourDog/{f.relative_to(REPO).as_posix()}": f.read_text(encoding="utf-8") for f in fs}
    digest = hashlib.sha256(json.dumps(texts, sort_keys=True).encode("utf-8")).hexdigest()
    return {"format": 1, "sha256": digest, "files": texts}


def write_json(fs: list[Path]) -> Path:
    out = DIST / "KnowYourDog-colab.json"
    out.write_text(json.dumps(bundle(fs), ensure_ascii=False), encoding="utf-8")
    return out


def write_zip(fs: list[Path]) -> Path:
    out = DIST / "KnowYourDog-colab.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in fs:
            z.write(f, f"KnowYourDog/{f.relative_to(REPO).as_posix()}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zip", action="store_true", help="write a .zip instead of the plain-text .json bundle")
    args = ap.parse_args()
    DIST.mkdir(parents=True, exist_ok=True)
    fs = files()
    out = write_zip(fs) if args.zip else write_json(fs)
    print(f"wrote {out.relative_to(REPO)} ({len(fs)} files, {out.stat().st_size // 1024} KB)")
    print("upload it to Google Drive: My Drive/know-your-dog/  (replace the old one), then run the notebook's Setup cell")


if __name__ == "__main__":
    main()
