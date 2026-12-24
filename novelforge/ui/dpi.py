"""Windows process DPI awareness and startup display metrics.

No native window is created here. The manifest is authoritative for the
frozen executable; the fallback also supports the Python source launcher.
Only initial display metrics are applied; live cross-monitor relayout is
deliberately not attempted by this module.
"""
from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes


def _signature(fn, args, result):
    fn.argtypes = args
    fn.restype = result
    return fn


def _awareness(user32):
    try:
        get = _signature(user32.GetThreadDpiAwarenessContext, [], ctypes.c_void_p)
        value = get()
        awareness = _signature(user32.GetAwarenessFromDpiAwarenessContext,
                               [ctypes.c_void_p], ctypes.c_int)(value)
        return awareness if awareness in (0, 1, 2) else None
    except (AttributeError, OSError):
        return None


def enable_windows_dpi(user32=None, shcore=None, *, platform=None):
    """Return a verified mode (never interpret a failed BOOL as success)."""
    if (platform or sys.platform) != "win32":
        return "native"
    if user32 is None:
        try:
            user32 = ctypes.windll.user32
        except (AttributeError, OSError):
            return "unavailable"
    # If a manifest or host has already set the mode, Windows disallows
    # setting it again. Preserve it instead of attempting to lower it.
    current = _awareness(user32)
    if current in (1, 2):
        return "per-monitor" if current == 2 else "system"
    try:
        set_context = _signature(user32.SetProcessDpiAwarenessContext,
                                 [ctypes.c_void_p], wintypes.BOOL)
        if set_context(ctypes.c_void_p(-4)):
            return "per-monitor-v2"
        if set_context(ctypes.c_void_p(-3)):
            return "per-monitor"
    except (AttributeError, OSError):
        pass
    if shcore is None:
        try:
            shcore = ctypes.windll.shcore
        except (AttributeError, OSError):
            pass
    if shcore is not None:
        try:
            set_process = _signature(shcore.SetProcessDpiAwareness,
                                     [ctypes.c_int], ctypes.c_long)
            # S_OK == 0; prefer per-monitor v1, then system awareness.
            for mode, label in ((2, "per-monitor"), (1, "system")):
                if set_process(mode) == 0:
                    return label
        except (AttributeError, OSError):
            pass
    try:
        if _signature(user32.SetProcessDPIAware, [], wintypes.BOOL)():
            return "system"
    except (AttributeError, OSError):
        pass
    current = _awareness(user32)
    return {1: "system", 2: "per-monitor"}.get(current, "unavailable")


def initial_window_dpi(root, *, user32=None, platform=None):
    """Effective OS DPI of the actual Windows HWND; native Tk metrics elsewhere."""
    if (platform or sys.platform) == "win32":
        try:
            if user32 is None:
                user32 = ctypes.windll.user32
            get = _signature(user32.GetDpiForWindow, [wintypes.HWND], wintypes.UINT)
            dpi = int(get(root.winfo_id()))
            if 48 <= dpi <= 768:
                return float(dpi)
        except (AttributeError, OSError, ValueError, TypeError):
            pass
    try:
        dpi = float(root.winfo_fpixels("1i"))
        if 48 <= dpi <= 768:
            return dpi
    except Exception:
        pass
    return 96.0


def windows_monitor_work_area(window, *, user32=None, platform=None):
    """Current nearest monitor's work area; None when Win32 is unavailable."""
    if (platform or sys.platform) != "win32":
        return None

    class MonitorInfo(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD),
                    ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                    ("dwFlags", wintypes.DWORD)]

    try:
        if user32 is None:
            user32 = ctypes.windll.user32
        # Newly created tool windows haven't been placed yet. Center them on
        # their owner's monitor rather than inheriting a default primary screen.
        owner = getattr(window, "master", None)
        if owner is not None and not window.winfo_ismapped():
            window = owner.winfo_toplevel()
        monitor_from = _signature(user32.MonitorFromWindow,
                                  [wintypes.HWND, wintypes.DWORD],
                                  wintypes.HMONITOR)
        monitor = monitor_from(window.winfo_id(), 2)  # nearest monitor
        if not monitor:
            return None
        info = MonitorInfo(cbSize=ctypes.sizeof(MonitorInfo))
        get_info = _signature(user32.GetMonitorInfoW,
                              [wintypes.HMONITOR, ctypes.POINTER(MonitorInfo)],
                              wintypes.BOOL)
        if get_info(monitor, ctypes.byref(info)):
            rect = info.rcWork
            width, height = rect.right - rect.left, rect.bottom - rect.top
            if width >= 320 and height >= 240:
                return rect.left, rect.top, width, height
    except (AttributeError, OSError, ValueError, TypeError, RuntimeError):
        pass
    return None


def should_maximize(geometry, state):
    """Every desktop launch starts maximized, including legacy settings.

    Keep the saved rectangle as a safe restore-down size, but never use the
    previous session's normal/minimized state to override this startup rule.
    """
    return True


def maximize_window(root):
    """Use the native maximized state, with a bounded non-kiosk fallback."""
    try:
        root.state("zoomed")
        return True
    except Exception:
        try:
            root.attributes("-zoomed", True)
            return True
        except Exception:
            # Some lightweight Linux window managers and old Tk builds have
            # neither maximized state. Keep window decorations and fill only
            # the available client area rather than entering kiosk fullscreen.
            try:
                from .widgets import usable_area
                left, top, width, height = usable_area(root)
                root.geometry(f"{width}x{height}+{left}+{top}")
                return True
            except Exception:
                return False


def current_window_state(root):
    try:
        if root.state() == "zoomed":
            return "zoomed"
    except Exception:
        pass
    try:
        if bool(int(root.attributes("-zoomed"))):
            return "zoomed"
    except Exception:
        pass
    return "normal"
