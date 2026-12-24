"""Frozen desktop entrypoint: the full native Tkinter application."""
import sys

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--apply-update":
        from novelforge.updater import frozen_helper_main
        raise SystemExit(frozen_helper_main(sys.argv[2]) if len(sys.argv) == 3 else 1)
    from novelforge.ui.app import main
    raise SystemExit(main())
