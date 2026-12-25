"""Native packaged entry point; explicit synthetic-data smoke mode for CI only."""
import os
import sys
import tempfile
from pathlib import Path


def smoke():
    # Never touch an existing user project, even if smoke mode is run locally.
    with tempfile.TemporaryDirectory(prefix="novelforge-package-smoke-") as directory:
        root = Path(directory).resolve()
        os.environ["NOVELFORGE_SETTINGS"] = str(root / "settings.json")
        os.environ["NOVELFORGE_PROJECTS"] = str(root / "projects")
        from novelforge.config import settings, projects_root, resource_root
        from novelforge.project import Project
        from novelforge import docxio
        from novelforge.ui.app import App
        from zipfile import ZipFile
        project = Project.create("Synthetic package check", parent=projects_root())
        scene = project.add_scene(project.data.chapters[0].id, "A test scene", body="Initial synthetic prose.")
        project.save(force=True)
        path = project.abs(scene.docx)
        project.save_scene_text(scene.id, "Revised synthetic prose.", expected_revision=project.scene_disk_revision(scene.id))
        project.save(force=True)
        assert docxio.read_prose(path) == "Revised synthetic prose."
        with ZipFile(path) as document:
            assert document.testzip() is None
        settings.update({"last_project": str(project.root), "backup_on_open": False, "backup_on_close": True})
        before = {p:p.read_bytes() for p in project.root.rglob("*.docx")}
        assert (resource_root()/"docs"/"USER_GUIDE.md").is_file(), "Offline user guide is not bundled"
        app = App()
        errors = []
        def on_error(exc, value, tb):
            errors.append(str(value))
            app.destroy()
        app.report_callback_exception = on_error
        def close():
            try:
                assert app.winfo_exists() and app.winfo_width() > 100
                assert app.project and app.project.root == project.root
                app.cmd_readme()
                app.update_idletasks()
                guide = next(w for w in app.winfo_children() if hasattr(w,"title") and w.title()=="NovelForge User Guide")
                assert "Quick start" in guide._body and "Install and launch" in guide._body
                guide.destroy()
                app.on_close()
            except Exception as exc:
                errors.append(repr(exc))
                app.destroy()
        app.after(1500, close)
        app.mainloop()
        assert not errors, errors
        assert before and all(p.read_bytes()==data for p,data in before.items()), "Manuscript changed during opening/closing"
        backups = list((project.root / "_Backups").glob("*(close).zip"))
        assert backups, "No close backup produced"
        for archive in backups:
            with ZipFile(archive) as backup:
                assert backup.testzip() is None
        print("Native packaged GUI and synthetic DOCX/read-write/close-backup verified")


if __name__ == "__main__":
    if sys.argv[1:] == ["--synthetic-package-smoke"]:
        smoke()
    else:
        from novelforge.ui.app import main
        raise SystemExit(main())
