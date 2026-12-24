"""Release deployment safety: no network access in unit tests."""
import copy
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from tools import build_site, published_site as sync


def release_fixture(version=None):
    version = version or build_site.VERSION
    names = sorted(sync.expected_assets(version))
    sums = "".join(f"{hashlib.sha256(name.encode()).hexdigest()}  {name}\n" for name in names).encode()
    assets = [
        {"name": name, "state": "uploaded", "size": 1234,
         "browser_download_url": f"{sync.REPO}/releases/download/v{version}/{name}",
         "digest": f"sha256:{hashlib.sha256(name.encode()).hexdigest()}"}
        for name in names
    ]
    assets.append({"name": sync.CHECKSUM, "state": "uploaded", "size": len(sums),
                   "browser_download_url": f"{sync.REPO}/releases/download/v{version}/{sync.CHECKSUM}",
                   "digest": "sha256:" + hashlib.sha256(sums).hexdigest()})
    return {"tag_name": "v" + version, "html_url": f"{sync.REPO}/releases/tag/v{version}",
            "draft": False, "prerelease": False, "published_at": "2026-12-26T02:00:00Z",
            "assets": assets}, sums


class PublishedSiteTests(unittest.TestCase):
    def test_complete_published_release_matches_all_platforms_and_hashes(self):
        doc, sums = release_fixture()
        version, date = sync.validate_release(doc)
        self.assertEqual(date, "2026-12-26")
        assets = sync.validate_assets(doc, version)
        self.assertEqual(len(assets), 6)
        sync.validate_checksums(sums, version, assets)

    def test_unpublished_or_noncanonical_tags_never_deploy(self):
        doc, _ = release_fixture()
        for key, value in (
            ("draft", True), ("prerelease", True), ("tag_name", "v2.3.1-beta"),
            ("tag_name", "v2.03.1"), ("html_url", "https://unrelated.example/"),
            ("published_at", None), ("published_at", "2026-12-26"),
        ):
            with self.subTest(key=key,value=value):
                bad = copy.deepcopy(doc)
                bad[key] = value
                with self.assertRaises(ValueError):
                    sync.validate_release(bad)

    def test_pending_version_preserves_existing_deployment(self):
        doc, _ = release_fixture("2.3.0" if build_site.VERSION != "2.3.0" else "2.2.0")
        download = Mock(side_effect=AssertionError("Must not fetch a stale release's assets"))
        with patch.object(build_site, "outputs", side_effect=AssertionError("Must not render")):
            self.assertFalse(sync.render_published(doc, download))
        download.assert_not_called()

    def test_missing_partial_duplicate_or_foreign_asset_is_rejected(self):
        doc, _ = release_fixture()
        for change in ("missing", "partial", "duplicate", "foreign", "zero"):
            with self.subTest(change=change):
                bad = copy.deepcopy(doc)
                if change == "missing":
                    bad["assets"].pop()
                elif change == "partial":
                    bad["assets"][0]["state"] = "new"
                elif change == "duplicate":
                    bad["assets"].append(bad["assets"][0])
                elif change == "foreign":
                    bad["assets"][0]["browser_download_url"] = "https://evil.example/file"
                else:
                    bad["assets"][0]["size"] = 0
                with self.assertRaises(ValueError):
                    sync.validate_assets(bad, build_site.VERSION)

    def test_manifest_missing_extra_wrong_or_duplicate_fails_without_render(self):
        doc, sums = release_fixture()
        first = sums.splitlines(keepends=True)[0]
        bad_manifests = [
            sums[len(first):], sums + first,
            sums + b"0" * 64 + b"  fake.exe\n",
            b"0" * 64 + sums[64:],
        ]
        for bad in bad_manifests:
            # Update manifest size so parser/digest tests actually run.
            modified = copy.deepcopy(doc)
            modified["assets"][-1]["size"] = len(bad)
            with patch.object(build_site, "outputs", side_effect=AssertionError("Must not render")):
                with self.assertRaises(ValueError):
                    sync.render_published(modified, lambda _version: bad)

    def test_success_writes_only_pages_and_uses_published_date(self):
        doc, sums = release_fixture()
        with tempfile.TemporaryDirectory() as directory:
            site = Path(directory) / "site"
            outside = Path(directory) / "outside.txt"
            def outputs():
                self.assertEqual(build_site.RELEASED, "2026-12-26")
                return {site / "index.html": "verified page", outside: "never write"}
            original_date = build_site.RELEASED
            with patch.multiple(build_site, OUT=site, outputs=outputs):
                self.assertTrue(sync.render_published(doc, lambda _version: sums))
                self.assertEqual((site / "index.html").read_text(), "verified page")
                self.assertFalse(outside.exists())
                self.assertEqual(build_site.RELEASED, original_date)


if __name__ == "__main__":
    unittest.main()
