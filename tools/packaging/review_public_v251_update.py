"""One-time isolated Windows UI acceptance against the actual public release.
No mocks, staging injections, custom feeds, or rebuilt executables.
"""
import ctypes
import hashlib
import json
import os
import shutil
import subprocess
import time
from ctypes import wintypes
from pathlib import Path

from tests import SANDBOX, require_isolation
require_isolation()
from tests.test_packaged_updater import docx_hashes
from tools.uishots.seed import build_demo_novel

u = ctypes.windll.user32
k = ctypes.windll.kernel32
for fun, args, restype in [
    (u.GetMenu, [wintypes.HWND], wintypes.HMENU),
    (u.GetSubMenu, [wintypes.HMENU, ctypes.c_int], wintypes.HMENU),
    (u.GetMenuItemCount, [wintypes.HMENU], ctypes.c_int),
    (u.GetMenuItemID, [wintypes.HMENU, ctypes.c_int], wintypes.UINT),
    (u.GetMenuStringW, [wintypes.HMENU, wintypes.UINT, wintypes.LPWSTR, ctypes.c_int, wintypes.UINT], ctypes.c_int),
    (u.PostMessageW, [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM], wintypes.BOOL),
    (u.GetDlgItem, [wintypes.HWND, ctypes.c_int], wintypes.HWND),
    (k.OpenProcess, [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE),
    (k.QueryFullProcessImageNameW, [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)], wintypes.BOOL),
    (k.CloseHandle, [wintypes.HANDLE], wintypes.BOOL),
]:
    fun.argtypes, fun.restype = args, restype
