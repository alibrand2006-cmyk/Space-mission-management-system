"""Registry integration tests."""
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
import unittest

from models.astronaut import Astronaut
from models.mission import Mission
from models.spacecraft import Spacecraft
from services.file_manager import FileManager
from services.registry import apply_change, get_control


class RegistryIntegrationTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.manager = FileManager(folder.name)

    def test_independent_sessions_keep_all_registrations(self):
        def register(index):
            manager = FileManager(self.manager.data_dir)
            vehicle = Spacecraft(f"SC{index}", f"Orion {index}", 2)
            apply_change(manager, lambda control: control.register_vehicle(vehicle))

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(register, range(1, 9)))
        self.assertEqual(set(get_control(self.manager).vehicles),
                         {f"SC{i}" for i in range(1, 9)})

    def test_failed_launch_does_not_save_partial_changes(self):
        def launch(control):
            control.register_vehicle(Spacecraft("SC1", "Orion", 2))
            control.register_astronaut(Astronaut("A1", "Pilot", 32, "Pilot", 5))
            control.register_mission(Mission("M1", "Survey", "Earth orbit",
                                             "Survey coast", "2026-12-17", "Crewed"))
            control.assign_vehicle_to_mission("M1", "SC1")
            control.assign_astronaut_to_mission("M1", "A1")
            control.launch_mission("M1")
            return control.vehicles["SC1"].fuel_level

        self.assertEqual(apply_change(self.manager, launch), 70)

        def duplicate(control):
            control.register_vehicle(Spacecraft("SC2", "Atlas", 2))
            control.launch_mission("M1")

        with self.assertRaises(ValueError):
            apply_change(self.manager, duplicate)
        saved = get_control(self.manager)
        self.assertNotIn("SC2", saved.vehicles)
        self.assertEqual(saved.vehicles["SC1"].fuel_level, 70)
        apply_change(self.manager, lambda control: control.abort_mission("M1"))
        self.assertTrue(get_control(self.manager).astronauts["A1"].is_available())
