import unittest
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from services.file_manager import FileManager
from orbitops_resources import ResourceRun, FILE, KEY


class BatteryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = FileManager(temp.name)
        mock = patch("orbitops_resources.FileManager", return_value=self.store)
        mock.start()
        self.addCleanup(mock.stop)
        self.m = SimpleNamespace(mission_id="TEST", crew_members=["A1"])
        self.v = SimpleNamespace(fuel_level=70)

    def at(self, seconds):
        return ResourceRun(self.m, self.v, now=seconds)

    def seed(self, charge):
        model = self.at(0)
        model.run["values"]["Battery"] = charge
        model.action("Run 60 min")

    def test_stop_at_first_empty_minute(self):
        self.seed(.64)
        state = self.at(55)
        self.assertEqual(state.mode, "Hold")
        self.assertEqual(state.run["minute"], 2)
        self.assertEqual(self.at(99).run, state.run)
        self.assertEqual(self.v.fuel_level, 70)

    def test_existing_zero(self):
        self.seed(0)
        self.assertTrue(self.at(5).depleted)
        self.assertEqual(self.store.load_json(FILE)["TEST"], "Hold")
        self.assertEqual(self.at(5).run["minute"], 0)

    def test_resume_guard_and_recovery(self):
        self.seed(0)
        state = self.at(1)
        with self.assertRaises(ValueError):
            state.change_mode("Running")
        state.action("Reset model")
        self.assertEqual(self.at(2).mode, "Hold")
        self.at(2).change_mode("Running")
        self.assertEqual(self.at(3).mode, "Running")

    def test_saving_and_manual_hold(self):
        self.seed(1)
        self.at(0).action("Save power")
        self.at(5).change_mode("Hold")
        self.assertAlmostEqual(self.at(40).run["values"]["Battery"], .55)
        self.at(40).change_mode("Running")
        self.assertTrue(self.at(50).depleted)

    def test_satellite_isolation(self):
        self.seed(0)
        self.at(1)
        self.m = SimpleNamespace(mission_id="SAT", crew_members=[])
        self.assertNotIn("Oxygen", self.at(1).run["values"])
        self.assertEqual(self.at(1).mode, "Running")
