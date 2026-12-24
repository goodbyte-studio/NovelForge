"""Synthetic export fixtures: failed preflight preserves previous outputs."""
import tempfile
import unittest
from pathlib import Path
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT

from tests import require_isolation
require_isolation()
from novelforge import compiler, docxio
from novelforge.model import ProjectData
from novelforge.project import Project


class ExportCompleteness(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Project(Path(self.temp.name), ProjectData(title="Synthetic"))
        self.chapter = self.project.add_chapter("Chapter")
        self.scene = self.project.add_scene(self.chapter.id, "Scene", body="Original words")
        self.path = self.project.abs(self.scene.docx)
        self.target_docx = self.project.root / "export.docx"
        self.target_txt = self.project.root / "export.txt"

    def export_both(self):
        result = compiler.compile_manuscript(self.project, destination=self.target_docx)
        text_path, words = compiler.export_plain_text(self.project, self.target_txt)
        return result, text_path, words

    def test_missing_included_zero_word_document_blocks_both_and_preserves_outputs(self):
        self.export_both()
        old_docx = self.target_docx.read_bytes()
        old_txt = self.target_txt.read_bytes()
        missing = self.project.add_scene(self.chapter.id, "Missing empty scene")
        self.project.abs(missing.docx).unlink()
        with self.assertRaisesRegex(OSError, "Missing empty scene: source document is missing"):
            compiler.compile_manuscript(self.project, destination=self.target_docx)
        with self.assertRaisesRegex(OSError, "Missing empty scene: source document is missing"):
            compiler.export_plain_text(self.project, self.target_txt)
        self.assertEqual(self.target_docx.read_bytes(), old_docx)
        self.assertEqual(self.target_txt.read_bytes(), old_txt)

    def test_unreadable_zero_word_document_blocks_both_without_new_output(self):
        self.scene.word_count = 0
        self.path.write_bytes(b"not a DOCX")
        with self.assertRaisesRegex(OSError, "Scene: source document is unreadable"):
            compiler.compile_manuscript(self.project, destination=self.target_docx)
        with self.assertRaisesRegex(OSError, "Scene: source document is unreadable"):
            compiler.export_plain_text(self.project, self.target_txt)
        self.assertFalse(self.target_docx.exists())
        self.assertFalse(self.target_txt.exists())

    def test_empty_valid_scene_allowed_and_excluded_missing_does_not_block(self):
        self.project.add_scene(self.chapter.id, "Intentionally empty")
        missing = self.project.add_scene(self.chapter.id, "Excluded")
        missing.include_in_compile = False
        self.project.abs(missing.docx).unlink()
        result, text_path, words = self.export_both()
        self.assertIn("Excluded", result.skipped)
        self.assertEqual(result.scenes, 2)
        self.assertEqual(words, 2)
        self.assertIn("Original words", text_path.read_text())

    def test_hyperlink_visible_text_and_surrounding_format_preserved(self):
        document = Document(self.path)
        p = document.add_paragraph()
        p.add_run("Read ").italic = True
        link = OxmlElement("w:hyperlink")
        rid = p.part.relate_to("https://example.invalid/never-fetch", RT.HYPERLINK, is_external=True)
        link.set(qn("r:id"), rid)
        run = OxmlElement("w:r")
        text = OxmlElement("w:t")
        text.text = "this source"
        run.append(text)
        link.append(run)
        p._p.append(link)
        p.add_run(" carefully.").bold = True
        document.save(self.path)
        original = self.path.read_bytes()
        result, text_path, words = self.export_both()
        compiled = Document(result.path)
        para = next(p for p in compiled.paragraphs if p.text == "Read this source carefully.")
        self.assertTrue(para.runs[0].italic)
        self.assertTrue(para.runs[-1].bold)
        self.assertFalse(any(r.reltype == RT.HYPERLINK for r in compiled.part.rels.values()))
        self.assertIn("Read this source carefully.", text_path.read_text())
        self.assertEqual(result.words, words)
        self.assertEqual(self.path.read_bytes(), original)

if __name__ == "__main__":
    unittest.main()
