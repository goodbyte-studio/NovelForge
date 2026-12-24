"""Verified optional desktop download: no install, extract, or data writes."""
import hashlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from novelforge import APP_VERSION, updater
from novelforge.ui.app import App


class ManualDesktopUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        major, minor, point = updater.version_tuple(APP_VERSION)
        self.release = updater.Release(f"{major}.{minor}.{point+1}")
        self.payload = b"PK\x03\x04synthetic package fixture"
        self.filename = updater.manual_package_filename(self.release, system="darwin", machine="arm64", frozen=True)
        self.target = self.root / self.filename
        self.manuscript = self.root / "scene.docx"
        self.manuscript.write_bytes(b"existing novel sentinel")
        self.addCleanup(lambda: self.assertEqual(self.manuscript.read_bytes(), b"existing novel sentinel"))

    def responses(self, url, **kwargs):
        if url.endswith("SHA256SUMS.txt"):
            return io.BytesIO(f"{hashlib.sha256(self.payload).hexdigest()}  {self.filename}\n".encode())
        self.assertTrue(url.endswith(self.filename))
        return io.BytesIO(self.payload)

    def download(self):
        with patch.object(updater, "manual_package_filename", return_value=self.filename), patch.object(updater, "_request", side_effect=self.responses):
            return updater.download_manual_package(self.release, self.root, filename=self.filename)

    def test_exact_os_architecture_and_source_guard(self):
        for system, machine, suffix in [("darwin","arm64","macOS15-arm64.zip"),("darwin","x86_64","macOS15-x64.zip"),("linux","x86_64","Linux-x64-Ubuntu22.04.tar.gz")]:
            self.assertEqual(updater.manual_package_filename(self.release,system=system,machine=machine,frozen=True), f"NovelForge-{self.release.version}-{suffix}")
        self.assertIsNone(updater.manual_package_filename(self.release,system="linux",machine="aarch64",frozen=True))
        self.assertIsNone(updater.manual_package_filename(self.release,system="darwin",machine="arm64",frozen=False))
        self.assertIsNone(updater.manual_package_filename(self.release,system="win32",machine="x86_64",frozen=True))
        with self.assertRaises(updater.UpdateError):
            self.release.asset("../../untrusted.zip")

    def test_verified_download_no_install(self):
        downloaded = self.download()
        # Windows short-path and macOS /var aliases resolve to the same
        # actual folder; assert destination identity rather than spelling.
        self.assertEqual(downloaded.parent, self.root.resolve(strict=True))
        self.assertTrue(downloaded.samefile(self.target))
        self.assertEqual(self.target.read_bytes(), self.payload)
        self.assertEqual(set(p.name for p in self.root.iterdir()),{self.filename,self.manuscript.name})

    def test_existing_file_refused_before_network(self):
        self.target.write_bytes(b"keep me")
        with patch.object(updater,"manual_package_filename",return_value=self.filename), patch.object(updater,"_request") as request:
            with self.assertRaisesRegex(updater.UpdateError,"already exists"):
                updater.download_manual_package(self.release,self.root,filename=self.filename)
            request.assert_not_called()
        self.assertEqual(self.target.read_bytes(),b"keep me")

    def test_concurrent_destination_preserved(self):
        def race(src,dst):
            self.target.write_bytes(b"created concurrently")
            raise FileExistsError()
        with patch.object(updater.os,"link",side_effect=race):
            with self.assertRaisesRegex(updater.UpdateError,"nothing was overwritten"):
                self.download()
        self.assertEqual(self.target.read_bytes(),b"created concurrently")
        self.assertFalse(list(self.root.glob(updater.STAGING_PREFIX+"*")))

    def test_invalid_hash_and_archive_signature_cleanup(self):
        original=self.responses
        def bad(url,**kwargs):
            return original(url,**kwargs) if url.endswith("SHA256SUMS.txt") else io.BytesIO(self.payload+b"tampered")
        with patch.object(updater,"manual_package_filename",return_value=self.filename),patch.object(updater,"_request",side_effect=bad):
            with self.assertRaisesRegex(updater.UpdateError,"SHA-256 mismatch"):
                updater.download_manual_package(self.release,self.root,filename=self.filename)
        self.assertFalse(self.target.exists())
        self.payload=b"not a zip despite matching hash"
        with self.assertRaisesRegex(updater.UpdateError,"Expected a ZIP"):
            self.download()
        self.assertFalse(list(self.root.glob(updater.STAGING_PREFIX+"*")))

    def test_wrong_architecture_rejected(self):
        with patch.object(updater,"manual_package_filename",return_value=self.filename),patch.object(updater,"_request") as request:
            with self.assertRaisesRegex(updater.UpdateError,"Unsupported desktop package"):
                updater.download_manual_package(self.release,self.root,filename=self.filename.replace("arm64","x64"))
            request.assert_not_called()

    def test_ui_cancel_never_downloads(self):
        app=Mock()
        app._update_worker.side_effect=lambda operation,complete: complete(operation())
        with patch.object(updater,"check_latest",return_value=self.release),patch.object(updater,"portable_target",return_value=None),patch.object(updater,"manual_package_filename",return_value=self.filename),patch.object(updater,"download_manual_package") as download,patch("novelforge.ui.app.messagebox.askyesno",return_value=True),patch("novelforge.ui.app.filedialog.askdirectory",return_value=""):
            App.cmd_check_updates(app)
        download.assert_not_called()
        app.destroy.assert_not_called()

    def test_ui_confirmed_download_preserves_running_editor(self):
        app=Mock()
        app._update_worker.side_effect=lambda operation,complete: complete(operation())
        with patch.object(updater,"check_latest",return_value=self.release),patch.object(updater,"portable_target",return_value=None),patch.object(updater,"manual_package_filename",return_value=self.filename),patch.object(updater,"download_manual_package",return_value=self.target) as download,patch("novelforge.ui.app.messagebox.askyesno",return_value=True),patch("novelforge.ui.app.filedialog.askdirectory",return_value=str(self.root)),patch("novelforge.ui.app.messagebox.showinfo") as explain:
            App.cmd_check_updates(app)
        download.assert_called_once_with(self.release,str(self.root),filename=self.filename)
        self.assertIn("Keep the old app",explain.call_args.args[1])
        app.destroy.assert_not_called()
        app._confirm_install_update.assert_not_called()
