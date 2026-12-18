"""Offline recovery for the shared OrbitOps registry."""
import argparse
from pathlib import Path
from tempfile import NamedTemporaryFile

from services.file_manager import FileManager

BACKUP = "orbitops.previous.json"
LIVE = "orbitops.json"


def restore_previous(manager):
    """Validate the backup first and preserve even unreadable live JSON."""
    previous = manager.load_state(BACKUP)
    live = manager.data_dir / LIVE
    archived = None
    if live.exists():
        raw = live.read_bytes()
        with NamedTemporaryFile(dir=manager.data_dir, prefix="orbitops.before-restore-",
                                suffix=".json", delete=False) as saved:
            saved.write(raw)
            archived = Path(saved.name)
    manager.save_state(previous, LIVE)
    return archived


def main():
    parser = argparse.ArgumentParser(description="Stop Streamlit before restoring.")
    parser.add_argument("--restore", action="store_true",
                        help="Archive current data and restore the previous snapshot")
    args = parser.parse_args()
    manager = FileManager()
    try:
        previous = manager.load_state(BACKUP)
        print("Previous snapshot:", previous.get_summary())
        if args.restore:
            archived = restore_previous(manager)
            if archived:
                print("Archived original:", archived)
            print("Registry restored. Flight events are unchanged.")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Recovery failed: {exc}\n")


if __name__ == "__main__":
    main()
