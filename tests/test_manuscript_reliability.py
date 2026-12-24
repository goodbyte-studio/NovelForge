import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from novelforge import backup, docxio
from novelforge.model import ProjectData, Scene
from novelforge.project import Project, ExternalSceneChangeError


class ManuscriptReliability(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "Scene.docx"
        docxio.write_prose(self.path, "Scene", "Original words")
        self.scene = Scene(id="one", title="Scene", docx="Scene.docx")
        self.project = Project(self.root, ProjectData(title="Demo", scenes=[self.scene]))

    def test_save_refuses_external_edit_and_preserves_bytes(self):
        revision = self.project.scene_disk_revision("one")
        docxio.write_prose(self.path, "Scene", "New external Word text")
        external = self.path.read_bytes()
        with self.assertRaises(ExternalSceneChangeError):
            self.project.save_scene_text("one", "Unsaved editor text", snapshot=False,
                                         expected_revision=revision)
        self.assertEqual(self.path.read_bytes(), external)
        current = self.project.scene_disk_revision("one")
        self.project.save_scene_text("one", "Freshly loaded edit", snapshot=False,
                                     expected_revision=current)
        self.assertEqual(docxio.read_prose(self.path), "Freshly loaded edit")

    def test_external_change_after_initial_guard_before_swap(self):
        revision = self.project.scene_disk_revision("one")
        original_write = docxio.write_prose
        def concurrent_write(path, title, body, **kwargs):
            original_write(path, title, "External edit during save")
            return original_write(path, title, body, **kwargs)
        with patch.object(docxio, "write_prose", side_effect=concurrent_write):
            with self.assertRaises(ExternalSceneChangeError):
                self.project.save_scene_text("one", "Unsaved editor text",
                                             snapshot=False, expected_revision=revision)
        self.assertEqual(docxio.read_prose(self.path), "External edit during save")
        self.assertTrue(any(self.root.glob("*.tmp~")))

    def test_deleted_document_is_not_silently_recreated(self):
        revision = self.project.scene_disk_revision("one")
        self.path.unlink()
        with self.assertRaises(ExternalSceneChangeError):
            self.project.save_scene_text("one", "Stale", snapshot=False,
                                         expected_revision=revision)
        self.assertFalse(self.path.exists())

    def test_corrupt_snapshot_never_overwrites_manuscript(self):
        corrupt = self.root / "bad.docx"
        corrupt.write_bytes(b"not a Word document")
        original = self.path.read_bytes()
        self.assertFalse(backup.restore_snapshot(corrupt, self.path))
        self.assertEqual(self.path.read_bytes(), original)

    def test_snapshot_restore_failure_keeps_original(self):
        snapshot = self.root / "previous.docx"
        docxio.write_prose(snapshot, "Scene", "Saved version")
        original = self.path.read_bytes()
        real_copy = backup.shutil.copy2
        def fail_copy(src, dest):
            if Path(src) == snapshot:
                Path(dest).write_bytes(b"partial")
                raise OSError("simulated full disk")
            return real_copy(src, dest)
        with patch.object(backup.shutil, "copy2", side_effect=fail_copy):
            self.assertFalse(backup.restore_snapshot(snapshot, self.path))
        self.assertEqual(self.path.read_bytes(), original)

    def test_same_second_restore_preserves_both_displaced_versions(self):
        snapshot = self.root / "previous.docx"
        docxio.write_prose(snapshot, "Scene", "Saved version")
        with patch.object(backup, "_stamp", return_value="2026-01-01 00-00-00"):
            self.assertTrue(backup.restore_snapshot(snapshot, self.path))
            docxio.write_prose(self.path, "Scene", "Second current version")
            self.assertTrue(backup.restore_snapshot(snapshot, self.path))
        sidecars = list(self.root.glob("Scene (replaced*"))
        self.assertEqual(len(sidecars), 2)
        self.assertEqual({docxio.read_prose(p) for p in sidecars},
                         {"Original words", "Second current version"})

if __name__ == "__main__":
    unittest.main()
