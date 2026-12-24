"""Open a real one-file Windows executable against isolated synthetic data."""
import ctypes
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
from ctypes import wintypes
from pathlib import Path

from tests import SANDBOX, require_isolation
require_isolation()
from novelforge import config
from tests.test_launch import find_window, WM_CLOSE, assert_native_maximized
from tools.uishots.seed import build_demo_novel


def owned_processes(parent):
    """PyInstaller one-file bootloader spawns its own child; only inspect descendants."""
    kernel = ctypes.windll.kernel32
    class Entry(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260),
        ]
    kernel.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
    kernel.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    snapshot = kernel.CreateToolhelp32Snapshot(2, 0)
    if snapshot == ctypes.c_void_p(-1).value:
        return {parent}
    mapping = {}
    try:
        entry = Entry()
        entry.dwSize = ctypes.sizeof(entry)
        valid = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while valid:
            mapping[entry.th32ProcessID] = entry.th32ParentProcessID
            valid = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snapshot)
    result = {parent}
    while True:
        children = {pid for pid, ppid in mapping.items() if ppid in result}
        if children <= result:
            return result
        result |= children


@unittest.skipUnless(sys.platform == "win32" and os.environ.get("NOVELFORGE_TEST_EXE"),
                     "requires a Windows executable under test")
class PackagedLaunch(unittest.TestCase):
    def test_portable_fresh_start_existing_novel_and_backup(self):
        folder = SANDBOX / "portable-exe"
        folder.mkdir(exist_ok=True)
        source = Path(os.environ["NOVELFORGE_TEST_EXE"]).resolve()
        exe = folder / "NovelForge.exe"
        shutil.copyfile(source, exe)
        other_cwd = SANDBOX / "unrelated-cwd"
        other_cwd.mkdir(exist_ok=True)
        env = {k: v for k, v in os.environ.items()
               if k not in ("NOVELFORGE_SETTINGS", "NOVELFORGE_PROJECTS")}
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"

        def launch(title):
            proc = subprocess.Popen([str(exe)], cwd=str(other_cwd), env=env)
            try:
                deadline = time.monotonic() + 60
                hwnd = 0
                while not hwnd and time.monotonic() < deadline and proc.poll() is None:
                    for pid in owned_processes(proc.pid):
                        hwnd = find_window(title, pid, 0.30)
                        if hwnd:
                            break
                self.assertTrue(hwnd, f"no actual packaged window for {title!r}; exit={proc.poll()}")
                time.sleep(1)
                user32 = ctypes.windll.user32
                user32.GetWindowDpiAwarenessContext.argtypes = [wintypes.HWND]
                user32.GetWindowDpiAwarenessContext.restype = ctypes.c_void_p
                user32.GetAwarenessFromDpiAwarenessContext.argtypes = [ctypes.c_void_p]
                user32.GetAwarenessFromDpiAwarenessContext.restype = ctypes.c_int
                user32.GetDpiForWindow.argtypes = [wintypes.HWND]
                user32.GetDpiForWindow.restype = wintypes.UINT
                user32.IsZoomed.argtypes = [wintypes.HWND]
                user32.IsZoomed.restype = wintypes.BOOL
                awareness = user32.GetAwarenessFromDpiAwarenessContext(
                    user32.GetWindowDpiAwarenessContext(hwnd))
                dpi = user32.GetDpiForWindow(hwnd)
                self.assertEqual(awareness, 2, "frozen window is not per-monitor DPI aware")
                self.assertGreaterEqual(dpi, 96)
                self.assertTrue(user32.IsZoomed(hwnd), "initial window not maximized")
                screenshot_dir = os.environ.get("NOVELFORGE_STARTUP_SCREENSHOTS")
                screenshot = (Path(screenshot_dir) / ("welcome.png" if title == config.APP_NAME else "legacy-project.png")
                              if screenshot_dir else None)
                assert_native_maximized(self, hwnd, screenshot)
                print(f"Packaged window DPI={dpi}; awareness={awareness}; maximized={bool(user32.IsZoomed(hwnd))}")
                user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
                self.assertEqual(proc.wait(timeout=45), 0)
            finally:
                if proc.poll() is None:
                    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                                   capture_output=True, check=False)

        launch(config.APP_NAME)
        projects = folder / "Projects"
        self.assertTrue(projects.is_dir())
        self.assertEqual(list(projects.iterdir()), [])
        self.assertFalse((other_cwd / "Projects").exists())
        novel = build_demo_novel(projects, "Packaged Launch Novel")
        settings = folder / "novelforge-settings.json"
        settings.write_text(json.dumps({"last_project": str(novel.root),
                          "theme": "monochrome", "backup_on_open": False,
                          "window_geometry": "640x480+20+20", "window_state": "normal",
                          "backup_on_close": True}), encoding="utf-8")
        before = {p: p.read_bytes() for p in novel.root.rglob("*.docx")}
        launch(f"Packaged Launch Novel - {config.APP_NAME}")
        saved = json.loads(settings.read_text(encoding="utf-8"))
        self.assertEqual(saved.get("last_project"), str(novel.root))
        self.assertRegex(saved.get("window_geometry", ""), r"^\d+x\d+")
        self.assertTrue(list((novel.root / "_Backups").glob("*(close).zip")))
        self.assertTrue(before)
        self.assertTrue(all(p.read_bytes() == content for p, content in before.items()))
        self.assertFalse((folder / "novelforge-errors.log").exists())
        self.assertFalse((other_cwd / "novelforge-settings.json").exists())
