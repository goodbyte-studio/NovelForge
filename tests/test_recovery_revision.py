import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from novelforge import docxio, recovery
from novelforge.model import ProjectData, Scene
from novelforge.project import Project, ExternalSceneChangeError


class RecoveryRevisionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "Chapter.docx"
        docxio.write_prose(self.path, "Chapter", "Disk version")
        self.scene = Scene(id="one", title="Chapter", docx="Chapter.docx")
        self.project = Project(self.root, ProjectData(title="Fixture", scenes=[self.scene]))
        self.session = recovery.Session(project_root=str(self.root), scene_id="one",
                                        scene_docx="Chapter.docx", text="Crash journal writing",
                                        dirty=True, docx_mtime=self.path.stat().st_mtime)

    def offer(self):
        with patch.object(recovery, "load", return_value=self.session):
            offer = recovery.pending(self.project)
        self.assertIsNotNone(offer)
        return offer

    def test_restore_preserves_actual_word_document_byte_for_byte(self):
        before = self.path.read_bytes()
        offer = self.offer()
        self.assertEqual(recovery.restore(self.project, offer), self.path)
        copies = list(self.root.glob("Chapter (before recovery)*.docx"))
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0].read_bytes(), before)
        self.assertEqual(docxio.read_prose(self.path), self.session.text)

    def test_external_version_after_offer_remains_untouched(self):
        offer = self.offer()
        docxio.write_prose(self.path, "Chapter", "External version after offer")
        external = self.path.read_bytes()
        with self.assertRaises(ExternalSceneChangeError):
            recovery.restore(self.project, offer)
        self.assertEqual(self.path.read_bytes(), external)
        self.assertEqual(list(self.root.glob("Chapter (before recovery)*.docx")), [])
        self.assertTrue(self.session.dirty)
        self.assertEqual(self.session.text, "Crash journal writing")

    def test_document_identity_change_rejected(self):
        offer = self.offer()
        self.scene.docx = "Other.docx"
        docxio.write_prose(self.root / "Other.docx", "Other", "Another document")
        with self.assertRaises(ExternalSceneChangeError):
            recovery.restore(self.project, offer)
        self.assertEqual(docxio.read_prose(self.root / "Other.docx"), "Another document")
