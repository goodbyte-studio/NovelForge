"""CI-ONLY frozen updater harness. NEVER use this entrypoint for a release.

Build two distinct one-file fixture EXEs in temporary review checkouts, with
different APP_VERSIONs. The production launcher is not modified. The only
substitution in the frozen helper is the official HTTPS checksum source,
read from a fixture file in its private staged directory.
"""
from __future__ import annotations
import ctypes
import json
import os
from pathlib import Path
import sys

from novelforge import APP_VERSION, updater


def write_json(path, value):
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(value),encoding="utf-8")
    os.replace(temp,path)


def fixture_checksum(release):
    """Test harness only; no production command-line or environment bypass."""
    folder=Path(sys.executable).resolve().parent
    raw=(folder/"fixture-sha256.txt").read_bytes()
    return updater.parse_checksum(raw,release.filename)


def helper():
    folder=Path(sys.executable).resolve().parent
    if not (folder/"fixture-sha256.txt").is_file():
        return 1
    write_json(folder/"fixture-helper-started.json",{"pid":os.getpid(),"bootloader_pid":os.getppid(),"version":APP_VERSION})
    # Avoid a hung CI native modal on failure, while executing the actual
    # production frozen_helper_main and its --apply-update entry protocol.
    def capture_error(_hwnd,message,_title,_flags):
        write_json(folder/"fixture-helper-error.json",{"message":str(message)})
        return 0
    ctypes.windll.user32.MessageBoxW=capture_error
    result=updater.frozen_helper_main(sys.argv[2],trusted_hash=fixture_checksum)
    write_json(folder/"fixture-helper-done.json",{"result":result})
    return result


def app_main():
    from novelforge.ui import app as module
    root=Path(sys.executable).resolve().parent
    # Explicit synthetic directory marker is required; never run a test action
    # merely because a similarly named file exists near a production executable.
    if not (root/"fixture-test-only.json").is_file():
        return 1
    original=module.App
    class FixtureApp(original):
        def __init__(self):
            super().__init__()
            self.after_idle(self.fixture_ready)
        def fixture_ready(self):
            # Startup opens the explicitly seeded novel on a Tk timer.
            # Report the actual loaded project, not a pre-start empty window.
            if self.project is None:
                self.after(100,self.fixture_ready)
                return
            write_json(root/"fixture-ready.json",{"pid":os.getpid(),"bootloader_pid":os.getppid(),"version":APP_VERSION,
                       "project":self.project.data.title if self.project else None})
            self.after(150,self.fixture_poll)
        def fixture_poll(self):
            path=root/"fixture-install-request.json"
            if not path.is_file():
                self.after(150,self.fixture_poll)
                return
            request=json.loads(path.read_text(encoding="utf-8"))
            path.unlink()
            stage=root/request["folder"]
            if stage.parent!=root or not stage.name.startswith(updater.STAGING_PREFIX):
                raise ValueError("Invalid fixture staging directory")
            staged=updater.Staged(stage,Path(sys.executable).resolve(),updater.Release(request["version"]),request["sha"])
            # CI has explicitly requested installation; skip interactive
            # dialog only in this disposable test-only executable.
            ask=module.messagebox.askyesno
            module.messagebox.askyesno=lambda *_a,**_k:True
            try:
                self._confirm_install_update(staged)
            finally:
                module.messagebox.askyesno=ask
    module.App=FixtureApp
    return module.main()


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--apply-update":
        raise SystemExit(helper())
    raise SystemExit(app_main())
