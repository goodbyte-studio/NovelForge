"""Offline deterministic update safety tests. No release asset is executed."""
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from novelforge import APP_VERSION, updater


def pe(payload):
    header = bytearray(128)
    header[:2] = b"MZ"
    struct.pack_into("<I", header, 60, 64)
    header[64:70] = b"PE\0\0\x64\x86"
    return bytes(header) + payload


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class Response(io.BytesIO):
    def __init__(self, data, url):
        super().__init__(data)
        self.url = url
    def geturl(self):
        return self.url


class UpdaterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.target = self.root / "NovelForge.exe"
        self.old = pe(b"synthetic old executable fixture; not executable")
        self.new = pe(b"synthetic new executable fixture; not executable")
        self.target.write_bytes(self.old)
        self.project = self.root / "Projects" / "Story"
        self.project.mkdir(parents=True)
        self.manuscript = self.project / "Scene.docx"
        self.manuscript.write_bytes(b"existing manuscript sentinel")
        self.settings = self.root / "novelforge-settings.json"
        self.settings.write_text('{"theme":"monochrome"}')
        major, minor, patch_number = updater.version_tuple(APP_VERSION)
        self.release = updater.Release(f"{major}.{minor}.{patch_number+1}")
        self.token = "ab" * 24

    def tearDown(self):
        self.assertEqual(self.manuscript.read_bytes(), b"existing manuscript sentinel")
        self.assertEqual(self.settings.read_text(), '{"theme":"monochrome"}')
        self.temp.cleanup()

    def download_response(self, url, **kwargs):
        if url.endswith("SHA256SUMS.txt"):
            return Response(f"{sha(self.new)}  {self.release.filename}\n".encode(), url)
        if url.endswith(self.release.filename):
            return Response(self.new, url)
        raise AssertionError(url)

    def stage(self):
        with patch.object(updater, "_request", side_effect=self.download_response):
            return updater.download_release(self.release, self.target)

    def plan(self):
        staged = self.stage()
        helper = staged.folder / "helper.exe"
        helper.write_bytes(self.old)
        plan = {"version": self.release.version, "target": self.target.name,
                "old_sha": sha(self.old), "new_sha": sha(self.new),
                "parent_pid": 1, "token": self.token}
        (staged.folder / "plan.json").write_text(json.dumps(plan))
        return staged, helper, plan

    def test_official_release_and_exact_version(self):
        self.assertEqual(updater.release_from_url(self.release.page), self.release)
        for bad in ("https://github.com/other/NovelForge/releases/tag/v9.0.0",
                    "http://github.com/goodbyte-studio/NovelForge/releases/tag/v9.0.0",
                    self.release.page + "-beta", self.release.page + "?x=y"):
            with self.assertRaises(updater.UpdateError):
                updater.release_from_url(bad)
        with patch.object(updater, "_request", return_value=Response(b"", self.release.page)):
            self.assertEqual(updater.check_latest(), self.release)
        with patch.object(updater, "_request", return_value=Response(b"", self.release.page)):
            self.assertIsNone(updater.check_latest(self.release.version))
        self.assertFalse(updater._allowed_url("https://evil.example/file", set(), True))
        self.assertTrue(updater._allowed_url("https://release-assets.githubusercontent.com/abc?sig=x", set(), True))

    def test_exact_checksum_bom_duplicates_and_malformed(self):
        valid = f"{sha(self.new)}  {self.release.filename}"
        self.assertEqual(updater.parse_checksum(("\ufeff"+valid+"\n").encode(), self.release.filename), sha(self.new))
        for bad in (valid+"\n"+valid, valid.replace(".exe",".zip"), "x"*64+" "+self.release.filename):
            with self.assertRaises(updater.UpdateError):
                updater.parse_checksum(bad.encode(), self.release.filename)

    def test_download_verified_and_only_private_staging(self):
        staged = self.stage()
        self.assertEqual(staged.candidate.read_bytes(), self.new)
        self.assertEqual(self.target.read_bytes(), self.old)
        staged.discard()
        self.assertFalse(staged.folder.exists())

    def test_hash_mismatch_or_wrong_arch_cleans_stage(self):
        def bad(url, **kwargs):
            if url.endswith("SHA256SUMS.txt"): return Response(f"{sha(self.new)}  {self.release.filename}".encode(), url)
            return Response(self.new+b"bad", url)
        with patch.object(updater, "_request", side_effect=bad):
            with self.assertRaises(updater.UpdateError): updater.download_release(self.release,self.target)
        self.assertEqual(list(self.root.glob(updater.STAGING_PREFIX+"*")), [])
        malformed = self.root / "bad.exe"
        malformed.write_bytes(b"MZ" + bytes(250))
        with self.assertRaises(updater.UpdateError): updater.verify_pe(malformed)
        self.assertEqual(self.target.read_bytes(), self.old)

    def test_activation_waits_and_keeps_exact_prior_executable(self):
        staged, helper, _ = self.plan()
        calls=[]
        class Child:
            def poll(self): return None
        def spawn(path):
            calls.append(("launch", path.read_bytes()))
            return Child()
        previous=updater.apply_staged(helper,self.token,wait_parent=lambda pid:calls.append(("wait",pid)),
            spawn=spawn,replace=os.replace,trusted_hash=lambda r:sha(self.new),startup_wait=lambda _:None)
        self.assertEqual(calls, [("wait",1),("launch",self.new)])
        self.assertEqual(self.target.read_bytes(), self.new)
        self.assertEqual(previous.read_bytes(),self.old)

    def test_immediate_launch_failure_rolls_back(self):
        staged, helper, _ = self.plan()
        class Child:
            def poll(self): return 1
        launches=[]
        def spawn(path):
            launches.append(path.read_bytes());return Child()
        with self.assertRaises(updater.UpdateError):
            updater.apply_staged(helper,self.token,wait_parent=lambda _:None,spawn=spawn,replace=os.replace,
                trusted_hash=lambda r:sha(self.new),startup_wait=lambda _:None)
        self.assertEqual(launches,[self.new,self.old])
        self.assertEqual(self.target.read_bytes(),self.old)

    def test_stale_candidate_bad_token_or_plan_traversal_refused(self):
        staged, helper, plan = self.plan()
        def unexpected(*a):self.fail("Unsafe operation reached")
        with self.assertRaises(updater.UpdateError):
            updater.apply_staged(helper,"wrong",wait_parent=unexpected,spawn=unexpected,replace=unexpected,trusted_hash=unexpected)
        p=staged.folder/"plan.json";p.write_text(json.dumps({**plan,"target":"../Other.exe"}))
        with self.assertRaises(updater.UpdateError):
            updater.apply_staged(helper,self.token,wait_parent=unexpected,spawn=unexpected,replace=unexpected,trusted_hash=unexpected)
        p.write_text(json.dumps(plan));staged.candidate.write_bytes(self.new+b"corrupt")
        with self.assertRaises(updater.UpdateError):
            updater.apply_staged(helper,self.token,wait_parent=unexpected,spawn=unexpected,replace=unexpected,trusted_hash=unexpected)
        self.assertEqual(self.target.read_bytes(),self.old)

    def test_official_recheck_failure_restarts_old_without_replace(self):
        staged,helper,_=self.plan()
        launches=[]
        with self.assertRaises(updater.UpdateError):
            updater.apply_staged(helper,self.token,wait_parent=lambda _:None,spawn=lambda p:launches.append(p.read_bytes()),
                replace=lambda *_:self.fail("Changed original on fake hash"),trusted_hash=lambda r:"0"*64,startup_wait=lambda _:None)
        self.assertEqual(launches,[self.old])
        self.assertEqual(self.target.read_bytes(),self.old)

    def test_source_install_cannot_auto_replace(self):
        with patch.object(updater.sys,"platform","win32"),patch.object(updater.sys,"frozen",False,create=True):
            self.assertIsNone(updater.portable_target())

