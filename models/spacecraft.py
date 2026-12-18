
from models.space_vehicle import SpaceVehicle


class Spacecraft(SpaceVehicle):

    def __init__(
        self,
        vehicle_id,
        name,
        crew_capacity,
        fuel_level=100
    ):
        super().__init__(vehicle_id, name, fuel_level)

        if type(crew_capacity) is not int or crew_capacity <= 0:
            raise ValueError(
                "Crew capacity must be a positive integer."
            )

        self._crew_capacity = crew_capacity
        self._crew_members = []

    @property
    def crew_capacity(self):
        return self._crew_capacity

    @property
    def crew_members(self):
        return self._crew_members.copy()

    def assign_crew(self, astronaut_id):

        if self.status not in ("Available", "Assigned"):
            raise ValueError("Crew assignment is not allowed.")

        if not isinstance(astronaut_id, str) or not astronaut_id.strip():
            raise ValueError("Invalid astronaut ID.")

        astronaut_id = astronaut_id.strip()

        if astronaut_id in self._crew_members:
            raise ValueError("Astronaut already assigned.")

        if len(self._crew_members) >= self.crew_capacity:
            raise ValueError("Spacecraft crew capacity is full.")

        self._crew_members.append(astronaut_id)
        self.update_status("Assigned")

    
    def remove_crew(self, astronaut_id):

        if self.status not in ("Available", "Assigned"):
            raise ValueError("Crew removal is not allowed.")

        if not isinstance(astronaut_id, str) or not astronaut_id.strip():
            raise ValueError("Invalid astronaut ID.")

        astronaut_id = astronaut_id.strip()

        if astronaut_id not in self._crew_members:
            raise ValueError("Astronaut not found.")

        self._crew_members.remove(astronaut_id)

        if not self._crew_members:
            self.update_status("Available")

    def clear_recovered_crew(self):
        if self.status != "Maintenance":
            raise ValueError("Recovery requires maintenance status.")
        self._crew_members.clear()

    def clear_completed_crew(self):

        if self.status != "Completed":
            raise ValueError(
                "Crew can only be cleared after mission completion."
            )

        self._crew_members.clear()
    
    def launch(self):

        if self.status != "Assigned":
            raise ValueError("Spacecraft is not ready for launch.")

        if not self._crew_members:
            raise ValueError("No crew assigned.")

        if self.fuel_level < 30:
            raise ValueError("Insufficient fuel for launch.")

        self.consume_fuel(30)
        self.update_status("Active")

        return f"{self.name} launched successfully."

    def get_details(self):

        return {
            "vehicle_id": self.vehicle_id,
            "name": self.name,
            "type": "Spacecraft",
            "fuel_level": self.fuel_level,
            "status": self.status,
            "crew_capacity": self.crew_capacity,
            "crew_members": self.crew_members
        }
