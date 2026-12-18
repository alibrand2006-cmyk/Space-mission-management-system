
import unittest

from models.spacecraft import Spacecraft
from models.space_vehicle import SpaceVehicle


class TestSpacecraft(unittest.TestCase):

    def setUp(self):
        self.spacecraft = Spacecraft(
            "SC-001", "Orion", 3
        )

    def test_inheritance(self):
        self.assertIsInstance(
            self.spacecraft, SpaceVehicle
        )

    def test_initial_values(self):
        self.assertEqual(self.spacecraft.name, "Orion")
        self.assertEqual(self.spacecraft.crew_capacity, 3)
        self.assertEqual(self.spacecraft.fuel_level, 100)

    def test_invalid_capacity(self):
        with self.assertRaises(ValueError):
            Spacecraft("SC-002", "Apollo", 0)

    def test_assign_crew(self):
        self.spacecraft.assign_crew("AST-001")

        self.assertIn(
            "AST-001", self.spacecraft.crew_members
        )

        self.assertEqual(
            self.spacecraft.status, "Assigned"
        )

    def test_duplicate_crew(self):
        self.spacecraft.assign_crew("AST-001")

        with self.assertRaises(ValueError):
            self.spacecraft.assign_crew("AST-001")

    def test_crew_capacity(self):
        self.spacecraft.assign_crew("AST-001")
        self.spacecraft.assign_crew("AST-002")
        self.spacecraft.assign_crew("AST-003")

        with self.assertRaises(ValueError):
            self.spacecraft.assign_crew("AST-004")

    def test_remove_crew(self):
        self.spacecraft.assign_crew("AST-001")
        self.spacecraft.remove_crew("AST-001")

        self.assertEqual(self.spacecraft.crew_members, [])
        self.assertEqual(self.spacecraft.status, "Available")

    def test_launch_without_crew(self):
        with self.assertRaises(ValueError):
            self.spacecraft.launch()

    def test_low_fuel(self):
        self.spacecraft.assign_crew("AST-001")
        self.spacecraft.fuel_level = 20

        with self.assertRaises(ValueError):
            self.spacecraft.launch()

    def test_successful_launch(self):
        self.spacecraft.assign_crew("AST-001")
        self.spacecraft.launch()

        self.assertEqual(self.spacecraft.status, "Active")
        self.assertEqual(self.spacecraft.fuel_level, 70)

    def test_repeated_launch(self):
        self.spacecraft.assign_crew("AST-001")
        self.spacecraft.launch()

        with self.assertRaises(ValueError):
            self.spacecraft.launch()

    def test_encapsulation(self):
        self.spacecraft.assign_crew("AST-001")

        crew = self.spacecraft.crew_members
        crew.clear()

        self.assertEqual(
            self.spacecraft.crew_members, ["AST-001"]
        )

    def test_get_details(self):
        details = self.spacecraft.get_details()

        self.assertEqual(details["vehicle_id"], "SC-001")
        self.assertEqual(details["type"], "Spacecraft")
        self.assertEqual(details["crew_capacity"], 3)

    
    def test_remove_crew_with_spaces(self):
        self.spacecraft.assign_crew("AST-001")
        self.spacecraft.remove_crew(" AST-001 ")
        self.assertEqual(self.spacecraft.crew_members, [])
        self.assertEqual(self.spacecraft.status, "Available")

    def test_remove_empty_crew_id(self):
        with self.assertRaises(ValueError):
            self.spacecraft.remove_crew("")

    def test_remove_invalid_crew_type(self):
        with self.assertRaises(ValueError):
            self.spacecraft.remove_crew(123)

    def test_remove_unknown_crew(self):
        with self.assertRaises(ValueError):
            self.spacecraft.remove_crew("AST-999")

    def test_remove_crew_during_active_mission(self):
        self.spacecraft.assign_crew("AST-001")
        self.spacecraft.launch()

        with self.assertRaises(ValueError):
            self.spacecraft.remove_crew("AST-001")


if __name__ == "__main__":
    unittest.main()