if __name__=="__main__":unittest.main()

class UpdateShutdownTests(unittest.TestCase):
    def test_failed_editor_save_never_launches_helper_or_closes(self):
        from novelforge.ui.app import App
        from unittest.mock import Mock
        app=Mock()
        app.commit_all.return_value=False
        app._editor_dirty=True
        staged=Mock();staged.release.version="9.0.0"
        with patch("novelforge.ui.app.messagebox.askyesno",return_value=True),patch("novelforge.ui.app.messagebox.showerror"),patch.object(updater,"launch_helper") as launch:
            App._confirm_install_update(app,staged)
        launch.assert_not_called();app.destroy.assert_not_called();staged.discard.assert_called_once()
    def test_decline_install_does_not_touch_editor(self):
        from novelforge.ui.app import App
        from unittest.mock import Mock
        app=Mock();staged=Mock();staged.release.version="9.0.0"
        with patch("novelforge.ui.app.messagebox.askyesno",return_value=False),patch.object(updater,"launch_helper") as launch:
            App._confirm_install_update(app,staged)
        launch.assert_not_called();app.commit_all.assert_not_called();app.destroy.assert_not_called();staged.discard.assert_called_once()

class UpdateRaceTests(unittest.TestCase):
    setUp=UpdaterTests.setUp
    tearDown=UpdaterTests.tearDown
    download_response=UpdaterTests.download_response
    stage=UpdaterTests.stage
    plan=UpdaterTests.plan
    def test_candidate_mutated_during_official_check_is_refused(self):
        staged,helper,_=self.plan();launches=[]
        def check(_):
            staged.candidate.write_bytes(pe(b"changed during HTTPS"))
            return sha(self.new)
        with self.assertRaises(updater.UpdateError):
            updater.apply_staged(helper,self.token,wait_parent=lambda _:None,
                spawn=lambda p:launches.append(p.read_bytes()),replace=lambda *_:self.fail("Unexpected swap"),
                trusted_hash=check,startup_wait=lambda _:None)
        self.assertEqual(self.target.read_bytes(),self.old)
        self.assertEqual(launches,[self.old])
        self.assertFalse(updater._lock_path(self.target).exists())

    def test_target_mutated_during_official_check_is_not_overwritten(self):
        staged,helper,_=self.plan()
        later=pe(b"separate newer executable")
        def check(_):
            self.target.write_bytes(later)
            return sha(self.new)
        with self.assertRaises(updater.UpdateError):
            updater.apply_staged(helper,self.token,wait_parent=lambda _:None,
                spawn=lambda p:self.fail("Unexpected launch"),replace=lambda *_:self.fail("Unexpected swap"),
                trusted_hash=check,startup_wait=lambda _:None)
        self.assertEqual(self.target.read_bytes(),later)

    def test_competing_lock_is_not_deleted_or_reused(self):
        staged,helper,_=self.plan();lock=updater._lock_path(self.target)
        lock.write_text("unknown existing updater")
        with self.assertRaisesRegex(updater.UpdateError,"stale lock"):
            updater.apply_staged(helper,self.token,wait_parent=lambda _:self.fail("Unexpected wait"),
                spawn=lambda p:self.fail("Unexpected launch"),replace=lambda *_:self.fail("Unexpected swap"),
                trusted_hash=lambda r:self.fail("Unexpected lookup"))
        self.assertEqual(lock.read_text(),"unknown existing updater")
        self.assertEqual(self.target.read_bytes(),self.old)

    def test_reentrant_competing_lock_during_https(self):
        staged,helper,_=self.plan()
        def check(_):
            with self.assertRaisesRegex(updater.UpdateError,"stale lock"):
                updater.apply_staged(helper,self.token,wait_parent=lambda _:self.fail("Unexpected competing wait"))
            return sha(self.new)
        class Child:
            def poll(self):return None
        updater.apply_staged(helper,self.token,wait_parent=lambda _:None,spawn=lambda p:Child(),
            replace=os.replace,trusted_hash=check,startup_wait=lambda _:None)
        self.assertEqual(self.target.read_bytes(),self.new)
        self.assertFalse(updater._lock_path(self.target).exists())

    def test_rollback_will_not_overwrite_third_party_newer_target(self):
        staged,helper,_=self.plan()
        later=pe(b"newer executable written by a separate actor")
        def spawn(path):
            self.assertEqual(path.read_bytes(),self.new)
            path.write_bytes(later)
            raise OSError("injected launch failure after third-party replacement")
        with self.assertRaisesRegex(updater.UpdateError,"Rollback refused"):
            updater.apply_staged(helper,self.token,wait_parent=lambda _:None,spawn=spawn,replace=os.replace,
                trusted_hash=lambda r:sha(self.new),startup_wait=lambda _:None)
        self.assertEqual(self.target.read_bytes(),later)
        self.assertEqual((staged.folder/"previous.exe").read_bytes(),self.old)
        self.assertFalse(updater._lock_path(self.target).exists())

    def test_lock_cleanup_uses_consistent_path_identity(self):
        lock = updater._lock_path(self.target)
        # CRT handle file identifiers differ from path stat on Windows.
        with patch.object(updater.os, "fstat", side_effect=AssertionError("mixed identity API")):
            with updater._target_lock(self.target):
                self.assertTrue(lock.exists())
            self.assertFalse(lock.exists())

    def test_lock_cleanup_preserves_foreign_payload(self):
        lock = updater._lock_path(self.target)
        with updater._target_lock(self.target):
            lock.write_text("foreign lock")
        self.assertEqual(lock.read_text(), "foreign lock")

    def test_lock_payload_is_byte_exact_including_windows_crt(self):
        lock = updater._lock_path(self.target)
        with patch.object(updater.secrets, "token_hex", return_value="a" * 48):
            with updater._target_lock(self.target):
                self.assertEqual(lock.read_bytes(), f"{os.getpid()} {'a' * 48}".encode("ascii"))
        self.assertFalse(lock.exists())
