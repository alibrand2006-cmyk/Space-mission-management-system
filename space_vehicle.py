
from abc import ABC, abstractmethod


class SpaceVehicle(ABC):

    def __init__(self, vehicle_id, name, fuel_level=100):
        self._vehicle_id = vehicle_id
        self._name = name
        self.fuel_level = fuel_level
        self._status = "Available"

    @property
    def vehicle_id(self):
        return self._vehicle_id

    @property
    def name(self):
        return self._name

    @property
    def fuel_level(self):
        return self._fuel_level

    @fuel_level.setter
    def fuel_level(self, value):
        if not 0 <= value <= 100:
            raise ValueError(
                "Fuel level must be between 0 and 100."
            )
        self._fuel_level = value

    @property
    def status(self):
        return self._status

    def update_status(self, new_status):
        valid_statuses = [
            "Available",
            "Assigned",
            "Active",
            "Maintenance",
            "Completed"
        ]

        if new_status not in valid_statuses:
            raise ValueError("Invalid vehicle status.")

        self._status = new_status

    def refuel(self):
        self.fuel_level = 100

    def consume_fuel(self, amount):
        if amount <= 0:
            raise ValueError("Fuel amount must be positive.")

        if amount > self.fuel_level:
            raise ValueError("Insufficient fuel.")

        self.fuel_level -= amount

    @abstractmethod
    def launch(self):
        pass

    @abstractmethod
    def get_details(self):
        pass
