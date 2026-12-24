"""Gather the exact tested cross-platform releases; inputs are Actions artifacts.

The main release job separately verifies each workflow concluded success on the
same commit. This script verifies their local manifests, filenames and bytes,
then emits a single checksum list for all release assets.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

PLATFORMS = {
    "Linux-x64-Ubuntu22.04": "tar.gz",
    "macOS15-arm64": "zip",
    "macOS15-x64": "zip",
}
HASH = re.compile(r"^[0-9a-f]{64}$")


def verified_copy(root: Path, name: str, expected: str, output: Path):
    if not HASH.fullmatch(expected):
        raise ValueError("Invalid artifact checksum")
    source = root / name
    if not source.is_file() or source.is_symlink():
        raise ValueError(f"Missing regular artifact: {name}")
    with source.open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(f"Checksum mismatch: {name}")
    shutil.copyfile(source, output / name)
    return name, actual


def manifest(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def verify_and_gather(version, commit, incoming, out):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Invalid version/commit")
    incoming, out = Path(incoming), Path(out)
    out.mkdir(exist_ok=False)
    entries = []
    win = incoming / "windows"
    win_manifest = manifest(win / "release-manifest.json")
    windows = [f"NovelForge-{version}-Windows-x64.exe", f"NovelForge-{version}-Windows-x64.zip"]
    if (win_manifest.get("commit") != commit or win_manifest.get("version") != version
        or [win_manifest.get("executable"), win_manifest.get("portable_zip")] != windows):
        raise ValueError("Windows review identity mismatch")
    checks = {}
    for line in (win / "SHA256SUMS.txt").read_text(encoding="utf-8-sig").splitlines():
        digest, name = line.split("  ", 1)
        if name not in windows or name in checks:
            raise ValueError("Unexpected or duplicate Windows checksum")
        checks[name] = digest
    if set(checks) != set(windows):
        raise ValueError("Missing Windows checksum")
    for name in windows:
        entries.append(verified_copy(win, name, checks[name], out))
    for platform, ext in PLATFORMS.items():
        directory = incoming / platform
        doc = manifest(directory / "review-manifest.json")
        name = f"NovelForge-{version}-{platform}.{ext}"
        if (doc.get("commit"), doc.get("version"), doc.get("platform"), doc.get("archive")) != (commit, version, platform, name):
            raise ValueError(f"Review identity mismatch: {platform}")
        expected = doc.get("sha256", "")
        lines = (directory / "SHA256SUMS.txt").read_text(encoding="utf-8-sig").splitlines()
        if lines != [f"{expected}  {name}"]:
            raise ValueError(f"Checksum manifest mismatch: {platform}")
        entries.append(verified_copy(directory, name, expected, out))
    (out / "SHA256SUMS.txt").write_text("\n".join(f"{digest}  {name}" for name,digest in entries)+"\n", encoding="utf-8")
    (out / "release-manifest.json").write_text(json.dumps({"commit":commit, "version":version,"assets":[n for n,_ in entries]},indent=2), encoding="utf-8")
    shutil.copyfile(win / "release-notes.md", out / "release-notes.md")


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--version",required=True)
    parser.add_argument("--commit",required=True)
    parser.add_argument("--incoming",required=True)
    parser.add_argument("--out",required=True)
    arg=parser.parse_args()
    verify_and_gather(arg.version,arg.commit,arg.incoming,arg.out)
