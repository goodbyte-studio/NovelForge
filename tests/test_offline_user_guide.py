"""The actual Help action reads bundled manual without automatic network calls."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from tests import require_isolation
require_isolation()
from novelforge.ui.app import App

class OfflineManualTests(unittest.TestCase):
    def test_help_prefers_bundled_manual_and_only_opens_web_on_click(self):
        app=Mock()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'docs').mkdir()
            (root/'docs'/'USER_GUIDE.md').write_text('# User Guide\nQuick start\n![Real screenshot](../site/img.png)\n',encoding='utf-8')
            (root/'README.md').write_text('OLD README',encoding='utf-8')
            with patch('novelforge.ui.app.resource_root',return_value=root),patch('novelforge.ui.app.dialogs.ReportWindow') as report,patch('webbrowser.open') as web:
                App.cmd_readme(app)
                self.assertIn('Quick start',report.call_args.args[2]);self.assertNotIn('OLD README',report.call_args.args[2]);self.assertIn('Illustration: Real screenshot',report.call_args.args[2]);web.assert_not_called()
                label,action=report.call_args.kwargs['actions'][0]
                self.assertIn('online',label);action();web.assert_called_once_with('https://goodbyte-studio.github.io/NovelForge/guide/')
    def test_missing_manual_falls_back_to_offline_shortcuts(self):
        app=Mock()
        with tempfile.TemporaryDirectory() as tmp,patch('novelforge.ui.app.resource_root',return_value=Path(tmp)),patch('webbrowser.open') as web:
            App.cmd_readme(app)
        app.cmd_shortcuts.assert_called_once();web.assert_not_called()
