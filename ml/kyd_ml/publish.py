"""Publish app content as versioned files + a manifest (D-022, docs/SYSTEM_DESIGN.md §1).

    python -m kyd_ml.publish                 # check + build every dataset, write ml/dist/content/ (dry run)
    python -m kyd_ml.publish --no-build      # package the current assets/data/*.json without rebuilding
    python -m kyd_ml.publish --only seasonal  # rebuild one dataset, package all
    python -m kyd_ml.publish --out DIR

Each dataset in `lib/content/formats.json` (shared with the app) is checked with its own pipeline
(`python -m kyd_ml.<dataset> check`), rebuilt, then copied to `content/<dataset>/<version>.json`, where version is
the first 12 hex chars of the file's sha256. Files are immutable, so an unchanged dataset keeps its version and
needs no upload. `manifest.json` is rewritten only when a dataset changed. Upload (manifest last) arrives in P1.

`format` is bumped in formats.json when a dataset's shape changes in a way an older app can't read; an app only
installs a dataset whose format equals the one it was built with and whose `min_app` is ≤ its version.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FORMATS = REPO / "lib" / "content" / "formats.json"
ASSETS = REPO / "assets" / "data"
OUT = REPO / "ml" / "dist" / "content"
SCHEMA = 1
NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")


def load_formats(path: Path = FORMATS) -> dict[str, dict]:
    formats = json.loads(path.read_text(encoding="utf-8"))
    for name, f in formats.items():
        if not NAME_RE.match(name):
            raise ValueError(f"bad dataset name {name!r}")
        if not (isinstance(f.get("format"), int) and f["format"] >= 1):
            raise ValueError(f"{name}: format must be an integer ≥ 1")
        if not SEMVER_RE.match(str(f.get("min_app", ""))):
            raise ValueError(f"{name}: min_app must look like 1.2.3")
        if not re.match(r"^[a-z0-9_]+\.json$", str(f.get("file", ""))):
            raise ValueError(f"{name}: file must be a .json name in assets/data")
    return formats


def run_step(name: str, step: str) -> int:
    """Run `kyd_ml.<name> <step>` in-process; returns its exit code."""
    mod = importlib.import_module(f"kyd_ml.{name}")
    try:
        code = mod.main([step])
    except SystemExit as e:  # some pipelines exit instead of returning
        code = e.code if isinstance(e.code, int) else 1
    return int(code or 0)


def entry_for(name: str, fmt: dict, data: bytes) -> dict:
    json.loads(data)  # must be valid JSON
    sha = hashlib.sha256(data).hexdigest()
    version = sha[:12]
    return {"version": version, "url": f"content/{name}/{version}.json", "sha256": sha, "bytes": len(data),
            "format": fmt["format"], "min_app": fmt["min_app"]}


def git_state() -> dict:
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True).stdout.strip()
    try:
        commit = git("rev-parse", "HEAD")
        dirty = bool(git("status", "--porcelain", "--", "assets/data", "ml/kyd_ml", "lib/content"))
    except OSError:
        return {}
    return {"commit": commit, "dirty": dirty} if commit else {}


def publish(names: dict[str, dict], out: Path, assets: Path = ASSETS, now: datetime | None = None,
            git: dict | None = None) -> tuple[dict, list[str]]:
    """Write content files + manifest into `out`. Returns (manifest, changed dataset names)."""
    out.mkdir(parents=True, exist_ok=True)
    old_path = out / "manifest.json"
    old = json.loads(old_path.read_text(encoding="utf-8")) if old_path.exists() else {}
    old_sets = old.get("datasets", {}) if old.get("schema") == SCHEMA else {}
    datasets, changed = {}, []
    for name, fmt in sorted(names.items()):
        data = (assets / fmt["file"]).read_bytes()
        e = entry_for(name, fmt, data)
        target = out / e["url"]
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(target)
        if old_sets.get(name) != e:
            changed.append(name)
        datasets[name] = e
    removed = sorted(set(old_sets) - set(datasets))
    if not changed and not removed and old:
        return old, []
    manifest = {"schema": SCHEMA,
                "published_at": (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "datasets": datasets}
    if git:
        manifest["git"] = git
    tmp = old_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(old_path)
    return manifest, changed + [f"-{r}" for r in removed]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--no-build", action="store_true", help="skip check + build; package assets/data as they are")
    ap.add_argument("--only", help="check + build only these datasets (comma-separated); all are still packaged")
    args = ap.parse_args(argv)

    formats = load_formats()
    names = formats
    if args.only:
        wanted = [n.strip() for n in args.only.split(",") if n.strip()]
        unknown = [n for n in wanted if n not in formats]
        if unknown:
            print(f"unknown dataset(s): {', '.join(unknown)}", file=sys.stderr)
            return 2
        names = {n: formats[n] for n in wanted}

    if not args.no_build:
        failed = []
        for name in names:
            for step in ("check", "build"):
                print(f"== {name} {step}", flush=True)
                if run_step(name, step) != 0:
                    failed.append(f"{name} {step}")
                    break
        if failed:
            print(f"\nNOT published: {', '.join(failed)} failed", file=sys.stderr)
            return 1

    git = git_state()
    if git.get("dirty"):
        print("warning: content files have uncommitted changes; commit before a real upload", file=sys.stderr)
    manifest, changed = publish(formats, args.out, git=git)  # always every dataset
    print(f"\nwrote {args.out / 'manifest.json'}")
    for name, e in manifest["datasets"].items():
        mark = "*" if name in changed else " "
        print(f" {mark} {name:15} {e['version']}  {e['bytes'] / 1024:7.0f} KB  format {e['format']}")
    print(f"{len(changed)} changed" if changed else "nothing changed (manifest kept)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
