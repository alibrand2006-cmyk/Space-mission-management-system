
import math

from models.space_vehicle import SpaceVehicle


class Satellite(SpaceVehicle):

    VALID_TYPES = (
        "Communication",
        "Weather",
        "Navigation",
        "Research",
        "Earth Observation"
    )

    def __init__(
        self,
        vehicle_id,
        name,
        satellite_type,
        orbit_altitude,
        fuel_level=100
    ):
        super().__init__(vehicle_id, name, fuel_level)

        if satellite_type not in self.VALID_TYPES:
            raise ValueError("Invalid satellite type.")

        self._satellite_type = satellite_type
        self.orbit_altitude = orbit_altitude
        self._signal_strength = 0

    @property
    def satellite_type(self):
        return self._satellite_type

    @property
    def orbit_altitude(self):
        return self._orbit_altitude

    @orbit_altitude.setter
    def orbit_altitude(self, value):

        if (
            type(value) not in (int, float)
            or not math.isfinite(value)
            or value <= 0
        ):
            raise ValueError(
                "Orbit altitude must be a positive number."
            )

        self._orbit_altitude = value

    @property
    def signal_strength(self):
        return self._signal_strength

    def update_signal(self, strength):

        if self.status != "Active":
            raise ValueError("Satellite is not active.")

        if (
            type(strength) not in (int, float)
            or not 0 <= strength <= 100
        ):
            raise ValueError(
                "Signal strength must be between 0 and 100."
            )

        self._signal_strength = strength

    
    def update_status(self, new_status):

        super().update_status(new_status)

        if self.status != "Active":
            self._signal_strength = 0
    

    def launch(self):

        if self.status not in ("Available", "Assigned"):
            raise ValueError(
                "Satellite is not ready for deployment."
            )

        if self.fuel_level < 20:
            raise ValueError(
                "Insufficient fuel for deployment."
            )

        self.consume_fuel(20)
        self.update_status("Active")
        self._signal_strength = 100

        return f"{self.name} deployed successfully."

    def get_details(self):

        return {
            "vehicle_id": self.vehicle_id,
            "name": self.name,
            "type": "Satellite",
            "satellite_type": self.satellite_type,
            "orbit_altitude": self.orbit_altitude,
            "fuel_level": self.fuel_level,
            "signal_strength": self.signal_strength,
            "status": self.status
        }
