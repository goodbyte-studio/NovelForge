"""Word package fidelity regressions using synthetic, disposable documents."""
import tempfile
import unittest
import re
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt
from docx.oxml import OxmlElement

from tests import require_isolation
require_isolation()
from novelforge import docxio
from novelforge.project import Project
from novelforge.model import ProjectData

class DocxRoundtripSafety(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = Project(self.root, ProjectData(title="Synthetic"))
        chapter = self.project.add_chapter("Chapter")
        self.scene = self.project.add_scene(chapter.id, "Scene", body="Original prose")
        self.path = self.project.abs(self.scene.docx)

    def test_plain_editor_retains_existing_word_styles_and_page_setup(self):
        doc = Document(self.path)
        doc.styles["Normal"].font.name = "Georgia"
        doc.styles["Normal"].font.size = Pt(14)
        doc.sections[0].top_margin = Inches(1.2)
        doc.save(self.path)
        self.assertEqual(docxio.prose_edit_risk(self.path), "")
        self.project.save_scene_text(self.scene.id, "New words", snapshot=False,
            expected_revision=self.project.scene_disk_revision(self.scene.id))
        changed = Document(self.path)
        self.assertEqual(docxio.read_prose(self.path), "New words")
        self.assertEqual(changed.styles["Normal"].font.name, "Georgia")
        self.assertEqual(changed.styles["Normal"].font.size.pt, 14)
        self.assertAlmostEqual(changed.sections[0].top_margin.inches, 1.2)

    def test_formatted_docx_refuses_plain_editor_save_byte_for_byte(self):
        doc = Document(self.path)
        doc.paragraphs[-1].runs[0].italic = True
        doc.save(self.path)
        original = self.path.read_bytes()
        self.assertIn("character formatting", docxio.prose_edit_risk(self.path))
        with self.assertRaisesRegex(OSError,"edit|Word"):
            self.project.save_scene_text(self.scene.id, "Changed", snapshot=False,
                expected_revision=self.project.scene_disk_revision(self.scene.id))
        self.assertEqual(self.path.read_bytes(), original)

    def test_embedded_table_and_blank_paragraph_are_protected(self):
        doc = Document(self.path)
        doc.add_table(rows=1, cols=1).cell(0,0).text="Important notes"
        doc.save(self.path)
        self.assertEqual(docxio.prose_edit_risk(self.path), "tables")
        before = self.path.read_bytes()
        with self.assertRaises(OSError):
            self.project.save_scene_text(self.scene.id,"Replace",snapshot=False)
        self.assertEqual(self.path.read_bytes(), before)
        docxio.write_prose(self.path, "Scene", "Original")
        doc = Document(self.path)
        doc.add_paragraph()
        doc.save(self.path)
        self.assertIn("blank paragraphs",docxio.prose_edit_risk(self.path))

    def test_modern_author_bracket_synopsis_is_not_dropped(self):
        docxio.write_prose(self.path, "Scene", "[Synopsis: the author's own line]", synopsis="Card summary")
        self.assertEqual(docxio.read_prose(self.path), "[Synopsis: the author's own line]")
        self.assertEqual(docxio.read_paragraphs_with_format(self.path)[0]["runs"][0]["text"], "[Synopsis: the author's own line]")

    def test_find_replace_across_formatted_runs_keeps_surrounding_styles(self):
        doc = Document()
        p = doc.add_paragraph()
        p.add_run("Dear ").italic = True
        p.add_run("A").bold = True
        p.add_run("da").italic = True
        p.add_run(", Ada!").underline = True
        doc.save(self.path)
        pattern = re.compile(r"\bAda\b")
        self.assertEqual(docxio.count_in_document(self.path,pattern),2)
        self.assertEqual(docxio.replace_in_document(self.path,pattern,"Evelyn"),2)
        p = Document(self.path).paragraphs[0]
        self.assertEqual(p.text,"Dear Evelyn, Evelyn!")
        self.assertTrue(p.runs[0].italic)
        self.assertTrue(p.runs[1].bold)
        self.assertTrue(p.runs[-1].underline)

    def test_replace_does_not_cross_field_or_duplicate_merged_table_cell(self):
        doc = Document()
        p = doc.add_paragraph()
        p.add_run("A")
        field = p.add_run()
        field._r.append(OxmlElement("w:fldChar"))
        p.add_run("da")
        table = doc.add_table(rows=1, cols=2)
        cell = table.cell(0,0).merge(table.cell(0,1))
        cell.text="Ada"
        doc.save(self.path)
        pattern = re.compile("Ada")
        self.assertEqual(docxio.count_in_document(self.path,pattern),1)
        self.assertEqual(docxio.replace_in_document(self.path,pattern,"Evelyn"),1)
        reloaded = Document(self.path)
        self.assertEqual(reloaded.paragraphs[0].text,"Ada")
        self.assertEqual(reloaded.tables[0].cell(0,0).text,"Evelyn")

if __name__ == "__main__":
    unittest.main()


class NativeDocxPreviewSafety(unittest.TestCase):
    def test_editable_plain_scene_and_protected_rich_preview(self):
        from tests.gui_support import Sandbox
        box = Sandbox(with_novel=True, name="rich_word_preview").start()
        self.addCleanup(box.stop)
        app = box.app
        plain, rich = app.project.data.scenes[:2]
        rich_path = app.project.abs(rich.docx)
        doc = Document(rich_path)
        doc.paragraphs[-1].runs[0].italic = True
        doc.save(rich_path)
        before = rich_path.read_bytes()
        app.tree.selection_set(f"scene:{rich.id}")
        box.pump(.25)
        self.assertEqual(app.current_scene_id,rich.id)
        self.assertEqual(str(app.editor.text.cget("state")),"disabled")
        self.assertIn("Word editing",str(app.centre_title.cget("text")))
        original = app.editor.get_value()
        app.editor.text.insert("end","cannot be inserted")
        self.assertEqual(app.editor.get_value(),original)
        app.tree.selection_set(f"scene:{plain.id}")
        box.pump(.25)
        self.assertEqual(str(app.editor.text.cget("state")),"normal")
        app.editor.text.insert("end"," Unique plain scene revision.")
        box.pump(.25)
        self.assertTrue(app.save_editor())
        self.assertIn("Unique plain scene revision.",docxio.read_prose(app.project.abs(plain.docx)))
        self.assertEqual(rich_path.read_bytes(),before)
        self.assertFalse(box.errors)
