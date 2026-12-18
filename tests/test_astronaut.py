
import unittest
from models.astronaut import Astronaut


class TestAstronaut(unittest.TestCase):

    def setUp(self):
        self.astronaut = Astronaut(
            "A001", "Ali Abbas", 25, "Pilot", 5
        )

    def test_valid_creation(self):
        self.assertEqual(self.astronaut.astronaut_id, "A001")
        self.assertEqual(self.astronaut.name, "Ali Abbas")
        self.assertEqual(self.astronaut.age, 25)
        self.assertEqual(self.astronaut.specialization, "Pilot")
        self.assertEqual(self.astronaut.experience, 5)

    def test_invalid_id(self):
        for value in ["", " ", None, 123]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Astronaut(value, "Ali", 25, "Pilot", 5)

    def test_invalid_name(self):
        for value in ["", " ", None, 123]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Astronaut("A001", value, 25, "Pilot", 5)

    def test_invalid_age(self):
        for value in [17, 71, -1, "25", 25.5, True]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Astronaut("A001", "Ali", value, "Pilot", 0)

    def test_minimum_age(self):
        astronaut = Astronaut("A002", "Ali", 18, "Pilot", 0)
        self.assertEqual(astronaut.age, 18)

    def test_maximum_age(self):
        astronaut = Astronaut("A002", "Ali", 70, "Pilot", 52)
        self.assertEqual(astronaut.age, 70)

    def test_invalid_specialization(self):
        for value in ["", " ", None, 123]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Astronaut("A001", "Ali", 25, value, 5)

    def test_invalid_experience(self):
        for value in [-1, "5", 2.5, True, None]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Astronaut("A001", "Ali", 25, "Pilot", value)

    def test_excessive_experience(self):
        with self.assertRaises(ValueError):
            Astronaut("A001", "Ali", 25, "Pilot", 8)

    def test_maximum_allowed_experience(self):
        astronaut = Astronaut("A001", "Ali", 25, "Pilot", 7)
        self.assertEqual(astronaut.experience, 7)

    def test_zero_experience(self):
        astronaut = Astronaut("A001", "Ali", 25, "Pilot", 0)
        self.assertEqual(astronaut.experience, 0)

    def test_whitespace_normalization(self):
        astronaut = Astronaut(
            " A001 ", " Ali ", 25, " Pilot ", 5
        )
        self.assertEqual(astronaut.astronaut_id, "A001")
        self.assertEqual(astronaut.name, "Ali")
        self.assertEqual(astronaut.specialization, "Pilot")

    def test_initial_status(self):
        self.assertEqual(self.astronaut.status, "Available")

    def test_initial_mission(self):
        self.assertIsNone(self.astronaut.assigned_mission)

    def test_initial_availability(self):
        self.assertTrue(self.astronaut.is_available())

    def test_assign_mission(self):
        self.astronaut.assign_mission("M001")
        self.assertEqual(self.astronaut.assigned_mission, "M001")
        self.assertEqual(self.astronaut.status, "Assigned")
        self.assertFalse(self.astronaut.is_available())

    def test_invalid_mission_id(self):
        for value in ["", " ", None, 123]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.astronaut.assign_mission(value)

    def test_duplicate_mission_assignment(self):
        self.astronaut.assign_mission("M001")
        with self.assertRaises(ValueError):
            self.astronaut.assign_mission("M002")
        self.assertEqual(self.astronaut.assigned_mission, "M001")

    def test_release_mission(self):
        self.astronaut.assign_mission("M001")
        self.astronaut.release_mission()
        self.assertIsNone(self.astronaut.assigned_mission)
        self.assertEqual(self.astronaut.status, "Available")
        self.assertTrue(self.astronaut.is_available())

    def test_release_without_mission(self):
        with self.assertRaises(ValueError):
            self.astronaut.release_mission()

    def test_mission_reassignment(self):
        self.astronaut.assign_mission("M001")
        self.astronaut.release_mission()
        self.astronaut.assign_mission("M002")
        self.assertEqual(self.astronaut.assigned_mission, "M002")

    def test_mission_id_normalization(self):
        self.astronaut.assign_mission(" M001 ")
        self.assertEqual(self.astronaut.assigned_mission, "M001")

    def test_get_details(self):
        self.assertEqual(
            self.astronaut.get_details(),
            {
                "astronaut_id": "A001",
                "name": "Ali Abbas",
                "age": 25,
                "specialization": "Pilot",
                "experience": 5,
                "status": "Available",
                "assigned_mission": None
            }
        )

    def test_encapsulation(self):
        with self.assertRaises(AttributeError):
            self.astronaut.age = 30

        with self.assertRaises(AttributeError):
            self.astronaut.astronaut_id = "A999"

        with self.assertRaises(AttributeError):
            self.astronaut.status = "Assigned"


if __name__ == "__main__":
    unittest.main()
