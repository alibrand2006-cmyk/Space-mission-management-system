import csv
from io import StringIO
from tempfile import TemporaryDirectory
import unittest

from models.mission import Mission
from services.file_manager import FileManager
from services.recovery import BACKUP, LIVE, restore_previous
from services.registry import apply_change


class RecoveryReportsTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.manager = FileManager(directory.name)
        self.live = self.manager.data_dir / LIVE
        for key in ("M1", "M2"):
            mission = Mission(key, "Survey", "Mars orbit", "=SUM(1,2)",
                              "2026-12-17", "Crewed")
            apply_change(self.manager, lambda c: c.register_mission(mission))

    def test_restore_archives_corrupt_bytes(self):
        self.live.write_bytes(b"broken\xff")
        archive = restore_previous(self.manager)
        self.assertEqual(archive.read_bytes(), b"broken\xff")
        self.assertEqual(list(self.manager.load_state().missions), ["M1"])

    def test_invalid_backup_leaves_live_registry_intact(self):
        original = self.live.read_bytes()
        self.manager.save_json(BACKUP, {"schema_version": -1})
        with self.assertRaises(ValueError):
            restore_previous(self.manager)
        self.assertEqual(original, self.live.read_bytes())

    def test_failed_operation_keeps_older_snapshot(self):
        with self.assertRaises(ValueError):
            apply_change(self.manager, lambda c: c.launch_mission("M1"))
        self.assertEqual(list(self.manager.load_state(BACKUP).missions), ["M1"])
        self.assertEqual(len(self.manager.load_state().missions), 2)

    def test_filtered_download_escapes_formulas_without_editing_mission(self):
        mission = self.manager.load_state().missions["M2"]
        report = self.manager.mission_report_bytes([mission])
        rows = list(csv.DictReader(StringIO(report.decode("utf-8-sig"))))
        self.assertEqual([row["mission_id"] for row in rows], ["M2"])
        self.assertEqual(rows[0]["objective"], "'=SUM(1,2)")
        self.assertEqual(mission.objective, "=SUM(1,2)")
        self.assertFalse((self.manager.data_dir / "missions_report.csv").exists())
