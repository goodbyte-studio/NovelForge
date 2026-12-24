"""Portable executable separates persistent project data from bundle resources."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests import require_isolation
require_isolation()
from novelforge import config


class PortablePaths(unittest.TestCase):
    def test_source_paths_are_unchanged(self):
        self.assertEqual(config.app_root(), Path(config.__file__).resolve().parent.parent)
        self.assertEqual(config.resource_root(), config.app_root())

    def test_frozen_data_is_beside_executable_not_temp_or_cwd(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()  # Windows TEMP may use RUNNER~1 8.3 alias
            exe = root / "portable" / "NovelForge.exe"
            bundle = root / "_MEI1234"
            bundle.mkdir()
            exe.parent.mkdir()
            with patch.object(sys, "platform", "win32"), \
                 patch.object(sys, "frozen", True, create=True), \
                 patch.object(sys, "_MEIPASS", str(bundle), create=True), \
                 patch.object(sys, "executable", str(exe)), \
                 patch.dict("os.environ", {"NOVELFORGE_SETTINGS": "", "NOVELFORGE_PROJECTS": ""}):
                self.assertEqual(config.app_root(), exe.parent)
                self.assertEqual(config.resource_root(), bundle)
                self.assertEqual(config.settings_file(), exe.parent / "novelforge-settings.json")
                self.assertEqual(config.projects_root(), exe.parent / "Projects")
                self.assertFalse((bundle / "Projects").exists())
