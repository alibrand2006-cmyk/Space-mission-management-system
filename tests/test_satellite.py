
import unittest

from models.satellite import Satellite
from models.space_vehicle import SpaceVehicle


class TestSatellite(unittest.TestCase):

    def setUp(self):

        self.satellite = Satellite(
            "SAT-001",
            "Orbit-X",
            "Communication",
            550
        )

    def test_inheritance(self):

        self.assertIsInstance(
            self.satellite, SpaceVehicle
        )

    def test_initial_values(self):

        self.assertEqual(self.satellite.name, "Orbit-X")
        self.assertEqual(self.satellite.fuel_level, 100)
        self.assertEqual(self.satellite.status, "Available")
        self.assertEqual(self.satellite.signal_strength, 0)

    def test_satellite_type(self):

        self.assertEqual(
            self.satellite.satellite_type,
            "Communication"
        )

    def test_invalid_type(self):

        with self.assertRaises(ValueError):

            Satellite(
                "SAT-002", "Test", "Unknown", 550
            )

    def test_orbit_altitude(self):

        self.assertEqual(
            self.satellite.orbit_altitude, 550
        )

    def test_invalid_altitude(self):

        with self.assertRaises(ValueError):
            self.satellite.orbit_altitude = -100

    def test_update_altitude(self):

        self.satellite.orbit_altitude = 600

        self.assertEqual(
            self.satellite.orbit_altitude, 600
        )

    def test_successful_launch(self):

        self.satellite.launch()

        self.assertEqual(
            self.satellite.status, "Active"
        )

        self.assertEqual(
            self.satellite.fuel_level, 80
        )

        self.assertEqual(
            self.satellite.signal_strength, 100
        )

    def test_low_fuel(self):

        self.satellite.fuel_level = 10

        with self.assertRaises(ValueError):
            self.satellite.launch()

    def test_repeated_launch(self):

        self.satellite.launch()

        with self.assertRaises(ValueError):
            self.satellite.launch()

    def test_update_signal(self):

        self.satellite.launch()
        self.satellite.update_signal(75)

        self.assertEqual(
            self.satellite.signal_strength, 75
        )

    def test_invalid_signal(self):

        self.satellite.launch()

        with self.assertRaises(ValueError):
            self.satellite.update_signal(120)

    def test_inactive_signal(self):

        with self.assertRaises(ValueError):
            self.satellite.update_signal(80)

    def test_get_details(self):

        details = self.satellite.get_details()

        self.assertEqual(
            details["vehicle_id"], "SAT-001"
        )

        self.assertEqual(
            details["type"], "Satellite"
        )

        self.assertEqual(
            details["orbit_altitude"], 550
        )

    
    def test_signal_reset_on_maintenance(self):
        self.satellite.launch()
        self.satellite.update_status("Maintenance")
        self.assertEqual(self.satellite.signal_strength, 0)

    def test_signal_reset_on_completion(self):
        self.satellite.launch()
        self.satellite.update_status("Completed")
        self.assertEqual(self.satellite.signal_strength, 0)

    def test_invalid_transition_preserves_signal(self):
        self.satellite.launch()

        with self.assertRaises(ValueError):
            self.satellite.update_status("Available")

        self.assertEqual(self.satellite.signal_strength, 100)
        self.assertEqual(self.satellite.status, "Active")

    def test_invalid_signal_type(self):
        self.satellite.launch()

        with self.assertRaises(ValueError):
            self.satellite.update_signal("80")

    def test_nan_altitude(self):
        with self.assertRaises(ValueError):
            self.satellite.orbit_altitude = float("nan")


if __name__ == "__main__":
    unittest.main()
