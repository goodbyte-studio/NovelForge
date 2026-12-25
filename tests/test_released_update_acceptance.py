"""One-time live release acceptance; never runs against a user's installation.

Both binary versions and checksum manifests are the official public assets. The
exact prior released Python downloader stages the official candidate; the old
frozen production helper performs real verification, waiting, swap and restart.
The already-tested UI confirmation/save path is not automated in this test: it
constructs the exact plan after verifying a synthetic project is saved.
"""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

from tests import SANDBOX, require_isolation
require_isolation()
from novelforge import updater
from tests.test_packaged_launch import owned_processes
from tests.test_launch import find_window, WM_CLOSE
from tests.test_packaged_updater import digest, docx_hashes
from tools.uishots.seed import build_demo_novel

OLD_EXE = "NovelForge-2.3.1-Windows-x64.exe"
NEW_EXE = "NovelForge-2.4.0-Windows-x64.exe"
OLD_HASH = "838aa8ba563fdbff6c2175158975b5e0dc4be748446bb58031d5047ca3688522"
NEW_HASH = "753ee40e957ea21612ba21cf411016b71ec9502c385b316334de28aaf53e92e3"


def process_path(pid):
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
    kernel.QueryFullProcessImageNameW.restype=wintypes.BOOL
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=kernel.OpenProcess(0x1000,False,pid)
    if not handle:return None
    try:
        buffer=ctypes.create_unicode_buffer(32768)
        size=wintypes.DWORD(len(buffer))
        if kernel.QueryFullProcessImageNameW(handle,0,buffer,ctypes.byref(size)):
            return Path(buffer.value).resolve()
        return None
    finally:kernel.CloseHandle(handle)


@unittest.skipUnless(sys.platform=="win32" and all(os.environ.get(k) for k in
    ("NOVELFORGE_LIVE_OLD_DIR","NOVELFORGE_LIVE_NEW_DIR","NOVELFORGE_LIVE_OLD_SRC")),
    "requires explicitly staged real public releases in disposable Windows CI")