CALLBACK = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
u.EnumWindows.argtypes = [CALLBACK,wintypes.LPARAM]
u.EnumChildWindows.argtypes = [wintypes.HWND,CALLBACK,wintypes.LPARAM]
u.GetWindowThreadProcessId.argtypes = [wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
u.GetWindowTextLengthW.argtypes = [wintypes.HWND]
u.GetWindowTextW.argtypes = [wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
u.IsWindowVisible.argtypes = [wintypes.HWND]

def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def title(hwnd):
    n = u.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    u.GetWindowTextW(hwnd,buf,n+1)
    return buf.value

def owner(hwnd):
    p = wintypes.DWORD()
    u.GetWindowThreadProcessId(hwnd,ctypes.byref(p))
    return p.value

def image(pid):
    h = k.OpenProcess(0x1000,False,pid)
    if not h:return None
    try:
        b=ctypes.create_unicode_buffer(32768); n=wintypes.DWORD(len(b))
        if k.QueryFullProcessImageNameW(h,0,b,ctypes.byref(n)):return Path(b.value).resolve()
    finally:k.CloseHandle(h)

def windows():
    result=[]
    def each(hwnd,_):
        if u.IsWindowVisible(hwnd):result.append(hwnd)
        return True
    u.EnumWindows(CALLBACK(each),0)
    return result

def children(hwnd):
    result=[]
    def each(child,_):
        result.append((child,title(child)))
        return True
    u.EnumChildWindows(hwnd,CALLBACK(each),0)
    return result

def wait_for(text, path, timeout=90):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        for hwnd in windows():
            if image(owner(hwnd))!=path:continue
            caption=title(hwnd)
            if caption==text:return hwnd
            if caption=="NovelForge update" and text!="NovelForge update":
                raise AssertionError(f"Updater error: {children(hwnd)}")
        time.sleep(.25)
    raise AssertionError(f"Timed out on {text!r}; owned windows: {[(title(h),children(h)) for h in windows() if image(owner(h))==path]}")

def run_command_palette(hwnd,path):
    u.GetForegroundWindow.restype=wintypes.HWND
    u.SetForegroundWindow.argtypes=[wintypes.HWND]
    u.keybd_event.argtypes=[wintypes.BYTE,wintypes.BYTE,wintypes.DWORD,ctypes.c_size_t]
    def focus_guard():
        assert image(owner(u.GetForegroundWindow()))==path,"Synthetic app is not foreground"
    def key(vk,up=False):
        u.keybd_event(vk,0,2 if up else 0,0)
    def press(vk):
        key(vk);key(vk,True);time.sleep(.04)
    u.SetForegroundWindow(hwnd)
    time.sleep(1)
    focus_guard()
    key(0x11);key(0x10);press(0x50);key(0x10,True);key(0x11,True)
    time.sleep(1)
    focus_guard()
    for ch in "check for updates":
        press(32 if ch==" " else ord(ch.upper()))
    time.sleep(.5)
    focus_guard()
    press(0x0D)

def approve(caption, expected, path):
    hwnd=wait_for(caption,path,180)
    body=" ".join(s for _,s in children(hwnd))
    assert expected in body, body
    button=u.GetDlgItem(hwnd,6) # IDYES
    assert button, (caption,children(hwnd))
    print("Actual native consent dialog:",caption, body,flush=True)
    assert u.PostMessageW(button,0x00F5,0,0) # BM_CLICK

root=SANDBOX/"public-portable"
root.mkdir()
target=(root/"NovelForge.exe").resolve()
old=Path(os.environ["NF_PUBLIC_OLD"]).resolve()
old_hash=sha(old)
expected_new=os.environ["NF_PUBLIC_NEW_SHA"]
assert old_hash!=expected_new
shutil.copyfile(old,target)
project=build_demo_novel(root/"Projects","Public Upgrade Synthetic Novel")
settings=root/"novelforge-settings.json"
preferences={"last_project":str(project.root),"theme":"monochrome","editor_font_size":17,
             "default_daily_target":1234,"backup_on_open":False,"backup_on_close":False}
settings.write_text(json.dumps(preferences),encoding="utf-8")
before=docx_hashes(project.root)
assert before
env={a:b for a,b in os.environ.items() if a not in ("NOVELFORGE_SETTINGS","NOVELFORGE_PROJECTS")}
env["PYINSTALLER_RESET_ENVIRONMENT"]="1"
old_process=subprocess.Popen([str(target)],cwd=root,env=env)
app_title="Public Upgrade Synthetic Novel - NovelForge"
try:
    original=wait_for(app_title,target)
    original_pid=owner(original)
    assert sha(target)==old_hash
    print("Invoking actual command palette Ctrl+Shift+P > Check for Updates from public 2.5.0 executable",flush=True)
    run_command_palette(original,target)
    approve("Download NovelForge update","Version 2.5.1 is available",target)
    approve("Install verified update","NovelForge 2.5.1 is downloaded and matches the official release checksum",target)
    assert old_process.wait(timeout=180)==0
    end=time.monotonic()+180
    while time.monotonic()<end:
        if target.is_file() and sha(target)==expected_new:break
        time.sleep(.5)
    else:raise AssertionError("Actual public executable was not installed")
    opened=wait_for(app_title,target,90)
    assert owner(opened)!=original_pid,"Original GUI did not restart"
    # The old real frozen helper independently fetches the official checksum.
    # Wait for its startup observation and lock release before closing.
    end=time.monotonic()+45
    while time.monotonic()<end:
        if not list(root.glob(".novelforge-update-*.lock")):break
        time.sleep(.25)
    assert not list(root.glob(".novelforge-update-*.lock")),"Frozen helper did not release update lock"
    backups=list(root.glob(".novelforge-update-*/previous.exe"))
    if not backups:backups=[p for p in root.rglob("previous.exe")]
    assert len(backups)==1 and sha(backups[0])==old_hash, backups
    assert sha(target)==expected_new
    assert sha(old)==old_hash
    assert docx_hashes(project.root)==before
    saved=json.loads(settings.read_text(encoding="utf-8"))
    assert all(saved.get(key)==value for key,value in preferences.items()),saved
    assert not (root/"novelforge-errors.log").exists()
    print("Actual public 2.5.0 to 2.5.1 update and restart verified. SHA256:",sha(target),flush=True)
    print("Synthetic manuscript DOCX hashes and selected settings preserved; previous EXE retained.",flush=True)
    assert u.PostMessageW(opened,0x0010,0,0)
    end=time.monotonic()+45
    while time.monotonic()<end and image(owner(opened))==target:time.sleep(.25)
    assert docx_hashes(project.root)==before
finally:
    for hwnd in windows():
        pid=owner(hwnd)
        p=image(pid)
        if p is not None and (p==target or root in p.parents):
            subprocess.run(["taskkill","/PID",str(pid),"/T","/F"],capture_output=True,check=False)
    if old_process.poll() is None:
        subprocess.run(["taskkill","/PID",str(old_process.pid),"/T","/F"],capture_output=True,check=False)
