"""
Raw data sources. Each source knows how to download itself into data/raw/<source>/ and how to
iterate (image_path, raw_label, license, url) records.

Policy (docs/DECISIONS.md D-008): any source except datasets from China. Tsinghua Dogs is
intentionally NOT implemented.
"""
from __future__ import annotations

import json
import subprocess
import tarfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}


@dataclass
class Record:
    path: Path
    raw_label: str
    source: str
    license: str
    url: str = ""


def _download(url: str, dest: Path) -> None:
    if dest.exists():
        print(f"  already downloaded: {dest.name}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"  downloading {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "KnowYourDog-dataset-builder/0.1"})
    with urllib.request.urlopen(req) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    tmp.rename(dest)


def _extract(archive: Path, into: Path) -> None:
    marker = into / ".extracted"
    if marker.exists():
        return
    print(f"  extracting {archive.name}")
    into.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive) as t:
        t.extractall(into, filter="data")
    marker.touch()


def _git_clone(repo: str, into: Path) -> None:
    if (into / ".git").exists():
        print(f"  already cloned: {into.name}")
        return
    print(f"  cloning {repo} (large)")
    subprocess.run(["git", "clone", "--depth", "1", repo, str(into)], check=True)


class Source:
    name: str = ""
    license: str = ""

    def __init__(self, raw_root: Path) -> None:
        self.root = raw_root / self.name

    def download(self) -> None:  # pragma: no cover - network
        raise NotImplementedError

    def records(self) -> Iterator[Record]:
        raise NotImplementedError


class StanfordDogs(Source):
    """120 breeds, ~20.5k images (US, Stanford; derived from ImageNet). Research/non-commercial."""

    name = "stanford"
    license = "ImageNet terms (research, non-commercial)"
    URL = "http://vision.stanford.edu/aditya86/ImageNetDogs/images.tar"

    def download(self) -> None:
        _download(self.URL, self.root / "images.tar")
        _extract(self.root / "images.tar", self.root)

    def records(self) -> Iterator[Record]:
        for d in sorted((self.root / "Images").glob("n*-*")):
            label = d.name.split("-", 1)[1].replace("_", " ")
            for p in sorted(d.iterdir()):
                if p.suffix.lower() in IMG_EXT:
                    yield Record(p, label, self.name, self.license)


class OxfordPets(Source):
    """37 pet breeds, 25 of them dogs, ~200 images each (UK, Oxford VGG). CC BY-SA 4.0."""

    name = "oxford"
    license = "CC BY-SA 4.0"
    URL = "https://thor.robots.ox.ac.uk/datasets/pets/images.tar.gz"
    FALLBACK_URL = "https://www.robots.ox.ac.uk/~vgg/data/pets/data/images.tar.gz"

    def download(self) -> None:
        try:
            _download(self.URL, self.root / "images.tar.gz")
        except Exception as e:  # noqa: BLE001
            print(f"  primary URL failed ({e}); trying fallback")
            _download(self.FALLBACK_URL, self.root / "images.tar.gz")
        _extract(self.root / "images.tar.gz", self.root)

    def records(self) -> Iterator[Record]:
        for p in sorted((self.root / "images").glob("*.jpg")):
            stem = p.stem.rsplit("_", 1)[0]
            if stem[:1].isupper():  # cat breeds are capitalized in this dataset
                continue
            yield Record(p, stem.replace("_", " "), self.name, self.license)


class FciBreeds(Source):
    """356 FCI breeds, ~35 images each (GitHub AtharvaTaras/Dog-Breeds-Dataset). CC-BY-4.0 (collection)."""

    name = "fci"
    license = "CC-BY-4.0 (collection; original image rights not stated)"
    REPO = "https://github.com/AtharvaTaras/Dog-Breeds-Dataset.git"

    def download(self) -> None:
        _git_clone(self.REPO, self.root / "repo")

    def records(self) -> Iterator[Record]:
        repo = self.root / "repo"
        for d in sorted(x for x in repo.iterdir() if x.is_dir() and not x.name.startswith(".")):
            for p in sorted(d.rglob("*")):
                if p.suffix.lower() in IMG_EXT:
                    yield Record(p, d.name, self.name, self.license)


class DogCeo(Source):
    """dog.ceo image repo: Stanford Dogs + community submissions, incl. doodles. GPL-3.0 (repo)."""

    name = "dogceo"
    license = "GPL-3.0 (repo; community-submitted images)"
    REPO = "https://github.com/jigsawpieces/dog-api-images.git"

    def download(self) -> None:
        _git_clone(self.REPO, self.root / "repo")

    def records(self) -> Iterator[Record]:
        repo = self.root / "repo"
        for d in sorted(x for x in repo.iterdir() if x.is_dir() and not x.name.startswith(".")):
            for p in sorted(d.rglob("*")):
                if p.suffix.lower() in IMG_EXT:
                    yield Record(p, d.name, self.name, self.license)


class Wikimedia(Source):
    """Wikimedia Commons, fetched per breed by fetch_wikimedia.py. Per-image licenses in sidecar JSON."""

    name = "wikimedia"
    license = "per-image (see sidecar)"

    def download(self) -> None:
        print("  wikimedia: run `python -m kyd_ml.fetch_wikimedia` (fills breeds below the target count)")

    def records(self) -> Iterator[Record]:
        if not self.root.exists():
            return
        for d in sorted(x for x in self.root.iterdir() if x.is_dir()):
            for p in sorted(d.glob("*.jpg")):
                meta_path = p.with_suffix(".json")
                meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
                # Folder name is already a canonical id; prefix lets the taxonomy resolve it directly.
                yield Record(p, d.name.replace("_", " "), self.name, meta.get("license", "unknown"), meta.get("url", ""))


ALL_SOURCES = {cls.name: cls for cls in (StanfordDogs, OxfordPets, FciBreeds, DogCeo, Wikimedia)}