class ReleasedWindowsUpgrade(unittest.TestCase):
    def test_actual_public_release_upgrade(self):
        old_dir=Path(os.environ["NOVELFORGE_LIVE_OLD_DIR"])
        new_dir=Path(os.environ["NOVELFORGE_LIVE_NEW_DIR"])
        old_src=Path(os.environ["NOVELFORGE_LIVE_OLD_SRC"])
        old_hash=updater.parse_checksum((old_dir/"SHA256SUMS.txt").read_bytes(),OLD_EXE)
        new_hash=updater.parse_checksum((new_dir/"SHA256SUMS.txt").read_bytes(),NEW_EXE)
        self.assertEqual(old_hash,OLD_HASH);self.assertEqual(new_hash,NEW_HASH)
        self.assertEqual(digest(old_dir/OLD_EXE),OLD_HASH)
        root=Path(tempfile.mkdtemp(prefix="nf_live_upgrade_",dir=SANDBOX)).resolve()
        target=root/"NovelForge.exe"
        shutil.copyfile(old_dir/OLD_EXE,target)
        project=build_demo_novel(root/"Projects","Public Release Upgrade Synthetic Novel")
        before=docx_hashes(project.root);self.assertTrue(before)
        settings=root/"novelforge-settings.json"
        prefs={"last_project":str(project.root),"theme":"monochrome","editor_font_size":17,
               "default_daily_target":1234,"backup_on_open":False,"backup_on_close":False}
        settings.write_text(json.dumps(prefs),encoding="utf-8")
        env={k:v for k,v in os.environ.items() if k not in ("NOVELFORGE_SETTINGS","NOVELFORGE_PROJECTS","PYTHONPATH")}
        env["PYINSTALLER_RESET_ENVIRONMENT"]="1"
        # Execute the exact released prior downloader, without any mocked HTTP
        # responses. It verifies the official latest redirect + checksum/PE.
        code='''import sys,json; from pathlib import Path; from novelforge import APP_VERSION,updater
assert APP_VERSION == '2.3.1'
r=updater.check_latest(); assert r and r.version=='2.4.0',r
s=updater.download_release(r,Path(sys.argv[1]))
print(json.dumps({'folder':str(s.folder),'hash':s.expected_sha}))'''
        result=subprocess.run([sys.executable,"-c",code,str(target)],cwd=str(old_src),env=env,
                              capture_output=True,text=True,timeout=180,check=True)
        staged=json.loads(result.stdout.strip().splitlines()[-1]);stage=Path(staged["folder"]).resolve()
        self.assertEqual(stage.parent,root);self.assertEqual(staged["hash"],NEW_HASH)
        self.assertEqual(digest(stage/"candidate.exe"),NEW_HASH)
        self.assertEqual(digest(target),OLD_HASH)
        helper_path=stage/"helper.exe";shutil.copy2(target,helper_path)
        token=secrets.token_hex(24)
        title="Public Release Upgrade Synthetic Novel - NovelForge"
        old=subprocess.Popen([str(target)],cwd=str(root),env=env)
        helper=None;seen=set();new_pid=None
        try:
            deadline=time.monotonic()+60;hwnd=0
            while not hwnd and time.monotonic()<deadline and old.poll() is None:
                for pid in owned_processes(old.pid):
                    hwnd=find_window(title,pid,.2)
                    if hwnd:break
            self.assertTrue(hwnd,"the previous official executable did not open the novel")
            self.assertEqual(docx_hashes(project.root),before)
            plan={"version":"2.4.0","target":target.name,"old_sha":OLD_HASH,"new_sha":NEW_HASH,
                  "parent_pid":old.pid,"token":token}
            (stage/"plan.json").write_text(json.dumps(plan),encoding="utf-8")
            helper=subprocess.Popen([str(helper_path),"--apply-update",token],cwd=str(stage),env=env)
            ctypes.windll.user32.PostMessageW(hwnd,WM_CLOSE,0,0)
            self.assertEqual(old.wait(timeout=60),0)
            deadline=time.monotonic()+100;new_hwnd=0
            while time.monotonic()<deadline:
                seen |= owned_processes(helper.pid)
                for known in tuple(seen):seen |= owned_processes(known)
                for pid in tuple(seen):
                    if process_path(pid)==target:
                        new_hwnd=find_window(title,pid,.2)
                        if new_hwnd:new_pid=pid;break
                if new_hwnd and helper.poll()==0: break
                if helper.poll() not in (None,0):self.fail(f"production helper exited with {helper.returncode}")
                time.sleep(.1)
            self.assertEqual(helper.wait(timeout=10),0)
            self.assertTrue(new_hwnd,"the new official executable did not restart the same novel")
            self.assertEqual(process_path(new_pid),target)
            self.assertEqual(digest(target),NEW_HASH)
            self.assertEqual(digest(stage/"previous.exe"),OLD_HASH)
            self.assertEqual(digest(old_dir/OLD_EXE),OLD_HASH)
            self.assertFalse(updater._lock_path(target).exists())
            self.assertEqual(docx_hashes(project.root),before)
            saved=json.loads(settings.read_text(encoding="utf-8"))
            for k,v in prefs.items():self.assertEqual(saved.get(k),v,k)
            ctypes.windll.user32.PostMessageW(new_hwnd,WM_CLOSE,0,0)
            updater._wait_parent(new_pid)
            self.assertEqual(docx_hashes(project.root),before)
            self.assertFalse((root/"novelforge-errors.log").exists())
            print("Official v2.3.1 download -> original frozen helper -> verified v2.4.0 GUI and unchanged project/settings succeeded")
        finally:
            for proc in (helper,old):
                if proc is not None and proc.poll() is None:
                    subprocess.run(["taskkill","/PID",str(proc.pid),"/T","/F"],capture_output=True,check=False)
                    proc.wait(timeout=15)
            # Only verified fixture executables, never unrelated PID reuse.
            for pid in seen:
                if process_path(pid) in (target,helper_path):
                    subprocess.run(["taskkill","/PID",str(pid),"/T","/F"],capture_output=True,check=False)
