"""Guide behaviour, including native widget interaction when a display exists."""

import json
import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from tests import SANDBOX, require_isolation

require_isolation()
from novelforge import config
from novelforge.ui import startup_guide as guide
from novelforge.ui.app import App


class GuidePreferencesTests(unittest.TestCase):
    def test_defaults_and_future_versions(self):
        self.assertTrue(guide.needs_guide({}))
        for value in (None, "1", False, [], -1):
            self.assertTrue(guide.needs_guide({guide.GUIDE_KEY: value}))
        for value in (1, 10):
            prefs = {guide.GUIDE_KEY: value}
            self.assertFalse(guide.needs_guide(prefs))
            guide.record_seen(prefs)
            self.assertEqual(prefs[guide.GUIDE_KEY], value)

    def test_real_preferences_roundtrip_preserves_legacy_keys(self):
        path = SANDBOX / "guide_legacy.json"
        legacy = {"theme": "dark", "editor_font_size": 17, "custom_legacy_key": ["keep"]}
        path.write_text(json.dumps(legacy), encoding="utf-8")
        with patch.dict(os.environ, NOVELFORGE_SETTINGS=str(path)):
            first = config.Settings()
            self.assertTrue(guide.needs_guide(first))
            guide.record_seen(first)
            restored = config.Settings()
            self.assertFalse(guide.needs_guide(restored))
            for key, value in legacy.items():
                self.assertEqual(restored[key], value)

    def test_startup_only_schedules_when_no_project_is_present(self):
        fake = Mock()
        with patch.object(config, "settings", {"last_project": ""}), patch(
                "novelforge.ui.app.settings", {"last_project": ""}), patch(
                "novelforge.ui.app.list_projects", return_value=[]), patch.object(
                guide, "needs_guide", return_value=True):
            App._startup(fake)
            fake._show_welcome.assert_called_once()
            fake.after_idle.assert_called_once_with(fake.cmd_startup_guide)
        fake.reset_mock()
        with patch("novelforge.ui.app.settings", {"last_project": ""}), patch(
                "novelforge.ui.app.list_projects", return_value=[("Story", Path("synthetic"))]), patch.object(
                guide, "needs_guide", return_value=True):
            App._startup(fake)
            fake.load_project.assert_called_once_with(Path("synthetic"))
            fake.after_idle.assert_not_called()
        fake.reset_mock()
        with patch("novelforge.ui.app.settings", {"last_project": ""}), patch(
                "novelforge.ui.app.list_projects", return_value=[]), patch.object(
                guide, "needs_guide", return_value=False):
            App._startup(fake)
            fake.after_idle.assert_not_called()


class NativeGuideTests(unittest.TestCase):
    def test_fresh_launch_navigation_skip_restart_and_replay(self):
        from tests.gui_support import Sandbox
        # Restore the test suite's settings after this explicit first run.
        previous = config.settings.as_dict()
        config.settings[guide.GUIDE_KEY] = 0
        box = None
        restarted = None
        try:
            box = Sandbox(with_novel=False, name="startup-guide").start()
            app = box.app
            self.assertIsNone(app.project)
            window = app.startup_guide
            self.assertTrue(window.winfo_exists())
            self.assertTrue(app.welcome.winfo_ismapped())
            self.assertIn(guide.STEPS[0].title, window.text.get("1.0", "end"))
            self.assertTrue(window.back_button.instate(["disabled"]))
            window.next_button.invoke()
            box.pump(.1)
            self.assertEqual(window.index, 1)
            self.assertIn(guide.STEPS[1].title, window.text.get("1.0", "end"))
            window.back_button.invoke()
            self.assertEqual(window.index, 0)
            self.assertTrue(window.skip_button.winfo_ismapped())
            # Replay while open reuses the window.
            app.cmd_startup_guide()
            self.assertIs(app.startup_guide, window)
            # Capture actual native Tk screenshot(s) on Windows CI, if requested.
            evidence_dir = os.environ.get("NOVELFORGE_GUIDE_SCREENSHOTS")
            if evidence_dir:
                from tools.uishots.capture import capture
                target = Path(evidence_dir)
                target.mkdir(parents=True, exist_ok=True)
                app.cmd_theme("monochrome")
                window.dismiss()
                app.cmd_startup_guide()
                window = app.startup_guide
                box.pump(.3)
                capture(window, str(target / "guide-welcome.png"))
                window.next_button.invoke()
                window.next_button.invoke()
                box.pump(.2)
                capture(window, str(target / "guide-plan.png"))
            # Responsive UI: the native footer stays accessible at smaller sizes.
            window.geometry("455x340")
            box.pump(.2)
            for button in (window.skip_button, window.back_button, window.next_button):
                self.assertTrue(button.winfo_ismapped())
                self.assertLessEqual(button.winfo_rootx() + button.winfo_width(),
                                     window.winfo_rootx() + window.winfo_width())
                self.assertLessEqual(button.winfo_rooty() + button.winfo_height(),
                                     window.winfo_rooty() + window.winfo_height())
            window.skip_button.invoke()
            box.pump(.1)
            self.assertFalse(window.winfo_exists())
            self.assertFalse(guide.needs_guide(config.Settings()))
            self.assertIsNone(app.project)
            self.assertEqual(list(config.projects_root().iterdir()), [])
            self.assertEqual(box.errors, [])
            box.stop()
            box = None
            restarted = Sandbox(with_novel=False, name="startup-guide-restart").start()
            app = restarted.app
            self.assertIsNone(getattr(app, "startup_guide", None))
            # Verify replay through the actual Help menu rather than a mock.
            help_menu = app.nametowidget(app.menubar.entrycget("Help", "menu"))
            help_menu.invoke("Startup Guide")
            restarted.pump(.1)
            window = app.startup_guide
            self.assertEqual(window.index, 0)
            for index in range(1, len(guide.STEPS)):
                window.next_button.invoke()
                self.assertEqual(window.index, index)
                self.assertTrue(window.skip_button.winfo_ismapped())
            self.assertEqual(window.next_button.cget("text"), "Start writing")
            window.next_button.invoke()
            self.assertFalse(window.winfo_exists())
            help_menu.invoke("Startup Guide")
            restarted.pump(.1)
            window = app.startup_guide
            # Exercise the actual registered WM-close handler.
            window.tk.call(window.protocol("WM_DELETE_WINDOW"))
            self.assertFalse(window.winfo_exists())
            self.assertEqual(restarted.errors, [])
        finally:
            if box is not None:
                box.stop()
            if restarted is not None:
                restarted.stop()
            config.settings.update(previous)
            if guide.GUIDE_KEY not in previous:
                config.settings[guide.GUIDE_KEY] = guide.GUIDE_VERSION


if __name__ == "__main__":
    unittest.main()
