"""Regression tests for scene moves and history collisions; synthetic project only."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tests import require_isolation
require_isolation()
from novelforge import docxio
from novelforge.model import ProjectData
from novelforge.project import Project, ProjectError, _move_without_replacement


class ManuscriptMoveSafety(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Project(Path(self.temp.name), ProjectData(title="Synthetic"))
        self.first = self.project.add_chapter("First")
        self.second = self.project.add_chapter("Second")
        self.scene = self.project.add_scene(self.first.id, "Scene", body="Original words")
        self.path = self.project.abs(self.scene.docx)

    def test_locked_scene_move_never_changes_ownership_or_history(self):
        original = self.path.read_bytes()
        with patch("novelforge.project._move_without_replacement", side_effect=PermissionError("locked")):
            with self.assertRaises(ProjectError):
                with self.project.action("Move scene"):
                    self.project.reassign_scene(self.scene.id, self.second.id)
        current = self.project.data.scene(self.scene.id)
        self.assertEqual(current.chapter_id, self.first.id)
        self.assertEqual(self.project.abs(current.docx), self.path)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertFalse(self.project.history.can_undo)

    def test_undo_collision_preserves_both_versions_and_is_retryable(self):
        original = self.path.read_bytes()
        with self.project.action("Move scene"):
            self.project.reassign_scene(self.scene.id, self.second.id)
        moved = self.project.abs(self.project.data.scene(self.scene.id).docx)
        docxio.write_prose(self.path, "Recovered", "Newly recovered prose")
        occupied = self.path.read_bytes()
        with self.assertRaises(ProjectError):
            self.project.undo()
        self.assertEqual(self.path.read_bytes(), occupied)
        self.assertEqual(moved.read_bytes(), original)
        self.assertEqual(self.project.data.scene(self.scene.id).chapter_id, self.second.id)
        self.assertTrue(self.project.history.can_undo)
        self.assertFalse(self.project.history.can_redo)
        self.path.rename(self.path.with_name("Recovered.docx"))
        self.assertEqual(self.project.undo(), "Move scene")
        self.assertEqual(self.path.read_bytes(), original)
        self.assertFalse(moved.exists())
        # Newly recovered file also blocks redo if it occupies the other name.
        docxio.write_prose(moved, "Recovered", "Another recovered file")
        occupied = moved.read_bytes()
        with self.assertRaises(ProjectError):
            self.project.redo()
        self.assertEqual(moved.read_bytes(), occupied)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertTrue(self.project.history.can_redo)

    def test_chapter_delete_undo_multi_move_collision_rolls_back(self):
        another = self.project.add_scene(self.first.id, "Another", body="Other words")
        another_path = self.project.abs(another.docx)
        with self.project.action("Delete chapter"):
            self.project.delete_chapter(self.first.id, delete_files=True)
        trash = self.project.folder("trash")
        trash_doc = trash / self.path.name
        trash_other = trash / another_path.name
        original = trash_doc.read_bytes()
        original_other = trash_other.read_bytes()
        # Force the last move to fail after the folder and other scene have
        # been restored; the completed moves must all roll back.
        def fail_last(source, target):
            if target == self.path:
                raise PermissionError("locked")
            _move_without_replacement(source, target)
        with patch("novelforge.project._move_without_replacement", side_effect=fail_last):
            with self.assertRaises(ProjectError):
                self.project.undo()
        self.assertFalse(self.path.exists())
        self.assertFalse(another_path.exists())
        self.assertEqual(trash_doc.read_bytes(), original)
        self.assertEqual(trash_other.read_bytes(), original_other)
        self.assertFalse(self.project.data.chapter(self.first.id))
        self.assertTrue(self.project.history.can_undo)
        self.assertEqual(self.project.undo(), "Delete chapter")
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(another_path.read_bytes(), original_other)

    def test_no_replace_preserves_existing_target(self):
        target = self.path.with_name("Recovered.docx")
        docxio.write_prose(target, "Recovered", "New words")
        before_source, before_target = self.path.read_bytes(), target.read_bytes()
        with self.assertRaises(ProjectError):
            _move_without_replacement(self.path, target)
        self.assertEqual(self.path.read_bytes(), before_source)
        self.assertEqual(target.read_bytes(), before_target)


if __name__ == "__main__":
    unittest.main()
