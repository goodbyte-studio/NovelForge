import ctypes
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import Mock, patch

from novelforge.ui.dpi import (enable_windows_dpi, initial_window_dpi,
                               should_maximize, maximize_window, current_window_state)


class WindowsDpi(unittest.TestCase):
    def test_false_context_does_not_skip_fallback(self):
        u = Mock()
        u.GetAwarenessFromDpiAwarenessContext.return_value = 0
        u.SetProcessDpiAwarenessContext.return_value = 0
        shcore = Mock()
        shcore.SetProcessDpiAwareness.return_value = 0
        self.assertEqual(enable_windows_dpi(u, shcore, platform="win32"), "per-monitor")
        self.assertEqual(u.SetProcessDpiAwarenessContext.call_count, 2)
        first = u.SetProcessDpiAwarenessContext.call_args_list[0].args[0]
        self.assertIsInstance(first, ctypes.c_void_p)
        self.assertEqual(first.value, ctypes.c_void_p(-4).value)
        shcore.SetProcessDpiAwareness.assert_called_once_with(2)

    def test_preserves_manifest_mode(self):
        u = Mock()
        u.GetAwarenessFromDpiAwarenessContext.return_value = 2
        self.assertEqual(enable_windows_dpi(u, Mock(), platform="win32"), "per-monitor")
        u.SetProcessDpiAwarenessContext.assert_not_called()

    def test_explicit_legacy_fallback_and_native_other_platforms(self):
        u = Mock()
        u.GetAwarenessFromDpiAwarenessContext.return_value = 0
        u.SetProcessDpiAwarenessContext.return_value = False
        shcore = Mock()
        shcore.SetProcessDpiAwareness.return_value = -1
        u.SetProcessDPIAware.return_value = True
        self.assertEqual(enable_windows_dpi(u, shcore, platform="win32"), "system")
        u.SetProcessDPIAware.assert_called_once_with()
        self.assertEqual(enable_windows_dpi(platform="linux"), "native")
        self.assertEqual(enable_windows_dpi(platform="darwin"), "native")

    def test_real_hwnd_dpi_overrides_tk_and_good_fallback(self):
        u, root = Mock(), Mock()
        root.winfo_id.return_value = 1234
        root.winfo_fpixels.return_value = 96
        u.GetDpiForWindow.return_value = 144
        self.assertEqual(initial_window_dpi(root, user32=u, platform="win32"), 144.0)
        u.GetDpiForWindow.assert_called_once_with(1234)
        u.GetDpiForWindow.return_value = 0
        self.assertEqual(initial_window_dpi(root, user32=u, platform="win32"), 96.0)
        root.winfo_fpixels.return_value = 120
        self.assertEqual(initial_window_dpi(root, user32=u, platform="linux"), 120.0)

    def test_every_launch_maximized_despite_legacy_geometry(self):
        self.assertTrue(should_maximize("", ""))
        self.assertTrue(should_maximize("1000x700+20+20", ""))
        self.assertTrue(should_maximize("", "normal"))
        self.assertTrue(should_maximize("1000x700", "zoomed"))
        self.assertTrue(should_maximize("640x480+1920+0", "iconic"))
        root = Mock()
        self.assertTrue(maximize_window(root))
        root.state.assert_called_with("zoomed")
        root.state.return_value = "zoomed"
        self.assertEqual(current_window_state(root), "zoomed")

    def test_fallback_fills_work_area_without_kiosk_mode(self):
        from unittest.mock import patch
        root = Mock()
        root.state.side_effect = RuntimeError("unsupported")
        root.attributes.side_effect = RuntimeError("unsupported")
        with patch("novelforge.ui.widgets.usable_area", return_value=(20, 30, 700, 500)):
            self.assertTrue(maximize_window(root))
        root.geometry.assert_called_once_with("700x500+20+30")
        root.attributes.assert_called_once_with("-zoomed", True)

    def test_monitor_work_area_is_not_stale_primary_cache(self):
        from novelforge.ui.dpi import windows_monitor_work_area
        root = Mock()
        root.master = None
        root.winfo_id.return_value = 1234
        native = Mock()
        native.MonitorFromWindow.return_value = 456
        def info(_monitor, pointer):
            info = pointer._obj
            info.rcWork.left = -1600
            info.rcWork.top = 0
            info.rcWork.right = 0
            info.rcWork.bottom = 860
            return True
        native.GetMonitorInfoW.side_effect = info
        self.assertEqual(windows_monitor_work_area(root, user32=native,
                        platform="win32"), (-1600, 0, 1600, 860))
        native.MonitorFromWindow.assert_called_once_with(1234, 2)
        # An unplaced child is anchored to the owner's current screen.
        child = Mock()
        child.winfo_ismapped.return_value = False
        child.master.winfo_toplevel.return_value = root
        self.assertEqual(windows_monitor_work_area(child,user32=native,
                        platform="win32"), (-1600, 0, 1600, 860))
        with patch("novelforge.ui.dpi.windows_monitor_work_area",
                   side_effect=[(0,0,1920,1040),(-1600,0,1600,860)]):
            from novelforge.ui.widgets import screen_work_area
            self.assertEqual(screen_work_area(root),(0,0,1920,1040))
            self.assertEqual(screen_work_area(child),(-1600,0,1600,860))

    def test_scaled_minimum_never_exceeds_small_work_area(self):
        from unittest.mock import patch
        from novelforge.ui.widgets import fit_size
        with patch("novelforge.ui.widgets.usable_area", return_value=(0, 0, 500, 350)), \
             patch("novelforge.ui.widgets.display_scale", return_value=2.0):
            self.assertEqual(fit_size(Mock(), 900, 600), (500, 350))

    def test_executable_manifest_declares_per_monitor_v2_without_elevation(self):
        root = ET.parse(Path(__file__).resolve().parents[1] /
                        "tools/packaging/novelforge.manifest").getroot()
        settings = root.find(".//{http://schemas.microsoft.com/SMI/2016/WindowsSettings}dpiAwareness")
        self.assertEqual(settings.text, "PerMonitorV2, PerMonitor")
        privilege = root.find(".//{urn:schemas-microsoft-com:asm.v3}requestedExecutionLevel")
        self.assertEqual(privilege.attrib, {"level": "asInvoker", "uiAccess": "false"})
