"""Deploy only a complete stable GitHub release matching the current source.

This CLI is for Pages CI, not visitors' browsers. All network operations use
fixed official repository paths. A pending app release leaves the deployed site
untouched; partial releases and integrity mismatches stop publication.
"""
from __future__ import annotations

from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from tools import build_site

REPOSITORY = "goodbyte-studio/NovelForge"
REPO = "https://github.com/" + REPOSITORY
TAG = re.compile(r"v(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\Z")
SUFFIXES = (
    "Windows-x64.exe",
    "Windows-x64.zip",
    "Linux-x64-Ubuntu22.04.tar.gz",
    "macOS15-arm64.zip",
    "macOS15-x64.zip",
)
CHECKSUM = "SHA256SUMS.txt"


def expected_assets(version: str) -> set[str]:
    return {f"NovelForge-{version}-{suffix}" for suffix in SUFFIXES}


def validate_release(doc: dict) -> tuple[str, str]:
    """Reject malformed/unpublished metadata and return stable version/day."""
    tag = doc.get("tag_name")
    if not isinstance(tag, str) or not TAG.fullmatch(tag):
        raise ValueError("Latest release must have a canonical stable vX.Y.Z tag")
    if doc.get("draft") is not False or doc.get("prerelease") is not False:
        raise ValueError("Latest release must be published and stable")
    if doc.get("html_url") != f"{REPO}/releases/tag/{tag}":
        raise ValueError("Unexpected release URL")
    published = doc.get("published_at")
    if not isinstance(published, str):
        raise ValueError("Missing published_at")
    date = datetime.fromisoformat(published.replace("Z", "+00:00"))
    if date.utcoffset() is None:
        raise ValueError("Published release timestamp has no time zone")
    return tag[1:], date.date().isoformat()


def validate_assets(doc: dict, version: str) -> dict[str, dict]:
    version_again, _ = validate_release(doc)
    if version != version_again:
        raise ValueError("Release changed")
    names = expected_assets(version) | {CHECKSUM}
    assets = doc.get("assets")
    if not isinstance(assets, list):
        raise ValueError("Latest release does not report its uploaded assets")
    found = {}
    for asset in assets:
        if not isinstance(asset, dict):
            raise ValueError("Malformed release asset metadata")
        name = asset.get("name")
        if not isinstance(name, str) or name not in names:
            continue  # unrelated assets do not become public download links
        if name in found:
            raise ValueError("Duplicate release asset")
        size = asset.get("size")
        if (type(size) is not int or size <= 0 or asset.get("state") != "uploaded"
            or asset.get("browser_download_url") != f"{REPO}/releases/download/v{version}/{name}"):
            raise ValueError(f"Asset is incomplete or URL is not canonical: {name}")
        found[name] = asset
    if set(found) != names:
        raise ValueError("Incomplete supported platform release; keep the prior site")
    if found[CHECKSUM]["size"] > 65536:
        raise ValueError("Checksum manifest exceeds expected size")
    return found


def validate_checksums(data: bytes, version: str, assets: dict[str, dict]) -> None:
    if len(data) > 65536 or len(data) != assets[CHECKSUM]["size"]:
        raise ValueError("Checksum manifest size mismatch")
    manifest = {}
    expected = expected_assets(version)
    for line in data.decode("utf-8-sig").splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"([a-fA-F0-9]{64}) [ *]([^\r\n]+)", line)
        if not match:
            raise ValueError("Malformed checksum line")
        digest, name = match.groups()
        if name not in expected or name in manifest:
            raise ValueError("Unexpected or duplicate checksum name")
        manifest[name] = digest.lower()
    if set(manifest) != expected:
        raise ValueError("Checksums missing one or more supported platforms")
    # GitHub publishes SHA-256 digests on asset metadata where available.
    # Match those independently reported digests; older releases may omit them.
    all_digests = {**manifest, CHECKSUM: hashlib.sha256(data).hexdigest()}
    for name, actual in all_digests.items():
        reported = assets[name].get("digest")
        if reported is not None:
            if not isinstance(reported, str) or reported != f"sha256:{actual}":
                raise ValueError(f"Published asset digest does not match checksum: {name}")


def github_release() -> dict:
    response = subprocess.run(
        ["gh", "api", f"repos/{REPOSITORY}/releases/latest"],
        check=True, capture_output=True, timeout=30,
    )
    if len(response.stdout) > 1024 * 1024:
        raise ValueError("Unexpectedly large release metadata")
    doc = json.loads(response.stdout)
    if not isinstance(doc, dict):
        raise ValueError("Malformed release metadata")
    return doc


def github_checksums(version: str) -> bytes:
    # Tag validated before command; gh retrieves the single canonical asset
    # from the fixed repository, not an arbitrary URL from release content.
    if not TAG.fullmatch("v" + version):
        raise ValueError("Invalid release tag")
    with tempfile.TemporaryDirectory() as directory:
        subprocess.run(
            ["gh", "release", "download", "v" + version, "--repo", REPOSITORY,
             "--pattern", CHECKSUM, "--dir", directory],
            check=True, timeout=60,
        )
        path = Path(directory) / CHECKSUM
        if path.stat().st_size > 65536:
            raise ValueError("Checksum manifest too large")
        return path.read_bytes()


def render_published(doc: dict, download_checksums=github_checksums) -> bool:
    version, published = validate_release(doc)
    if version != build_site.VERSION:
        print(f"Website source {build_site.VERSION} does not match published {version}; existing Pages left untouched.")
        return False
    assets = validate_assets(doc, version)
    validate_checksums(download_checksums(version), version, assets)
    # Rendering starts only once metadata and checksums have fully passed.
    # Use the real release date, not an estimated source-branch date.
    previous_date = build_site.RELEASED
    try:
        build_site.RELEASED = published
        content = build_site.outputs()
    finally:
        build_site.RELEASED = previous_date
    for path, body in content.items():
        if path.is_relative_to(build_site.OUT):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding="utf-8", newline="\n")
    print(f"Prepared Pages for published v{version}: five platform files and checksums verified.")
    return True


def main() -> None:
    deploy = render_published(github_release())
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as stream:
            stream.write(f"deploy={'true' if deploy else 'false'}\n")


if __name__ == "__main__":
    main()
