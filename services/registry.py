"""Coordinate registry updates from concurrent Streamlit sessions."""
from copy import deepcopy
from threading import Lock

from services.mission_control import MissionControl
from services.recovery import BACKUP, LIVE


_write_lock = Lock()


def get_control(manager):
    if manager.file_exists(LIVE):
        return manager.load_state(LIVE)
    return MissionControl()


def apply_change(manager, operation):
    """Read the latest snapshot under the lock and save only on success."""
    with _write_lock:
        control = get_control(manager)
        # Hold an independent snapshot so a failed operation never rotates the backup.
        previous = deepcopy(control.export_state()) if manager.file_exists(LIVE) else None
        result = operation(control)
        if previous is not None:
            manager.save_json(BACKUP, previous)
        manager.save_state(control, LIVE)
        return result
