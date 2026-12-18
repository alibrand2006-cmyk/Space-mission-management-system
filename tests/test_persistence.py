
import unittest
import tempfile

from services.file_manager import FileManager
from models.spacecraft import Spacecraft
from models.astronaut import Astronaut
from models.mission import Mission


class TestPersistence(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.manager = FileManager(self.temp_dir.name)

    def prepare_project(self):

        control = self.manager.load_or_create_state()

        control.register_vehicle(
            Spacecraft("V001", "Explorer", 4)
        )

        control.register_astronaut(
            Astronaut("A001", "Ali", 25, "Pilot", 5)
        )

        control.register_mission(
            Mission(
                "M001", "Lunar Explorer", "Moon",
                "Research", "2027-06-15", "Crewed"
            )
        )

        return control

    def test_first_startup(self):

        control = self.manager.load_or_create_state()

        self.assertTrue(
            self.manager.file_exists("orbitops.json")
        )

        self.assertEqual(control.vehicles, {})
        self.assertEqual(control.astronauts, {})
        self.assertEqual(control.missions, {})

    def test_restart_preserves_data(self):

        control = self.prepare_project()

        self.manager.save_state(control)

        new_manager = FileManager(self.temp_dir.name)

        restored = new_manager.load_or_create_state()

        self.assertEqual(
            restored.export_state(),
            control.export_state()
        )

    def test_restart_active_mission(self):

        control = self.prepare_project()

        control.assign_vehicle_to_mission("M001", "V001")
        control.assign_astronaut_to_mission("M001", "A001")
        control.launch_mission("M001")

        self.manager.save_state(control)

        new_manager = FileManager(self.temp_dir.name)

        restored = new_manager.load_or_create_state()

        self.assertEqual(
            restored.get_mission("M001").status, "Active"
        )

        self.assertEqual(
            restored.get_vehicle("V001").fuel_level, 70
        )

        restored.complete_mission("M001")

        new_manager.save_state(restored)

        final_state = new_manager.load_or_create_state()

        self.assertEqual(
            final_state.get_mission("M001").status,
            "Completed"
        )

        self.assertTrue(
            final_state.get_astronaut("A001").is_available()
        )

    def test_corrupted_file_not_overwritten(self):

        path = self.manager.data_dir / "orbitops.json"

        path.write_text(
            "{invalid json",
            encoding="utf-8"
        )

        with self.assertRaises(ValueError):
            self.manager.load_or_create_state()

        self.assertEqual(
            path.read_text(encoding="utf-8"),
            "{invalid json"
        )

    def test_cancelled_mission_persistence(self):

        control = self.prepare_project()

        control.assign_vehicle_to_mission("M001", "V001")
        control.assign_astronaut_to_mission("M001", "A001")
        control.cancel_mission("M001")

        self.manager.save_state(control)

        restored = self.manager.load_or_create_state()

        self.assertEqual(
            restored.get_mission("M001").status,
            "Cancelled"
        )

        self.assertEqual(
            restored.get_vehicle("V001").status,
            "Available"
        )

        self.assertTrue(
            restored.get_astronaut("A001").is_available()
        )

    def test_csv_export_after_restart(self):

        control = self.prepare_project()

        self.manager.save_state(control)

        restored = self.manager.load_or_create_state()

        self.manager.export_missions_csv(restored)

        self.assertTrue(
            (
                self.manager.data_dir / "missions_report.csv"
            ).is_file()
        )


if __name__ == "__main__":
    unittest.main()
