"""Stage and validate the local Bible site before replacing the served directory."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

PROJECT = Path(__file__).resolve().parents[1]
DEFAULT_URL = "https://dl-alexandre.ddns.net/bible/"


def validate(site):
    if site.is_symlink() or not site.is_dir():
        raise ValueError(f"Expected a real site directory at {site}")
    required = ["index.html", "manifest.json", "static/search-worker.js", "sw.js"]
    for version in ("kjv", "asv", "bsb", "web"):
        required.extend([f"search-index-{version}.json", f"{version}/Genesis/1.html",
                         f"{version}/Genesis/1.json"])
    for name in required:
        path = site / name
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Missing or empty Bible site file {path}")
    manifest = json.loads((site / "manifest.json").read_text())
    if "kjv" not in manifest.get("available_versions", []):
        raise ValueError(f"Unrecognized Bible manifest under {site}")


def publish(live, previous, work, rollback=False):
    # All paths are on the same filesystem. Reverse completed renames on failure.
    moves = []
    if previous.exists():
        moves.append((previous, work / "older"))
    if live.exists():
        moves.append((live, previous))
    moves.append((work / ("older" if rollback else "site"), live))
    completed = []
    try:
        for source, target in moves:
            source.rename(target)
            completed.append((source, target))
    except BaseException:
        for source, target in reversed(completed):
            target.rename(source)
        raise


def deploy(rollback):
    live = Path(os.environ.get("LOCAL_ROOT", "/Users/developer/Public/bible"))
    if not live.is_absolute() or ".." in live.parts or live.is_symlink():
        raise ValueError("LOCAL_ROOT must be an absolute, non-symlink destination without '..'")
    live = live.resolve()
    out = Path(os.environ.get("OUT_DIR") or "out").resolve()
    if live in (Path("/"), Path.home(), PROJECT, out) or live in PROJECT.parents:
        raise ValueError(f"Unsafe deployment destination {live}")
    previous = live.with_name(f".{live.name}.previous")
    for path in (live, previous):
        if out == path or path in out.parents or out in path.parents:
            raise ValueError("OUT_DIR must be separate from the deployment and backup")
    live.parent.mkdir(parents=True, exist_ok=True)
    lock = os.open(live.parent, os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if live.is_symlink() or (live.exists() and (not live.is_dir() or any(live.iterdir()))):
            validate(live)
        if rollback or previous.exists() or previous.is_symlink():
            validate(previous)
        if not rollback:
            env = dict(os.environ, BASE_URL=os.environ.get("BASE_URL") or DEFAULT_URL,
                       OUT_DIR=str(out))
            subprocess.run(["./scripts/build.sh"], cwd=PROJECT, env=env, check=True)
            validate(out / "bible")
        work = Path(tempfile.mkdtemp(prefix=f".{live.name}.stage-", dir=live.parent))
        staged = work / "site"
        try:
            if not rollback:
                shutil.copytree(out / "bible", staged, symlinks=True)
                if any(path.is_symlink() for path in staged.rglob("*")):
                    raise ValueError("Refusing to publish symlinks")
                validate(staged)
                subprocess.run(["python3", "scripts/check_features.py", str(staged)],
                               cwd=PROJECT, check=True)
            publish(live, previous, work, rollback)
        except BaseException:
            # Preserve the backup if the filesystem rejected a reverse rename.
            if not (work / "older").exists():
                shutil.rmtree(work)
            raise
        shutil.rmtree(work)
        if previous.is_dir() and not any(previous.iterdir()):
            previous.rmdir()
        print(f"Local Bible deployed to {live}")
        if previous.exists():
            print(f"Prior deployment retained at {previous}. Restore with scripts/deploy-local.sh --rollback")
    finally:
        os.close(lock)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rollback", action="store_true", help="Swap the live and previous sites")
    try:
        deploy(parser.parse_args().rollback)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Deployment failed: {error}")
