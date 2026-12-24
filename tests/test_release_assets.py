"""Release gate refuses mismatched platform manifests or modified archives."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from tests import REPO,require_isolation
require_isolation()
spec=importlib.util.spec_from_file_location("verify_assets", REPO/"tools"/"packaging"/"verify-release-assets.py")
verify=importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)


class ReleaseAssetGate(unittest.TestCase):
    def fixture(self, root):
        version,commit="2.3.1","a"*40
        incoming=Path(root)/"incoming";incoming.mkdir()
        win=incoming/"windows";win.mkdir()
        windows=[f"NovelForge-{version}-Windows-x64.exe", f"NovelForge-{version}-Windows-x64.zip"]
        rows=[]
        for name in windows:
            (win/name).write_bytes(name.encode())
            rows.append(f"{hashlib.sha256(name.encode()).hexdigest()}  {name}")
        (win/"SHA256SUMS.txt").write_text("\n".join(rows)+"\n",encoding="utf-8")
        (win/"release-notes.md").write_text("release notes",encoding="utf-8")
        (win/"release-manifest.json").write_text(json.dumps({"version":version,"commit":commit,"executable":windows[0],"portable_zip":windows[1]}))
        for platform,ext in verify.PLATFORMS.items():
            directory=incoming/platform;directory.mkdir()
            name=f"NovelForge-{version}-{platform}.{ext}"
            (directory/name).write_bytes(name.encode())
            digest=hashlib.sha256(name.encode()).hexdigest()
            (directory/"SHA256SUMS.txt").write_text(f"{digest}  {name}\n",encoding="utf-8")
            (directory/"review-manifest.json").write_text(json.dumps({"version":version,"commit":commit,"platform":platform,"archive":name,"sha256":digest}))
        return version,commit,incoming,Path(root)/"out"

    def test_consolidates_all_five_exact_assets(self):
        with tempfile.TemporaryDirectory() as root:
            version,commit,incoming,out=self.fixture(root)
            verify.verify_and_gather(version,commit,incoming,out)
            manifest=json.loads((out/"release-manifest.json").read_text())
            self.assertEqual(manifest["commit"],commit)
            self.assertEqual(len(manifest["assets"]),5)
            self.assertEqual(len((out/"SHA256SUMS.txt").read_text().splitlines()),5)
            for name in manifest["assets"]:
                self.assertTrue((out/name).is_file())

    def test_refuses_platform_from_another_commit(self):
        with tempfile.TemporaryDirectory() as root:
            version,commit,incoming,out=self.fixture(root)
            manifest_path=incoming/"macOS15-arm64"/"review-manifest.json"
            meta=json.loads(manifest_path.read_text())
            meta["commit"]="b"*40
            manifest_path.write_text(json.dumps(meta))
            with self.assertRaisesRegex(ValueError,"identity mismatch"):
                verify.verify_and_gather(version,commit,incoming,out)
            self.assertFalse((out/"release-manifest.json").exists())

    def test_refuses_tampered_native_archive(self):
        with tempfile.TemporaryDirectory() as root:
            version,commit,incoming,out=self.fixture(root)
            (incoming/"Linux-x64-Ubuntu22.04"/f"NovelForge-{version}-Linux-x64-Ubuntu22.04.tar.gz").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"Checksum mismatch"):
                verify.verify_and_gather(version,commit,incoming,out)
            self.assertFalse((out/"release-manifest.json").exists())
