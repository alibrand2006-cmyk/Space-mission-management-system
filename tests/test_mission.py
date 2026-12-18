
import unittest
from models.mission import Mission


class TestMission(unittest.TestCase):

    def setUp(self):
        self.mission = Mission(
            "M001",
            "Lunar Explorer",
            "Moon",
            "Surface exploration",
            "2027-06-15",
            "Crewed"
        )

    def prepare_mission(self):
        self.mission.assign_vehicle("V001")
        self.mission.add_crew("A001")

    def test_valid_creation(self):
        self.assertEqual(self.mission.mission_id, "M001")
        self.assertEqual(self.mission.name, "Lunar Explorer")
        self.assertEqual(self.mission.destination, "Moon")
        self.assertEqual(
            self.mission.objective, "Surface exploration"
        )
        self.assertEqual(self.mission.mission_type, "Crewed")

    def test_invalid_mission_id(self):
        for value in ["", " ", None, 123]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Mission(value, "Test", "Moon",
                            "Research", "2027-06-15")

    def test_invalid_name(self):
        with self.assertRaises(ValueError):
            Mission("M001", "", "Moon",
                    "Research", "2027-06-15")

    def test_invalid_destination(self):
        with self.assertRaises(ValueError):
            Mission("M001", "Test", "",
                    "Research", "2027-06-15")

    def test_invalid_objective(self):
        with self.assertRaises(ValueError):
            Mission("M001", "Test", "Moon",
                    "", "2027-06-15")

    def test_invalid_mission_type(self):
        with self.assertRaises(ValueError):
            Mission("M001", "Test", "Moon",
                    "Research", "2027-06-15", "Unknown")

    def test_valid_mission_types(self):
        for mission_type in Mission.VALID_TYPES:
            with self.subTest(mission_type=mission_type):
                mission = Mission(
                    "M002", "Test", "Mars",
                    "Research", "2027-06-15", mission_type
                )
                self.assertEqual(
                    mission.mission_type, mission_type
                )

    def test_invalid_launch_date(self):
        for value in [
            "2027-02-30", "15-06-2027",
            "invalid", "", None, 123
        ]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.mission.launch_date = value

    def test_initial_status(self):
        self.assertEqual(self.mission.status, "Planned")

    def test_initial_vehicle(self):
        self.assertIsNone(self.mission.vehicle_id)

    def test_initial_crew(self):
        self.assertEqual(self.mission.crew_members, [])

    def test_update_launch_date(self):
        self.mission.launch_date = "2027-07-20"
        self.assertEqual(
            self.mission.launch_date, "2027-07-20"
        )

    def test_assign_vehicle(self):
        self.mission.assign_vehicle("V001")
        self.assertEqual(self.mission.vehicle_id, "V001")

    def test_invalid_vehicle_id(self):
        for value in ["", " ", None, 123]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.mission.assign_vehicle(value)

    def test_add_crew(self):
        self.mission.add_crew("A001")
        self.assertIn("A001", self.mission.crew_members)

    def test_duplicate_crew(self):
        self.mission.add_crew("A001")
        with self.assertRaises(ValueError):
            self.mission.add_crew("A001")

    def test_invalid_crew_id(self):
        for value in ["", " ", None, 123]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.mission.add_crew(value)

    def test_remove_crew(self):
        self.mission.add_crew("A001")
        self.mission.remove_crew("A001")
        self.assertEqual(self.mission.crew_members, [])

    def test_remove_missing_crew(self):
        with self.assertRaises(ValueError):
            self.mission.remove_crew("A999")

    def test_remove_crew_with_whitespace(self):
        self.mission.add_crew("A001")
        self.mission.remove_crew(" A001 ")
        self.assertEqual(self.mission.crew_members, [])

    def test_uncrewed_mission_rejects_crew(self):
        mission = Mission(
            "M002", "Orbital Test", "Earth Orbit",
            "Research", "2027-06-15", "Uncrewed"
        )
        with self.assertRaises(ValueError):
            mission.add_crew("A001")

    def test_start_mission(self):
        self.prepare_mission()
        self.mission.start_mission()
        self.assertEqual(self.mission.status, "Active")

    def test_start_without_vehicle(self):
        self.mission.add_crew("A001")
        with self.assertRaises(ValueError):
            self.mission.start_mission()

    def test_start_without_crew(self):
        self.mission.assign_vehicle("V001")
        with self.assertRaises(ValueError):
            self.mission.start_mission()

    def test_start_uncrewed_mission(self):
        mission = Mission(
            "M002", "Orbital Test", "Earth Orbit",
            "Research", "2027-06-15", "Uncrewed"
        )
        mission.assign_vehicle("V001")
        mission.start_mission()
        self.assertEqual(mission.status, "Active")

    def test_start_active_mission(self):
        self.prepare_mission()
        self.mission.start_mission()
        with self.assertRaises(ValueError):
            self.mission.start_mission()

    def test_complete_mission(self):
        self.prepare_mission()
        self.mission.start_mission()
        self.mission.complete_mission()
        self.assertEqual(self.mission.status, "Completed")

    def test_complete_planned_mission(self):
        with self.assertRaises(ValueError):
            self.mission.complete_mission()

    def test_cancel_mission(self):
        self.mission.cancel_mission()
        self.assertEqual(self.mission.status, "Cancelled")

    def test_cancel_active_mission(self):
        self.prepare_mission()
        self.mission.start_mission()
        with self.assertRaises(ValueError):
            self.mission.cancel_mission()

    def test_vehicle_assignment_after_launch(self):
        self.prepare_mission()
        self.mission.start_mission()
        with self.assertRaises(ValueError):
            self.mission.assign_vehicle("V002")

    def test_crew_assignment_after_launch(self):
        self.prepare_mission()
        self.mission.start_mission()
        with self.assertRaises(ValueError):
            self.mission.add_crew("A002")

    def test_crew_removal_after_launch(self):
        self.prepare_mission()
        self.mission.start_mission()
        with self.assertRaises(ValueError):
            self.mission.remove_crew("A001")

    def test_date_change_after_launch(self):
        self.prepare_mission()
        self.mission.start_mission()
        with self.assertRaises(ValueError):
            self.mission.launch_date = "2027-08-20"

    def test_crew_encapsulation(self):
        self.mission.add_crew("A001")
        crew = self.mission.crew_members
        crew.append("A999")
        self.assertNotIn(
            "A999", self.mission.crew_members
        )

    def test_get_details(self):
        self.assertEqual(
            self.mission.get_details(),
            {
                "mission_id": "M001",
                "name": "Lunar Explorer",
                "destination": "Moon",
                "objective": "Surface exploration",
                "mission_type": "Crewed",
                "launch_date": "2027-06-15",
                "vehicle_id": None,
                "crew_members": [],
                "status": "Planned"
            }
        )


if __name__ == "__main__":
    unittest.main()
