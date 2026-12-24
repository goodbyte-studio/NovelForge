import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests import require_isolation
require_isolation()

from novelforge import config, docxio
from novelforge.project import Project
from novelforge.model import ProjectData, Scene


class PlatformPaths(unittest.TestCase):
    def test_mac_linux_data_outside_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(sys, "frozen", True, create=True), patch.object(sys, "_MEIPASS", str(root / "resources"), create=True), patch.object(Path,"home",return_value=root), patch.dict(os.environ, {"NOVELFORGE_PROJECTS":"","NOVELFORGE_SETTINGS":"","XDG_DATA_HOME":str(root / "xdg")}):
                for platform, expected in [("darwin",root/"Library"/"Application Support"/"NovelForge"),("linux",root/"xdg"/"NovelForge")]:
                    with patch.object(sys,"platform",platform):
                        self.assertEqual(config.app_root(),expected)
                        self.assertEqual(config.projects_root(),expected/"Projects")
                        self.assertEqual(config.settings_file(),expected/"novelforge-settings.json")
                        self.assertEqual(config.resource_root(),root/"resources")
                with patch.object(sys,"platform","linux"),patch.dict(os.environ,{"XDG_DATA_HOME":"relative"}):
                    self.assertEqual(config.app_root(),root/".local"/"share"/"NovelForge")

    def test_windows_portable_and_source_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            with patch.object(sys,"frozen",True,create=True),patch.object(sys,"platform","win32"),patch.object(sys,"executable",str(root/"NovelForge.exe")):
                self.assertEqual(config.app_root(),root)
            with patch.object(sys,"frozen",False,create=True):
                self.assertEqual(config.app_root(),Path(config.__file__).resolve().parents[1])

    @unittest.skipIf(os.name=="nt","POSIX path compatibility")
    def test_open_windows_relative_docx_without_rewriting_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            path=root/"00 Manuscript"/"Chapter"/"Scene.docx"
            path.parent.mkdir(parents=True)
            docxio.write_prose(path,"Example","Original synthetic prose.")
            scene=Scene(id="test",title="Example",docx=r"00 Manuscript\Chapter\Scene.docx")
            project=Project(root,ProjectData(title="Migration",scenes=[scene]))
            project.save(force=True)
            before=project.manifest_path.read_bytes()
            reopened=Project.open(root)
            self.assertEqual(reopened.scene_text(scene.id),"Original synthetic prose.")
            self.assertEqual(reopened.manifest_path.read_bytes(),before)
            self.assertEqual(reopened.abs(scene.docx),path)
            self.assertNotEqual(reopened.abs(r"..\external.docx"),root.parent/"external.docx")

    @unittest.skipIf(os.name=="nt","POSIX path compatibility")
    def test_openers_pass_literal_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/"a & b.docx"
            file.touch()
            with patch.object(config.subprocess,"Popen") as proc:
                with patch.object(sys,"platform","darwin"):
                    self.assertTrue(config.open_in_default_app(file))
                    config.reveal_in_explorer(file)
                    self.assertEqual(proc.call_args_list[0].args[0],["open",str(file.resolve())])
                    self.assertEqual(proc.call_args_list[1].args[0],["open","-R",str(file.resolve())])
                proc.reset_mock()
                with patch.object(sys,"platform","linux"):
                    self.assertTrue(config.open_in_default_app(file))
                    config.reveal_in_explorer(file)
                    self.assertEqual(proc.call_args_list[0].args[0],["xdg-open",str(file.resolve())])
                    self.assertEqual(proc.call_args_list[1].args[0],["xdg-open",str(file.parent.resolve())])
