from services.mission_control import MissionControl
from models.spacecraft import Spacecraft
from models.satellite import Satellite
from models.astronaut import Astronaut
from models.mission import Mission

import unittest
import tempfile
from pathlib import Path
import csv

from services.file_manager import FileManager


class TestFileManager(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.manager = FileManager(self.temp_dir.name)

        self.data = {
            "mission_id": "M001",
            "name": "Lunar Explorer",
            "status": "Planned"
        }

    def test_create_data_directory(self):

        path = Path(self.temp_dir.name) / "new_data"

        FileManager(path)

        self.assertTrue(path.is_dir())

    def test_save_load_dictionary(self):

        self.manager.save_json("missions.json", self.data)

        result = self.manager.load_json("missions.json")

        self.assertEqual(result, self.data)

    def test_save_load_list(self):

        data = [self.data, {"mission_id": "M002"}]

        self.manager.save_json("missions.json", data)

        self.assertEqual(
            self.manager.load_json("missions.json"),
            data
        )

    def test_unicode_data(self):

        data = {"name": "Ali عباس"}

        self.manager.save_json("astronauts.json", data)

        self.assertEqual(
            self.manager.load_json("astronauts.json"),
            data
        )

    def test_overwrite_file(self):

        self.manager.save_json("missions.json", self.data)

        updated_data = {"status": "Completed"}

        self.manager.save_json("missions.json", updated_data)

        self.assertEqual(
            self.manager.load_json("missions.json"),
            updated_data
        )

    def test_file_exists(self):

        self.assertFalse(
            self.manager.file_exists("missions.json")
        )

        self.manager.save_json("missions.json", self.data)

        self.assertTrue(
            self.manager.file_exists("missions.json")
        )

    def test_missing_file(self):

        with self.assertRaises(FileNotFoundError):
            self.manager.load_json("missing.json")

    def test_invalid_filename(self):

        for filename in [
            "", " ", None, 123,
            "missions.txt",
            "../missions.json",
            "data/missions.json"
        ]:

            with self.subTest(filename=filename):

                with self.assertRaises(ValueError):
                    self.manager.save_json(
                        filename, self.data
                    )

    def test_invalid_data_type(self):

        for data in [None, 123, "Invalid", True]:

            with self.subTest(data=data):

                with self.assertRaises(ValueError):
                    self.manager.save_json(
                        "missions.json", data
                    )

    def test_corrupted_json(self):

        path = self.manager.data_dir / "corrupted.json"

        path.write_text(
            "{invalid json",
            encoding="utf-8"
        )

        with self.assertRaises(ValueError):
            self.manager.load_json("corrupted.json")

    def test_invalid_json_structure(self):

        path = self.manager.data_dir / "invalid.json"

        path.write_text("123", encoding="utf-8")

        with self.assertRaises(ValueError):
            self.manager.load_json("invalid.json")

    def test_preserve_data_after_failed_save(self):

        self.manager.save_json("missions.json", self.data)

        with self.assertRaises(TypeError):

            self.manager.save_json(
                "missions.json",
                {"invalid": object()}
            )

        self.assertEqual(
            self.manager.load_json("missions.json"),
            self.data
        )

    def test_reject_nan_values(self):

        with self.assertRaises(ValueError):

            self.manager.save_json(
                "missions.json",
                {"fuel": float("nan")}
            )

    def test_temporary_file_cleanup(self):

        with self.assertRaises(TypeError):

            self.manager.save_json(
                "invalid.json",
                {"invalid": object()}
            )

        self.assertEqual(
            list(self.manager.data_dir.iterdir()),
            []
        )



    def prepare_control(self):

        control = MissionControl()

        control.register_vehicle(
            Spacecraft("V001", "Explorer", 4)
        )

        control.register_vehicle(
            Satellite(
                "V002", "OrbitSat",
                "Communication", 500
            )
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

    def test_export_empty_state(self):

        control = MissionControl()

        self.assertEqual(
            control.export_state(),
            {
                "schema_version": 1,
                "vehicles": [],
                "astronauts": [],
                "missions": []
            }
        )

    def test_export_registered_resources(self):

        control = self.prepare_control()

        state = control.export_state()

        self.assertEqual(len(state["vehicles"]), 2)
        self.assertEqual(len(state["astronauts"]), 1)
        self.assertEqual(len(state["missions"]), 1)

    def test_save_complete_state(self):

        control = self.prepare_control()

        self.manager.save_state(control)

        result = self.manager.load_json("orbitops.json")

        self.assertEqual(result, control.export_state())

    def test_save_active_mission(self):

        control = self.prepare_control()

        control.assign_vehicle_to_mission("M001", "V001")
        control.assign_astronaut_to_mission("M001", "A001")
        control.launch_mission("M001")

        self.manager.save_state(control)

        state = self.manager.load_json("orbitops.json")

        self.assertEqual(
            state["missions"][0]["status"], "Active"
        )

        self.assertEqual(
            state["vehicles"][0]["fuel_level"], 70
        )

        self.assertEqual(
            state["astronauts"][0]["assigned_mission"],
            "M001"
        )

    def test_save_completed_mission(self):

        control = self.prepare_control()

        control.assign_vehicle_to_mission("M001", "V001")
        control.assign_astronaut_to_mission("M001", "A001")
        control.launch_mission("M001")
        control.complete_mission("M001")

        self.manager.save_state(control)

        state = self.manager.load_json("orbitops.json")

        self.assertEqual(
            state["missions"][0]["status"], "Completed"
        )

        self.assertEqual(
            state["missions"][0]["crew_members"],
            ["A001"]
        )

        self.assertEqual(
            state["vehicles"][0]["crew_members"], []
        )

    def test_update_saved_state(self):

        control = self.prepare_control()

        self.manager.save_state(control)

        control.assign_vehicle_to_mission("M001", "V001")

        self.manager.save_state(control)

        state = self.manager.load_json("orbitops.json")

        self.assertEqual(
            state["missions"][0]["vehicle_id"], "V001"
        )

    def test_save_invalid_control(self):

        with self.assertRaises(ValueError):
            self.manager.save_state("Invalid")

    
    def test_restore_empty_state(self):

        control = MissionControl()

        self.manager.save_state(control)

        restored = self.manager.load_state()

        self.assertEqual(
            restored.export_state(),
            control.export_state()
        )

    def test_restore_registered_objects(self):

        control = self.prepare_control()
        self.manager.save_state(control)

        restored = self.manager.load_state()

        self.assertIsInstance(
            restored.get_vehicle("V001"), Spacecraft
        )

        self.assertIsInstance(
            restored.get_vehicle("V002"), Satellite
        )

        self.assertIsInstance(
            restored.get_astronaut("A001"), Astronaut
        )

        self.assertIsInstance(
            restored.get_mission("M001"), Mission
        )

        self.assertEqual(
            restored.export_state(),
            control.export_state()
        )

    def test_restore_assigned_mission(self):

        control = self.prepare_control()

        control.assign_vehicle_to_mission("M001", "V001")
        control.assign_astronaut_to_mission("M001", "A001")

        self.manager.save_state(control)

        restored = self.manager.load_state()

        self.assertEqual(
            restored.export_state(),
            control.export_state()
        )

    def test_restore_active_mission(self):

        control = self.prepare_control()

        control.assign_vehicle_to_mission("M001", "V001")
        control.assign_astronaut_to_mission("M001", "A001")
        control.launch_mission("M001")

        self.manager.save_state(control)

        restored = self.manager.load_state()

        self.assertEqual(
            restored.get_vehicle("V001").fuel_level, 70
        )

        self.assertEqual(
            restored.get_mission("M001").status, "Active"
        )

        restored.complete_mission("M001")

        self.assertEqual(
            restored.get_mission("M001").status,
            "Completed"
        )

    def test_restore_completed_mission(self):

        control = self.prepare_control()

        control.assign_vehicle_to_mission("M001", "V001")
        control.assign_astronaut_to_mission("M001", "A001")
        control.launch_mission("M001")
        control.complete_mission("M001")

        self.manager.save_state(control)

        restored = self.manager.load_state()

        self.assertEqual(
            restored.export_state(),
            control.export_state()
        )

    def test_restore_maintenance_vehicle(self):

        control = self.prepare_control()

        control.start_vehicle_maintenance("V001")

        self.manager.save_state(control)

        restored = self.manager.load_state()

        self.assertEqual(
            restored.get_vehicle("V001").status,
            "Maintenance"
        )

    def test_invalid_schema_version(self):

        control = self.prepare_control()

        data = control.export_state()
        data["schema_version"] = 999

        self.manager.save_json("orbitops.json", data)

        with self.assertRaises(ValueError):
            self.manager.load_state()

    def test_restore_duplicate_vehicle(self):

        control = self.prepare_control()

        data = control.export_state()

        data["vehicles"].append(data["vehicles"][0])

        self.manager.save_json("orbitops.json", data)

        with self.assertRaises(ValueError):
            self.manager.load_state()

    
    def test_restore_missing_vehicle(self):

        control = self.prepare_control()
        data = control.export_state()

        data["missions"][0]["vehicle_id"] = "V999"

        self.manager.save_json("orbitops.json", data)

        with self.assertRaises(ValueError):
            self.manager.load_state()

    def test_restore_missing_astronaut(self):

        control = self.prepare_control()

        control.assign_vehicle_to_mission("M001", "V001")
        control.assign_astronaut_to_mission("M001", "A001")

        data = control.export_state()
        data["astronauts"] = []

        self.manager.save_json("orbitops.json", data)

        with self.assertRaises(ValueError):
            self.manager.load_state()

    def test_restore_wrong_vehicle_type(self):

        control = self.prepare_control()
        data = control.export_state()

        data["missions"][0]["vehicle_id"] = "V002"

        self.manager.save_json("orbitops.json", data)

        with self.assertRaises(ValueError):
            self.manager.load_state()

    def test_restore_vehicle_double_booking(self):

        control = self.prepare_control()

        control.assign_vehicle_to_mission("M001", "V001")

        second_mission = Mission(
            "M002", "Mars Explorer", "Mars",
            "Research", "2027-08-20", "Crewed"
        )

        control.register_mission(second_mission)

        data = control.export_state()
        data["missions"][1]["vehicle_id"] = "V001"

        self.manager.save_json("orbitops.json", data)

        with self.assertRaises(ValueError):
            self.manager.load_state()

    def test_restore_inconsistent_crew(self):

        control = self.prepare_control()

        control.assign_vehicle_to_mission("M001", "V001")
        control.assign_astronaut_to_mission("M001", "A001")

        data = control.export_state()
        data["vehicles"][0]["crew_members"] = []

        self.manager.save_json("orbitops.json", data)

        with self.assertRaises(ValueError):
            self.manager.load_state()

    def test_restore_orphan_astronaut(self):

        control = self.prepare_control()
        data = control.export_state()

        data["astronauts"][0]["assigned_mission"] = "M999"
        data["astronauts"][0]["status"] = "Assigned"

        self.manager.save_json("orbitops.json", data)

        with self.assertRaises(ValueError):
            self.manager.load_state()

    def test_restore_orphan_vehicle(self):

        control = self.prepare_control()
        data = control.export_state()

        data["vehicles"][0]["status"] = "Assigned"

        self.manager.save_json("orbitops.json", data)

        with self.assertRaises(ValueError):
            self.manager.load_state()

    def test_restore_inconsistent_vehicle_status(self):

        control = self.prepare_control()

        control.assign_vehicle_to_mission("M001", "V001")

        data = control.export_state()
        data["vehicles"][0]["status"] = "Maintenance"

        self.manager.save_json("orbitops.json", data)

        with self.assertRaises(ValueError):
            self.manager.load_state()

    def test_restore_cancelled_mission_history(self):

        control = self.prepare_control()

        control.assign_vehicle_to_mission("M001", "V001")
        control.assign_astronaut_to_mission("M001", "A001")
        control.cancel_mission("M001")

        second_mission = Mission(
            "M002", "Mars Explorer", "Mars",
            "Research", "2027-08-20", "Crewed"
        )

        control.register_mission(second_mission)

        control.assign_vehicle_to_mission("M002", "V001")
        control.assign_astronaut_to_mission("M002", "A001")

        self.manager.save_state(control)

        restored = self.manager.load_state()

        self.assertEqual(
            restored.export_state(),
            control.export_state()
        )

    def test_restore_active_satellite_mission(self):

        control = self.prepare_control()

        mission = Mission(
            "M002", "Orbit Mission", "Earth Orbit",
            "Communication", "2027-06-15",
            "Satellite Deployment"
        )

        control.register_mission(mission)
        control.assign_vehicle_to_mission("M002", "V002")
        control.launch_mission("M002")

        self.manager.save_state(control)

        restored = self.manager.load_state()

        self.assertEqual(
            restored.export_state(),
            control.export_state()
        )

        self.assertEqual(
            restored.get_vehicle("V002").signal_strength,
            100
        )

    def test_invalid_state_preserves_saved_file(self):

        control = self.prepare_control()

        self.manager.save_state(control)

        original = self.manager.load_json("orbitops.json")

        control.get_vehicle("V001").update_status("Assigned")

        with self.assertRaises(ValueError):
            self.manager.save_state(control)

        self.assertEqual(
            self.manager.load_json("orbitops.json"),
            original
        )
    
    def test_export_empty_csv(self):

        control = MissionControl()

        self.manager.export_missions_csv(control)

        path = self.manager.data_dir / "missions_report.csv"

        self.assertTrue(path.is_file())

        with path.open(
            "r", encoding="utf-8-sig", newline=""
        ) as file:

            reader = csv.DictReader(file)

            self.assertEqual(len(reader.fieldnames), 9)
            self.assertEqual(list(reader), [])

    def test_export_mission_report(self):

        control = self.prepare_control()

        self.manager.export_missions_csv(control)

        path = self.manager.data_dir / "missions_report.csv"

        with path.open(
            "r", encoding="utf-8-sig", newline=""
        ) as file:

            rows = list(csv.DictReader(file))

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["mission_id"], "M001")
        self.assertEqual(rows[0]["name"], "Lunar Explorer")
        self.assertEqual(rows[0]["status"], "Planned")

    def test_export_crew_members(self):

        control = self.prepare_control()

        control.assign_vehicle_to_mission("M001", "V001")

        control.assign_astronaut_to_mission("M001", "A001")

        self.manager.export_missions_csv(control)

        path = self.manager.data_dir / "missions_report.csv"

        with path.open(
            "r", encoding="utf-8-sig", newline=""
        ) as file:

            rows = list(csv.DictReader(file))

        self.assertEqual(rows[0]["crew_members"], "A001")
        self.assertEqual(rows[0]["vehicle_id"], "V001")

    def test_export_special_characters(self):

        control = MissionControl()

        mission = Mission(
            "M001", "Research, Exploration",
            "Moon", "L'énergie Research",
            "2027-06-15"
        )

        control.register_mission(mission)

        self.manager.export_missions_csv(control)

        path = self.manager.data_dir / "missions_report.csv"

        with path.open(
            "r", encoding="utf-8-sig", newline=""
        ) as file:

            rows = list(csv.DictReader(file))

        self.assertEqual(
            rows[0]["name"], "Research, Exploration"
        )

        self.assertEqual(
            rows[0]["objective"], "L'énergie Research"
        )

    def test_overwrite_csv_report(self):

        control = self.prepare_control()

        self.manager.export_missions_csv(control)

        control.cancel_mission("M001")

        self.manager.export_missions_csv(control)

        path = self.manager.data_dir / "missions_report.csv"

        with path.open(
            "r", encoding="utf-8-sig", newline=""
        ) as file:

            rows = list(csv.DictReader(file))

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "Cancelled")

    def test_export_invalid_control(self):

        with self.assertRaises(ValueError):
            self.manager.export_missions_csv("Invalid")

    def test_csv_formula_protection(self):

        control = MissionControl()

        mission = Mission(
            "M001", "=1+1", "Moon",
            "Research", "2027-06-15"
        )

        control.register_mission(mission)

        self.manager.export_missions_csv(control)

        path = self.manager.data_dir / "missions_report.csv"

        with path.open(
            "r", encoding="utf-8-sig", newline=""
        ) as file:

            rows = list(csv.DictReader(file))

        self.assertEqual(rows[0]["name"], "'=1+1")

if __name__ == "__main__":
    unittest.main()
