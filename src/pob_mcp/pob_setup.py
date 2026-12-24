"""Finds Path of Building (PoE2), or downloads and prepares a release of it.

Nothing of Path of Building ships with this package.  On first use the official
portable archive of a *release* is downloaded from GitHub, checked against its
SHA-256, unpacked into a per-user cache, and the two files that PoB needs to run
headless (they live in the PoB repository but not in the archive) are added from
the same release tag.  Development branches are never used.

Lookup order:
  1. ``POB_DIR``      - an already prepared directory; used as is, never modified
  2. the cache        - ``<home>/pob/v<version>``
  3. download         - into the cache

``<home>`` is ``POB_MCP_HOME`` or ``~/.cache/pobpoe2mcp``. Not %LOCALAPPDATA%: packaged
(MSIX) clients see a private copy of it, so the cache would not be shared.
"""
from __future__ import annotations

import contextlib
import hashlib
import http.client
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterator

from .errors import PobError

REPO = "PathOfBuildingCommunity/PathOfBuilding-PoE2"
ASSET = "PathOfBuildingCommunity-PoE2-Portable.zip"
DEFAULT_VERSION = "0.28.0"  # the release the data patch and the tests were verified on

HEADLESS_FILES = ("HeadlessWrapper.lua", "_SimpleGraphic.def.lua")
REQUIRED_FILES = ("Launch.lua", "lua51.dll", *HEADLESS_FILES)

# releases with checksums pinned in this package; for others the checksum comes from the GitHub release itself
PINNED: dict[str, dict[str, Any]] = {
    "0.28.0": {
        "size": 495_745_946,
        "sha256": "c16c5187a75c4ebab14875ec69bd3e67941423b14cc9077f838d424d90a71d60",
        "headless": {
            "HeadlessWrapper.lua": "c23402983ee99e683108f3da7182a67837fd76bf3594ae5cb91906ce691e16ad",
            "_SimpleGraphic.def.lua": "2466cf30b4ebd7633a499374aacba812dc8093c679c6158e47fa8e023e5957fe",
        },
    },
    "0.27.0": {
        "size": 495_499_301,
        "sha256": "20501609561a46fe8b5077e1722a1a727e82b9bdf3b4b92497a7804c8b3454d0",
        "headless": {
            "HeadlessWrapper.lua": "c23402983ee99e683108f3da7182a67837fd76bf3594ae5cb91906ce691e16ad",
            "_SimpleGraphic.def.lua": "2466cf30b4ebd7633a499374aacba812dc8093c679c6158e47fa8e023e5957fe",
        },
    },
    "0.26.0": {
        "size": 421_640_197,
        "sha256": "4dfb354faa4be433d7de7b48478b406c591117d24daab57d10a6db9d0ff96358",
        "headless": {
            "HeadlessWrapper.lua": "c23402983ee99e683108f3da7182a67837fd76bf3594ae5cb91906ce691e16ad",
            "_SimpleGraphic.def.lua": "2466cf30b4ebd7633a499374aacba812dc8093c679c6158e47fa8e023e5957fe",
        },
    },
}

Progress = Callable[[str], None]
_CHUNK = 1 << 20


@dataclass(frozen=True)
class Release:
    version: str
    url: str
    size: int
    sha256: str


def home_dir() -> Path:
    env = os.environ.get("POB_MCP_HOME")
    return Path(env).expanduser() if env else Path.home() / ".cache" / "pobpoe2mcp"


def wanted_version(version: str | None = None) -> str:
    """Normalise a release version ('0.26.0' or 'v0.26.0'); branches and pre-releases are rejected."""
    text = (version or os.environ.get("POB_VERSION") or DEFAULT_VERSION).strip()
    if not re.fullmatch(r"v?\d+\.\d+\.\d+", text):
        raise PobError(f"'{text}' is not a Path of Building release version (expected e.g. {DEFAULT_VERSION})")
    return text.removeprefix("v")


def install_dir(version: str | None = None) -> Path:
    return home_dir() / "pob" / f"v{wanted_version(version)}"


def missing_files(pob_dir: Path) -> list[str]:
    return [name for name in REQUIRED_FILES if not (pob_dir / name).is_file()]


def find_pob() -> Path | None:
    """The prepared PoB directory, or None if it still has to be downloaded."""
    env = os.environ.get("POB_DIR")
    if env:
        return Path(env).expanduser()
    target = install_dir()
    return target if not missing_files(target) else None


def ensure_pob(progress: Progress = lambda text: None) -> Path:
    """The prepared PoB directory; downloads it first if there is none."""
    return find_pob() or install(progress=progress)


# ---------------------------------------------------------------------- installation
def install(version: str | None = None, *, archive: str | os.PathLike | None = None, sha256: str | None = None,
            force: bool = False, progress: Progress = lambda text: None) -> Path:
    """Prepare a PoB release in the cache and return its directory.

    ``archive``: an already downloaded portable zip of that release (checked like a download, not deleted).
    ``sha256``: expected checksum, for a release that publishes none.
    """
    if sys.platform != "win32":
        raise PobError("pob-mcp runs PoB's own lua51.dll and therefore needs Windows")
    version = wanted_version(version)
    target = install_dir(version)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with _lock(target.parent / f"v{version}.lock", progress):
            if force or missing_files(target):
                _install(version, target, Path(archive) if archive else None, sha256, progress)
    except (OSError, http.client.HTTPException, zipfile.BadZipFile) as exc:
        raise PobError(f"could not prepare PoB v{version} in {target}: {exc}") from exc
    return target


