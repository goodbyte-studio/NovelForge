"""Binder Trash errors keep source files and linked metadata unchanged."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tests import require_isolation
require_isolation()
from novelforge.model import ProjectData
from novelforge.project import Project, ProjectError, _move_without_replacement
from novelforge import docxio

class BinderTrashSafety(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project=Project(Path(self.temp.name),ProjectData(title="Synthetic"))
        self.chapter=self.project.add_chapter("Chapter")
        self.scene=self.project.add_scene(self.chapter.id,"Scene",body="Keep these words")
        self.path=self.project.abs(self.scene.docx)

    def test_locked_scene_retains_binder_and_source(self):
        old=self.path.read_bytes()
        with patch("novelforge.project._move_without_replacement",side_effect=PermissionError("locked")):
            with self.assertRaisesRegex(ProjectError,"Could not move"):
                self.project.delete_scene(self.scene.id,delete_files=True)
        self.assertIsNotNone(self.project.data.scene(self.scene.id))
        self.assertEqual(self.path.read_bytes(),old)
        self.assertEqual(list(self.project.folder("trash").iterdir()),[])

    def test_locked_chapter_second_scene_restores_earlier_moves(self):
        second=self.project.add_scene(self.chapter.id,"Second",body="More words")
        another=self.project.abs(second.docx)
        old,other=self.path.read_bytes(),another.read_bytes()
        def fail(source,target):
            if source==another:
                raise PermissionError("locked")
            _move_without_replacement(source,target)
        with patch("novelforge.project._move_without_replacement",side_effect=fail):
            with self.assertRaises(ProjectError):
                self.project.delete_chapter(self.chapter.id,delete_files=True)
        self.assertIsNotNone(self.project.data.chapter(self.chapter.id))
        self.assertEqual(len(self.project.data.scenes_in(self.chapter.id)),2)
        self.assertEqual(self.path.read_bytes(),old)
        self.assertEqual(another.read_bytes(),other)
        self.assertFalse(self.project.history.can_undo)

    def test_shared_document_refuses_destructive_remove(self):
        second=self.project.add_scene(self.chapter.id,"Second")
        second.docx=self.scene.docx
        old=self.path.read_bytes()
        with self.assertRaisesRegex(ProjectError,"shared"):
            self.project.delete_scene(self.scene.id,delete_files=True)
        self.assertEqual(self.path.read_bytes(),old)
        self.assertIsNotNone(self.project.data.scene(self.scene.id))

    def test_chapter_folder_shared_by_other_scene_is_not_trashed(self):
        other_chapter=self.project.add_chapter("Other")
        other=self.project.add_scene(other_chapter.id,"Other scene")
        target=self.path.parent/"other.docx"
        docxio.write_prose(target,"Other","Do not move this")
        other.docx=self.project.rel(target)
        old=self.path.read_bytes()
        other_bytes=target.read_bytes()
        with self.assertRaisesRegex(ProjectError,"other binder entries"):
            self.project.delete_chapter(self.chapter.id,delete_files=True)
        self.assertEqual(self.path.read_bytes(),old)
        self.assertEqual(target.read_bytes(),other_bytes)
        self.assertIsNotNone(self.project.data.chapter(self.chapter.id))

if __name__=="__main__":
    unittest.main()
