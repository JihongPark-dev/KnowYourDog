"""
Download raw sources into ml/data/raw/.

    python -m kyd_ml.download                       # all: stanford, oxford, fci, dogceo (~8 GB)
    python -m kyd_ml.download --sources oxford,dogceo
"""
from __future__ import annotations

import argparse
from pathlib import Path

from .sources import ALL_SOURCES

DATA = Path(__file__).resolve().parents[1] / "data"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", default="stanford,oxford,fci,dogceo")
    args = ap.parse_args()
    for name in args.sources.split(","):
        print(f"[{name}]")
        ALL_SOURCES[name](DATA / "raw").download()


if __name__ == "__main__":
    main()