def _install(version: str, target: Path, archive: Path | None, sha256: str | None, say: Progress) -> None:
    release = _release(version, sha256)
    headless = _headless_files(version)  # before the large download, so that a blocked host fails at once
    if archive:
        say("checking the archive")
        _check(_hash(archive), release.sha256, archive.name)
    zip_path = archive or _download(release, say)
    say("unpacking")
    staging = target.with_name(target.name + ".unpack")
    shutil.rmtree(staging, ignore_errors=True)
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(staging)
    for name, data in headless.items():
        (staging / name).write_bytes(data)
    missing = missing_files(staging)
    if missing:
        raise PobError(f"PoB v{version} has an unexpected layout, missing: {', '.join(missing)}")
    _replace_dir(staging, target)
    if not archive:
        zip_path.unlink()
    say(f"PoB v{version} is ready")


def _release(version: str, sha256: str | None) -> Release:
    url = f"https://github.com/{REPO}/releases/download/v{version}/{ASSET}"
    pinned = PINNED.get(version)
    if pinned:
        return Release(version, url, pinned["size"], pinned["sha256"])
    try:
        info = json.loads(_fetch(f"https://api.github.com/repos/{REPO}/releases/tags/v{version}"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise PobError(f"Path of Building PoE2 has no release v{version}") from exc
        raise
    if info.get("prerelease") or info.get("draft"):
        raise PobError(f"v{version} is not a final release")
    asset = next((a for a in info.get("assets", []) if a.get("name") == ASSET), None)
    if not asset:
        raise PobError(f"release v{version} has no {ASSET}")
    digest = sha256 or (asset.get("digest") or "").removeprefix("sha256:")
    if not digest:
        raise PobError(f"GitHub publishes no checksum for v{version}; run pob-cli setup --version {version} --sha256 HEX")
    return Release(version, url, int(asset["size"]), digest)


def _fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as resp:
        return resp.read()


def _download(release: Release, say: Progress, attempts: int = 5) -> Path:
    """Download the archive and return its path; an interrupted download is resumed, also by a later run."""
    part = home_dir() / "downloads" / f"PoB-PoE2-Portable-v{release.version}.zip.part"
    part.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, attempts + 1):
        have = part.stat().st_size if part.is_file() else 0
        if have >= release.size:
            break
        try:
            request = urllib.request.Request(release.url, headers={"Range": f"bytes={have}-"} if have else {})
            with urllib.request.urlopen(request, timeout=60) as resp:
                if resp.status != 206:  # the server ignored the range: start over
                    have = 0
                shown = -1
                with open(part, "ab" if have else "wb") as out:
                    while chunk := resp.read(_CHUNK):
                        out.write(chunk)
                        have += len(chunk)
                        percent = have * 100 // release.size
                        if percent != shown:
                            shown = percent
                            say(f"downloading PoB v{release.version}: {have / 1e6:.0f} of {release.size / 1e6:.0f} MB ({percent}%)")
        except (OSError, http.client.HTTPException) as exc:
            if attempt == attempts:
                raise PobError(f"download of {release.url} failed: {exc}; the next attempt resumes it") from exc
            say(f"connection lost ({exc}), resuming")
            time.sleep(2 * attempt)
    if part.stat().st_size < release.size:
        raise PobError(f"download of {release.url} is incomplete; the next attempt resumes it")
    say("checking the archive")
    try:
        _check(_hash(part), release.sha256, ASSET)
    except PobError:
        part.unlink()
        raise
    return part


def _headless_files(version: str) -> dict[str, bytes]:
    pinned = PINNED.get(version, {}).get("headless", {})
    files = {}
    for name in HEADLESS_FILES:
        files[name] = _fetch(f"https://raw.githubusercontent.com/{REPO}/v{version}/src/{name}")
        if name in pinned:
            _check(hashlib.sha256(files[name]).hexdigest(), pinned[name], name)
    return files


def _hash(path: Path) -> str:
    with open(path, "rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def _check(actual: str, expected: str, what: str) -> None:
    if actual.lower() != expected.lower():
        raise PobError(f"checksum mismatch for {what}: expected {expected}, got {actual}")


def _replace_dir(source: Path, target: Path) -> None:
    old = target.with_name(target.name + ".old")
    shutil.rmtree(old, ignore_errors=True)
    if target.exists():
        os.replace(target, old)  # fails and changes nothing while that PoB is in use
    for attempt in range(10):
        try:
            os.replace(source, target)
            break
        except PermissionError:  # a virus scanner may still hold freshly written files
            if attempt == 9:
                if old.exists():
                    os.replace(old, target)
                raise
            time.sleep(0.5 * (attempt + 1))
    shutil.rmtree(old, ignore_errors=True)


@contextlib.contextmanager
def _lock(path: Path, say: Progress) -> Iterator[None]:
    """Inter-process lock; Windows releases it when the owner exits, however that happens."""
    import msvcrt

    with open(path, "a+b") as fh:
        told = False
        while True:
            try:
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                if not told:
                    say("another process is already preparing PoB, waiting for it")
                    told = True
                time.sleep(1)
        try:
            yield
        finally:
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
