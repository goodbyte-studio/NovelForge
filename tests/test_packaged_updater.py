"""Windows-only EXE swap/real restart acceptance, using a synthetic local release.

CI must supply two DISTINCT compiled one-file executables (the review build
and a separately built, test-only next-version executable). No GitHub release
or external network request is performed; only official-checksum retrieval is
injected with the local fixture hash. The production activation function,
native wait/replace, and actual executable spawn are exercised on copied files.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from tests import SANDBOX, require_isolation
require_isolation()
from novelforge import APP_VERSION, docxio, updater
from tests.gui_support import Sandbox
from tests.test_launch import find_window, WM_CLOSE
from tests.test_packaged_launch import owned_processes
from tools.uishots.seed import build_demo_novel


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def docx_hashes(root):
    return {p.relative_to(root).as_posix(): digest(p) for p in root.rglob("*.docx")}


@unittest.skipUnless(
    sys.platform == "win32" and os.environ.get("NOVELFORGE_TEST_EXE") and
    os.environ.get("NOVELFORGE_TEST_UPDATE_EXE"),
    "requires two distinct compiled Windows one-file EXEs",
)
class PackagedUpdater(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="nf_update_", dir=SANDBOX)
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.processes = []
        self.addCleanup(self.stop_processes)
        self.old_source = Path(os.environ["NOVELFORGE_TEST_EXE"]).resolve()
        self.new_source = Path(os.environ["NOVELFORGE_TEST_UPDATE_EXE"]).resolve()
        self.assertTrue(self.old_source.is_file() and self.new_source.is_file())
        self.old_hash, self.new_hash = digest(self.old_source), digest(self.new_source)
        self.assertNotEqual(self.old_hash, self.new_hash,
                            "Build a distinct synthetic next-version EXE; do not merely duplicate the old build")
        self.target = self.folder / "NovelForge.exe"
        shutil.copyfile(self.old_source, self.target)
        self.project = build_demo_novel(self.folder / "Projects", "Updater Synthetic Novel")
        self.title = "Updater Synthetic Novel - NovelForge"
        self.settings = self.folder / "novelforge-settings.json"
        self.preferences = {"last_project": str(self.project.root), "theme": "monochrome",
                            "editor_font_size": 17, "default_daily_target": 1234,
                            "backup_on_open": False, "backup_on_close": False}
        self.settings.write_text(json.dumps(self.preferences), encoding="utf-8")
        self.manuscripts = docx_hashes(self.project.root)
        self.assertTrue(self.manuscripts)
        self.env = {k:v for k,v in os.environ.items()
                    if k not in ("NOVELFORGE_SETTINGS", "NOVELFORGE_PROJECTS")}
        self.env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"

    def stop_processes(self):
        for proc in reversed(self.processes):
            if proc.poll() is None:
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                               capture_output=True, check=False)
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()

    def spawn(self, path):
        # The test executable is copied beneath SANDBOX, and portable paths
        # resolve beside the EXE rather than the test runner's working folder.
        self.assertEqual(Path(path), self.target)
        proc = subprocess.Popen([str(path)], cwd=str(self.folder), env=self.env)
        self.processes.append(proc)
        return proc

    def open_window(self, proc):
        deadline=time.monotonic()+60
        hwnd=0
        while not hwnd and time.monotonic()<deadline and proc.poll() is None:
            for pid in owned_processes(proc.pid):
                hwnd=find_window(self.title,pid,.3)
                if hwnd:break
        self.assertTrue(hwnd, f"no real packaged GUI window: exit={proc.poll()}")
        self.assertIsNone(proc.poll(), "packaged app exited before verification")
        return hwnd

    def close_window(self, proc, hwnd):
        ctypes.windll.user32.PostMessageW(hwnd,WM_CLOSE,0,0)
        self.assertEqual(proc.wait(timeout=45),0)

    def stage(self, old_process):
        staging = Path(tempfile.mkdtemp(prefix=updater.STAGING_PREFIX, dir=self.folder))
        helper = staging / "helper.exe"
        candidate = staging / "candidate.exe"
        shutil.copyfile(self.old_source, helper)
        shutil.copyfile(self.new_source, candidate)
        major, minor, patch_version = updater.version_tuple(APP_VERSION)
        token = "cd"*24
        plan = {"version":f"{major}.{minor}.{patch_version+1}",
                "target":self.target.name, "old_sha":self.old_hash,
                "new_sha":self.new_hash, "parent_pid":old_process.pid, "token":token}
        (staging/"plan.json").write_text(json.dumps(plan),encoding="utf-8")
        return staging,helper,token

    def assert_projects_unchanged(self):
        self.assertEqual(docx_hashes(self.project.root),self.manuscripts)
        saved=json.loads(self.settings.read_text(encoding="utf-8"))
        for k,v in self.preferences.items():
            self.assertEqual(saved.get(k),v,k)

    def test_actual_native_update_and_restart(self):
        old=self.spawn(self.target)
        hwnd=self.open_window(old)
        staging,helper,token=self.stage(old)
        verified_settings=[]
        launched=[]
        def close_and_wait(pid):
            # Native production WaitForSingleObject, not an injected no-op.
            self.assertEqual(pid,old.pid)
            ctypes.windll.user32.PostMessageW(hwnd,WM_CLOSE,0,0)
            updater._wait_parent(pid)
            self.assertEqual(old.wait(timeout=5),0)
            # Snapshot after NORMAL close, before the updater touches the EXE.
            self.assert_projects_unchanged()
            verified_settings.append(digest(self.settings))
        def launch(path):
            self.assertEqual(digest(self.settings),verified_settings[0],
                             "updater changed settings between old exit and restart")
            self.assertEqual(docx_hashes(self.project.root),self.manuscripts)
            self.assertEqual(digest(path),self.new_hash)
            proc=self.spawn(path);launched.append(proc);return proc
        previous=updater.apply_staged(helper,token,wait_parent=close_and_wait,
            spawn=launch,trusted_hash=lambda r:self.new_hash)
        self.assertEqual(digest(self.target),self.new_hash)
        self.assertEqual(digest(previous),self.old_hash)
        self.assertEqual(digest(self.old_source),self.old_hash)
        self.assertEqual(digest(self.new_source),self.new_hash)
        self.assertEqual(len(launched),1)
        new=launched[0]
        new_hwnd=self.open_window(new)
        self.close_window(new,new_hwnd)
        self.assert_projects_unchanged()
        self.assertFalse((self.folder/"novelforge-errors.log").exists())

    def test_actual_native_rollback_on_injected_startup_failure(self):
        old=self.spawn(self.target)
        hwnd=self.open_window(old)
        staging,helper,token=self.stage(old)
        verified_settings=[]
        restarted=[]
        def close_and_wait(pid):
            self.assertEqual(pid,old.pid)
            ctypes.windll.user32.PostMessageW(hwnd,WM_CLOSE,0,0)
            updater._wait_parent(pid)
            self.assertEqual(old.wait(timeout=5),0)
            verified_settings.append(digest(self.settings))
        def launch(path):
            self.assertEqual(digest(self.settings),verified_settings[0])
            if digest(path)==self.new_hash:
                # Fault injection at the OS process launch boundary, after
                # the real EXE replacement; the fallback is a real old GUI.
                raise OSError("synthetic CreateProcess startup failure")
            self.assertEqual(digest(path),self.old_hash)
            proc=self.spawn(path);restarted.append(proc);return proc
        with self.assertRaises(OSError):
            updater.apply_staged(helper,token,wait_parent=close_and_wait,
                spawn=launch,trusted_hash=lambda r:self.new_hash)
        self.assertEqual(digest(self.target),self.old_hash)
        self.assertEqual(len(restarted),1)
        restored=restarted[0]
        restored_hwnd=self.open_window(restored)
        self.close_window(restored,restored_hwnd)
        self.assert_projects_unchanged()


@unittest.skipUnless(sys.platform=="win32", "requires native Windows Tk editor")
class NativeUpdaterUnsavedDraft(unittest.TestCase):
    def test_real_editor_external_conflict_blocks_update(self):
        box=Sandbox(title="Updater Conflict Check",name="updater_conflict").start()
        self.addCleanup(box.stop)
        app=box.app
        scene=app.project.data.scenes[0]
        app.tree.selection_set(f"scene:{scene.id}")
        box.pump(.5)
        self.assertEqual(app.current_scene_id,scene.id)
        app.editor.text.insert("end"," UNSAVED WRITER PROSE")
        box.pump(.3)
        self.assertTrue(app._editor_dirty)
        original=app.editor.get_value()
        path=app.project.abs(scene.docx)
        docxio.write_prose(path,scene.title,"EXTERNAL WORD EDIT")
        external=path.read_bytes()
        staged=Mock()
        staged.release.version="9.0.0"
        with patch("novelforge.ui.app.messagebox.askyesno",return_value=True), \
             patch("novelforge.ui.app.messagebox.showerror"), \
             patch.object(updater,"launch_helper") as launch:
            app._confirm_install_update(staged)
        launch.assert_not_called()
        staged.discard.assert_called_once()
        self.assertEqual(app.editor.get_value(),original)
        self.assertTrue(app._editor_dirty)
        self.assertTrue(app.winfo_exists())
        self.assertEqual(path.read_bytes(),external)
        self.assertFalse(box.errors)


@unittest.skipUnless(
    sys.platform=="win32" and os.environ.get("NOVELFORGE_TEST_FROZEN_OLD") and
    os.environ.get("NOVELFORGE_TEST_FROZEN_NEW"),
    "requires two distinct CI-only fixture launcher EXEs",
)
class FrozenHelperAcceptance(unittest.TestCase):
    """Actual packaged helper process, not source-Python invocation of apply_staged."""
    def test_full_frozen_helper_protocol(self):
        with tempfile.TemporaryDirectory(prefix="nf_frozen_",dir=SANDBOX) as temp:
            root=Path(temp).resolve()
            old_source=Path(os.environ["NOVELFORGE_TEST_FROZEN_OLD"]).resolve()
            new_source=Path(os.environ["NOVELFORGE_TEST_FROZEN_NEW"]).resolve()
            old_hash,new_hash=digest(old_source),digest(new_source)
            self.assertNotEqual(old_hash,new_hash)
            target=root/"NovelForge.exe"
            shutil.copyfile(old_source,target)
            project=build_demo_novel(root/"Projects","Frozen Helper Synthetic Novel")
            before=docx_hashes(project.root)
            self.assertTrue(before)
            settings=root/"novelforge-settings.json"
            preferences={"last_project":str(project.root),"theme":"monochrome",
                         "editor_font_size":16,"default_daily_target":1777,
                         "backup_on_open":False,"backup_on_close":False}
            settings.write_text(json.dumps(preferences),encoding="utf-8")
            (root/"fixture-test-only.json").write_text('{"synthetic":true}',encoding="utf-8")
            major,minor,patch_version=updater.version_tuple(APP_VERSION)
            version=f"{major}.{minor}.{patch_version+1}"
            release=updater.Release(version)
            stage=Path(tempfile.mkdtemp(prefix=updater.STAGING_PREFIX,dir=root))
            shutil.copyfile(new_source,stage/"candidate.exe")
            (stage/"fixture-sha256.txt").write_text(f"{new_hash}  {release.filename}\n",encoding="utf-8")
            ready=root/"fixture-ready.json"
            env={k:v for k,v in os.environ.items()
                 if k not in ("NOVELFORGE_SETTINGS","NOVELFORGE_PROJECTS")}
            env["PYINSTALLER_RESET_ENVIRONMENT"]="1"
            old=subprocess.Popen([str(target)],cwd=str(root),env=env)
            new_pid=None;helper_pid=None
            def wait_json(path, predicate=lambda obj:True,timeout=75):
                until=time.monotonic()+timeout
                while time.monotonic()<until:
                    try:
                        obj=json.loads(path.read_text(encoding="utf-8"))
                        if predicate(obj):return obj
                    except (OSError, ValueError):
                        pass
                    if (stage/"fixture-helper-error.json").exists():
                        self.fail((stage/"fixture-helper-error.json").read_text(encoding="utf-8"))
                    time.sleep(.2)
                self.fail(f"Fixture data did not arrive: {path.name}")
            def wait_owned_exit(pid, expected_path):
                """Wait for the exact fixture process and one-file bootloader.

                A Python child finishing is not sufficient: the PyInstaller
                parent can still hold its EXE open while unloading its bundle.
                Verify executable identity before waiting on a possibly reused PID.
                """
                if not isinstance(pid, int) or pid <= 0:
                    self.fail("Missing fixture process identity")
                kernel=ctypes.WinDLL("kernel32",use_last_error=True)
                kernel.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32]
                kernel.OpenProcess.restype=ctypes.c_void_p
                kernel.QueryFullProcessImageNameW.argtypes=[ctypes.c_void_p,ctypes.c_uint32,ctypes.c_wchar_p,ctypes.POINTER(ctypes.c_uint32)]
                kernel.QueryFullProcessImageNameW.restype=ctypes.c_int
                kernel.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_uint32]
                kernel.WaitForSingleObject.restype=ctypes.c_uint32
                kernel.CloseHandle.argtypes=[ctypes.c_void_p]
                handle=kernel.OpenProcess(0x101000,False,pid)
                if not handle:
                    self.assertEqual(ctypes.get_last_error(),87,"Cannot establish fixture process state")
                    return
                try:
                    buffer=ctypes.create_unicode_buffer(32768)
                    size=ctypes.c_uint32(len(buffer))
                    if not kernel.QueryFullProcessImageNameW(handle,0,buffer,ctypes.byref(size)):
                        # The child may have exited between OpenProcess and query.
                        self.assertEqual(kernel.WaitForSingleObject(handle,0),0,"Fixture process identity unavailable")
                        return
                    if Path(buffer.value).resolve()!=expected_path.resolve():
                        return  # PID reused or parent is not the fixture bootloader.
                    self.assertEqual(kernel.WaitForSingleObject(handle,45000),0,"Fixture executable did not exit")
                finally:
                    kernel.CloseHandle(handle)

            def terminate_owned(pid,expected_path):
                # Test cleanup must never kill an unrelated process whose PID
                # has been reused. Verify the actual executable path first.
                if not isinstance(pid,int):return
                kernel=ctypes.WinDLL("kernel32",use_last_error=True)
                kernel.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32]
                kernel.OpenProcess.restype=ctypes.c_void_p
                kernel.QueryFullProcessImageNameW.argtypes=[ctypes.c_void_p,ctypes.c_uint32,
                    ctypes.c_wchar_p,ctypes.POINTER(ctypes.c_uint32)]
                kernel.QueryFullProcessImageNameW.restype=ctypes.c_int
                kernel.CloseHandle.argtypes=[ctypes.c_void_p]
                handle=kernel.OpenProcess(0x1000,False,pid)
                if not handle:return
                try:
                    buffer=ctypes.create_unicode_buffer(32768)
                    size=ctypes.c_uint32(len(buffer))
                    if kernel.QueryFullProcessImageNameW(handle,0,buffer,ctypes.byref(size)):
                        if os.path.normcase(buffer.value)==os.path.normcase(str(expected_path)):
                            subprocess.run(["taskkill","/PID",str(pid),"/T","/F"],capture_output=True,check=False)
                finally:
                    kernel.CloseHandle(handle)
            try:
                old_marker=wait_json(ready,lambda obj:obj.get("version")==APP_VERSION)
                self.assertEqual(old_marker["project"],"Frozen Helper Synthetic Novel")
                old_hwnd=find_window("Frozen Helper Synthetic Novel - NovelForge",old_marker["pid"],30)
                self.assertTrue(old_hwnd,"old actual GUI did not open")
                # The real UI calls _confirm_install_update, performs strict
                # saves, launches a copy of its own frozen executable, and closes.
                request=root/"fixture-install-request.json"
                temporary=request.with_suffix(".tmp")
                temporary.write_text(json.dumps({"folder":stage.name,"version":version,"sha":new_hash}),encoding="utf-8")
                os.replace(temporary,request)
                self.assertEqual(old.wait(timeout=60),0)
                start=wait_json(stage/"fixture-helper-started.json")
                helper_pid=start["pid"]
                self.assertEqual(start["version"],APP_VERSION)
                changed=wait_json(ready,lambda obj:obj.get("version")==version,timeout=100)
                new_pid=changed["pid"]
                self.assertEqual(changed["project"],"Frozen Helper Synthetic Novel")
                done=wait_json(stage/"fixture-helper-done.json")
                self.assertEqual(done["result"],0)
                wait_owned_exit(helper_pid,stage/"helper.exe")
                wait_owned_exit(start["bootloader_pid"],stage/"helper.exe")
                self.assertEqual(digest(target),new_hash)
                self.assertEqual(digest(stage/"previous.exe"),old_hash)
                self.assertEqual(digest(old_source),old_hash)
                self.assertEqual(digest(new_source),new_hash)
                self.assertEqual(docx_hashes(project.root),before)
                saved=json.loads(settings.read_text(encoding="utf-8"))
                for k,v in preferences.items():self.assertEqual(saved.get(k),v,k)
                self.assertFalse(updater._lock_path(target).exists())
                hwnd=find_window("Frozen Helper Synthetic Novel - NovelForge",new_pid,30)
                self.assertTrue(hwnd,"new actual GUI did not open")
                ctypes.windll.user32.PostMessageW(hwnd,WM_CLOSE,0,0)
                wait_owned_exit(new_pid,target)
                wait_owned_exit(changed["bootloader_pid"],target)
                self.assertEqual(docx_hashes(project.root),before)
                self.assertFalse((root/"novelforge-errors.log").exists())
            finally:
                if old.poll() is None:
                    subprocess.run(["taskkill","/PID",str(old.pid),"/T","/F"],capture_output=True,check=False)
                    old.wait(timeout=15)
                # If an error occurred before a marker was collected, read the
                # marker only from this exact synthetic staging/portable folder.
                for marker,expected in ((stage/"fixture-helper-started.json",stage/"helper.exe"),(ready,target)):
                    try:
                        pid=json.loads(marker.read_text(encoding="utf-8"))["pid"]
                        terminate_owned(pid,expected)
                    except (OSError,ValueError,KeyError):
                        pass
