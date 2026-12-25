"""Alternate-draft regression tests use only disposable local Word files."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from docx import Document
from tests import require_isolation
require_isolation()
from novelforge import docxio
from novelforge.model import ProjectData
from novelforge.project import Project, ProjectError
import novelforge.project as project_module

class DraftFileSafety(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Project(Path(self.temp.name), ProjectData(title="Synthetic"))
        self.chapter = self.project.add_chapter("Chapter")
        self.scene = self.project.add_scene(self.chapter.id, "Scene", body="Main words")
        self.path = self.project.abs(self.scene.docx)

    def test_new_branch_keeps_exact_formatted_word_bytes(self):
        doc = Document(self.path)
        doc.paragraphs[-1].runs[0].italic = True
        doc.save(self.path)
        original = self.path.read_bytes()
        self.project.create_draft(self.scene.id, "Alternate")
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(self.project._draft_path(self.scene,"Main").read_bytes(), original)
        self.assertEqual(self.project._draft_path(self.scene,"Alternate").read_bytes(), original)
        self.assertEqual(self.scene.active_draft, "Alternate")

    def test_failed_parking_blocks_creation_and_preserves_live_bytes(self):
        original = self.path.read_bytes()
        def fail(src,dst):
            Path(dst).write_bytes(b"incomplete")
            raise OSError("disk full")
        with patch.object(project_module.shutil,"copy2",side_effect=fail):
            with self.assertRaises(ProjectError):
                self.project.create_draft(self.scene.id,"Alternate",copy_current=False)
        self.assertEqual(self.path.read_bytes(),original)
        self.assertEqual(self.scene.active_draft,"Main")
        self.assertNotIn("Alternate",self.scene.drafts)

    def test_missing_branch_never_creates_empty_live_doc(self):
        self.project.create_draft(self.scene.id,"Alternate",copy_current=False)
        self.project.save_scene_text(self.scene.id,"New alternate")
        old = self.path.read_bytes()
        self.project._draft_path(self.scene,"Main").unlink()
        with self.assertRaisesRegex(ProjectError,"missing"):
            self.project.switch_draft(self.scene.id,"Main")
        self.assertEqual(self.path.read_bytes(),old)
        self.assertEqual(self.scene.active_draft,"Alternate")

    def test_partial_copy_during_switch_preserves_live_and_parked_files(self):
        self.project.create_draft(self.scene.id,"Alternate",copy_current=False)
        self.project.save_scene_text(self.scene.id,"Alternate words")
        old = self.path.read_bytes()
        target = self.project._draft_path(self.scene,"Main")
        wanted = target.read_bytes()
        real_copy = project_module.shutil.copy2
        def fail(src,dst):
            if Path(src)==target:
                Path(dst).write_bytes(b"incomplete")
                raise OSError("disk full")
            return real_copy(src,dst)
        with patch.object(project_module.shutil,"copy2",side_effect=fail):
            with self.assertRaises(ProjectError):
                self.project.switch_draft(self.scene.id,"Main")
        self.assertEqual(self.path.read_bytes(),old)
        self.assertEqual(target.read_bytes(),wanted)
        self.assertEqual(self.scene.active_draft,"Alternate")
        self.assertEqual(self.project._draft_path(self.scene,"Alternate").read_bytes(),old)
        self.project.switch_draft(self.scene.id,"Main")
        self.assertEqual(self.path.read_bytes(),wanted)
        self.assertEqual(self.scene.active_draft,"Main")

    def test_manifest_save_failure_rolls_back_live_and_active_choice(self):
        self.project.create_draft(self.scene.id, "Alternate", copy_current=False)
        self.project.save_scene_text(self.scene.id, "Alternate prose")
        self.project.save()
        original = self.path.read_bytes()
        old_manifest = self.project.manifest_path.read_bytes()
        with patch.object(self.project, "save", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(ProjectError, "original draft was kept"):
                self.project.switch_draft(self.scene.id, "Main")
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(self.project.manifest_path.read_bytes(), old_manifest)
        self.assertEqual(self.scene.active_draft, "Alternate")

    def test_collision_sanitization_case_and_orphan_files_refuse_overwrite(self):
        self.project.create_draft(self.scene.id,"A:B")
        old = self.path.read_bytes()
        parked = self.project._draft_path(self.scene,"A:B")
        parked_bytes=parked.read_bytes()
        for name in ("a:b","A/B","Main"):
            with self.assertRaises(ProjectError):
                self.project.create_draft(self.scene.id,name)
        orphan=self.project._draft_path(self.scene,"Orphan")
        docxio.write_prose(orphan,"Orphan","Keep")
        orphan_bytes=orphan.read_bytes()
        with self.assertRaises(ProjectError):
            self.project.create_draft(self.scene.id,"Orphan")
        self.assertEqual(self.path.read_bytes(),old)
        self.assertEqual(parked.read_bytes(),parked_bytes)
        self.assertEqual(orphan.read_bytes(),orphan_bytes)

    def test_delete_moves_inactive_branch_to_recoverable_trash(self):
        self.project.create_draft(self.scene.id,"Alternate")
        self.project.switch_draft(self.scene.id,"Main")
        branch=self.project._draft_path(self.scene,"Alternate")
        before=branch.read_bytes()
        self.project.delete_draft(self.scene.id,"Alternate")
        self.assertFalse(branch.exists())
        self.assertNotIn("Alternate",self.scene.drafts)
        self.assertEqual([f.read_bytes() for f in self.project.folder("trash").glob("*.docx")],[before])

    def test_long_renamed_titles_keep_unique_id_stable_folder(self):
        folder=self.project._draft_folder(self.scene)
        self.scene.title="Long"*60
        self.assertEqual(self.project._draft_folder(self.scene),folder)
        other=self.project.add_scene(self.chapter.id,self.scene.title)
        self.assertNotEqual(self.project._draft_folder(other),folder)

if __name__=="__main__":
    unittest.main()
