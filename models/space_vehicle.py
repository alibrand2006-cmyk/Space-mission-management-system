
import math
from abc import ABC, abstractmethod


class SpaceVehicle(ABC):

    VALID_STATUSES = (
        "Available",
        "Assigned",
        "Active",
        "Maintenance",
        "Completed"
    )


    ALLOWED_TRANSITIONS = {
        "Available": ("Assigned", "Active", "Maintenance"),
        "Assigned": ("Available", "Active", "Maintenance"),
        "Active": ("Completed", "Maintenance"),
        "Maintenance": ("Available",),
        "Completed": ("Maintenance",)
    }


    def __init__(self, vehicle_id, name, fuel_level=100):

        if not isinstance(vehicle_id, str) or not vehicle_id.strip():
            raise ValueError("Vehicle ID cannot be empty.")

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Vehicle name cannot be empty.")

        self._vehicle_id = vehicle_id.strip()
        self._name = name.strip()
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

        if type(value) not in (int, float):
            raise ValueError("Fuel level must be numeric.")

        if not math.isfinite(value) or not 0 <= value <= 100:
            raise ValueError(
                "Fuel level must be between 0 and 100."
            )

        self._fuel_level = value

    
    @property
    def status(self):
        return self._status

    def update_status(self, new_status):

        if new_status not in self.VALID_STATUSES:
            raise ValueError("Invalid vehicle status.")

        if new_status == self._status:
            return

        allowed = self.ALLOWED_TRANSITIONS[self._status]

        if new_status not in allowed:
            raise ValueError(
                f"Cannot change status from "
                f"{self._status} to {new_status}."
            )

        self._status = new_status


    def refuel(self):
        self.fuel_level = 100

    def consume_fuel(self, amount):

        if type(amount) not in (int, float):
            raise ValueError("Fuel amount must be numeric.")

        if not math.isfinite(amount) or amount <= 0:
            raise ValueError("Fuel amount must be positive and finite.")

        if amount > self.fuel_level:
            raise ValueError("Insufficient fuel.")

        self.fuel_level -= amount

    @abstractmethod
    def launch(self):
        pass

    @abstractmethod
    def get_details(self):
        pass
