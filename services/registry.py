"""Coordinate registry updates from concurrent Streamlit sessions."""
from threading import Lock

from services.mission_control import MissionControl


_write_lock = Lock()


def get_control(manager):
    if manager.file_exists("orbitops.json"):
        return manager.load_state("orbitops.json")
    return MissionControl()


def apply_change(manager, operation):
    """Read the latest snapshot under the lock and save only on success."""
    with _write_lock:
        control = get_control(manager)
        result = operation(control)
        manager.save_state(control, "orbitops.json")
        return result
