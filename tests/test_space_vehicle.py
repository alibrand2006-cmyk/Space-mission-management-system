
import unittest

from models.space_vehicle import SpaceVehicle


class TestVehicle(SpaceVehicle):

    def launch(self):
        self.update_status("Active")

    def get_details(self):
        return {
            "id": self.vehicle_id,
            "name": self.name,
            "fuel": self.fuel_level,
            "status": self.status
        }


class TestSpaceVehicle(unittest.TestCase):

    def setUp(self):
        self.vehicle = TestVehicle("SV-001", "Orion")

    def test_initial_values(self):
        self.assertEqual(self.vehicle.name, "Orion")
        self.assertEqual(self.vehicle.fuel_level, 100)
        self.assertEqual(self.vehicle.status, "Available")

    def test_fuel_consumption(self):
        self.vehicle.consume_fuel(30)
        self.assertEqual(self.vehicle.fuel_level, 70)

    def test_refuel(self):
        self.vehicle.consume_fuel(30)
        self.vehicle.refuel()
        self.assertEqual(self.vehicle.fuel_level, 100)

    def test_insufficient_fuel(self):
        with self.assertRaises(ValueError):
            self.vehicle.consume_fuel(150)

    def test_invalid_fuel(self):
        with self.assertRaises(ValueError):
            self.vehicle.fuel_level = -10

    def test_invalid_status(self):
        with self.assertRaises(ValueError):
            self.vehicle.update_status("Unknown")

    def test_launch(self):
        self.vehicle.launch()
        self.assertEqual(self.vehicle.status, "Active")

    def test_abstraction(self):
        with self.assertRaises(TypeError):
            SpaceVehicle("SV-002", "Apollo")


    def test_empty_vehicle_id(self):
        with self.assertRaises(ValueError):
            TestVehicle("", "Orion")

    def test_empty_vehicle_name(self):
        with self.assertRaises(ValueError):
            TestVehicle("SV-001", "")

    def test_whitespace_name(self):
        with self.assertRaises(ValueError):
            TestVehicle("SV-001", "   ")

    def test_string_fuel(self):
        with self.assertRaises(ValueError):
            self.vehicle.fuel_level = "50"

    def test_boolean_fuel(self):
        with self.assertRaises(ValueError):
            self.vehicle.fuel_level = True

    def test_nan_fuel(self):
        with self.assertRaises(ValueError):
            self.vehicle.fuel_level = float("nan")

    def test_infinite_fuel(self):
        with self.assertRaises(ValueError):
            self.vehicle.fuel_level = float("inf")

    def test_invalid_fuel_consumption(self):
        with self.assertRaises(ValueError):
            self.vehicle.consume_fuel("20")

    def test_negative_fuel_consumption(self):
        with self.assertRaises(ValueError):
            self.vehicle.consume_fuel(-10)

    def test_nan_fuel_consumption(self):
        with self.assertRaises(ValueError):
            self.vehicle.consume_fuel(float("nan"))
    
    def test_invalid_status_transition(self):
        with self.assertRaises(ValueError):
            self.vehicle.update_status("Completed")

    def test_valid_assignment(self):
        self.vehicle.update_status("Assigned")
        self.assertEqual(self.vehicle.status, "Assigned")

    def test_valid_completion(self):
        self.vehicle.launch()
        self.vehicle.update_status("Completed")
        self.assertEqual(self.vehicle.status, "Completed")

    def test_maintenance_status(self):
        self.vehicle.update_status("Maintenance")
        self.assertEqual(self.vehicle.status, "Maintenance")

    def test_return_from_maintenance(self):
        self.vehicle.update_status("Maintenance")
        self.vehicle.update_status("Available")
        self.assertEqual(self.vehicle.status, "Available")

    def test_invalid_maintenance_transition(self):
        self.vehicle.update_status("Maintenance")

        with self.assertRaises(ValueError):
            self.vehicle.update_status("Active")


if __name__ == "__main__":
    unittest.main()
