"""Complete-backup tests: never prune previous recovery archives on failure."""
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch
from tests import require_isolation
require_isolation()
from novelforge import backup
from novelforge.model import ProjectData
from novelforge.project import Project

class BackupCompleteness(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Project(Path(self.temp.name), ProjectData(title="Synthetic"))
        chapter = self.project.add_chapter("Chapter")
        scene = self.project.add_scene(chapter.id, "Scene", body="Important prose")
        self.path = self.project.abs(scene.docx)
        self.project.save()
        self.old, msg = backup.create_backup(self.project)
        self.assertIsNotNone(self.old, msg)
        self.old_bytes = self.old.read_bytes()

    def test_locked_file_prevents_incomplete_archive_and_retention_prune(self):
        real_write = zipfile.ZipFile.write
        def fail(archive, filename, *args, **kwargs):
            if Path(filename) == self.path:
                raise PermissionError("locked")
            return real_write(archive, filename, *args, **kwargs)
        with patch.object(zipfile.ZipFile,"write",new=fail):
            with patch.object(backup,"prune_backups") as prune:
                result, message = backup.create_backup(self.project)
        self.assertIsNone(result)
        self.assertIn("incomplete",message)
        prune.assert_not_called()
        self.assertEqual(self.old.read_bytes(),self.old_bytes)
        self.assertEqual(list(self.project.folder("backups").glob("*.zip")),[self.old])

    def test_missing_document_blocks_backup(self):
        self.path.unlink()
        result, message=backup.create_backup(self.project)
        self.assertIsNone(result)
        self.assertIn("missing or outside",message)
        self.assertEqual(self.old.read_bytes(),self.old_bytes)

    def test_changed_source_during_archive_blocks_backup(self):
        real_write = zipfile.ZipFile.write
        def change(archive, filename, *args, **kwargs):
            result=real_write(archive,filename,*args,**kwargs)
            if Path(filename)==self.path:
                with open(filename,"ab") as fh:
                    fh.write(b"external change")
            return result
        with patch.object(zipfile.ZipFile,"write",new=change):
            result,message=backup.create_backup(self.project)
        self.assertIsNone(result)
        self.assertIn("changed during backup",message)
        self.assertEqual(self.old.read_bytes(),self.old_bytes)

    def test_complete_backup_includes_word_file(self):
        with zipfile.ZipFile(self.old) as archive:
            self.assertEqual(archive.read(self.path.relative_to(self.project.root).as_posix()),self.path.read_bytes())
            self.assertIsNone(archive.testzip())

if __name__=="__main__":
    unittest.main()
