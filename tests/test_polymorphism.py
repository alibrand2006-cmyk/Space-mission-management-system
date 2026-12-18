
import unittest

from models.space_vehicle import SpaceVehicle
from models.spacecraft import Spacecraft
from models.satellite import Satellite


class TestPolymorphism(unittest.TestCase):

    def setUp(self):
        self.spacecraft = Spacecraft(
            "SC-001", "Orion", 3
        )

        self.satellite = Satellite(
            "SAT-001", "Orbit-X",
            "Communication", 550
        )

        self.spacecraft.assign_crew("AST-001")

        self.vehicles = [
            self.spacecraft,
            self.satellite
        ]

    def test_common_parent(self):
        for vehicle in self.vehicles:
            self.assertIsInstance(vehicle, SpaceVehicle)

    def test_polymorphic_launch(self):
        for vehicle in self.vehicles:
            vehicle.launch()
            self.assertEqual(vehicle.status, "Active")

    def test_different_fuel_consumption(self):
        for vehicle in self.vehicles:
            vehicle.launch()

        self.assertEqual(self.spacecraft.fuel_level, 70)
        self.assertEqual(self.satellite.fuel_level, 80)

    def test_polymorphic_details(self):
        details = [
            vehicle.get_details()
            for vehicle in self.vehicles
        ]

        self.assertEqual(details[0]["type"], "Spacecraft")
        self.assertEqual(details[1]["type"], "Satellite")

    def test_common_refuel_method(self):
        for vehicle in self.vehicles:
            vehicle.consume_fuel(10)
            vehicle.refuel()

            self.assertEqual(vehicle.fuel_level, 100)


if __name__ == "__main__":
    unittest.main()
