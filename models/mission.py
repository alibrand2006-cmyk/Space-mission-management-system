
from datetime import date


class Mission:

    VALID_TYPES = (
        "Crewed",
        "Satellite Deployment",
        "Uncrewed"
    )

    def __init__(
        self,
        mission_id,
        name,
        destination,
        objective,
        launch_date,
        mission_type="Crewed"
    ):

        fields = {
            "Mission ID": mission_id,
            "Mission name": name,
            "Destination": destination,
            "Objective": objective
        }

        for field, value in fields.items():
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field} cannot be empty.")

        if mission_type not in self.VALID_TYPES:
            raise ValueError("Invalid mission type.")

        self._mission_id = mission_id.strip()
        self._name = name.strip()
        self._destination = destination.strip()
        self._objective = objective.strip()
        self._mission_type = mission_type

        self.launch_date = launch_date

        self._vehicle_id = None
        self._crew_members = []
        self._status = "Planned"

    @property
    def mission_id(self):
        return self._mission_id

    @property
    def name(self):
        return self._name

    @property
    def destination(self):
        return self._destination

    @property
    def objective(self):
        return self._objective

    @property
    def mission_type(self):
        return self._mission_type

    @property
    def launch_date(self):
        return self._launch_date

    @launch_date.setter
    def launch_date(self, value):

        if getattr(self, "_status", "Planned") != "Planned":
            raise ValueError("Launch date cannot be changed.")

        if not isinstance(value, str):
            raise ValueError("Use YYYY-MM-DD date format.")

        try:
            parsed_date = date.fromisoformat(value)

            if parsed_date.isoformat() != value:
                raise ValueError

        except ValueError:
            raise ValueError(
                "Invalid launch date. Use YYYY-MM-DD."
            )

        self._launch_date = value

    @property
    def vehicle_id(self):
        return self._vehicle_id

    @property
    def crew_members(self):
        return self._crew_members.copy()

    @property
    def status(self):
        return self._status

    def assign_vehicle(self, vehicle_id):

        if self.status != "Planned":
            raise ValueError("Vehicle assignment is not allowed.")

        if not isinstance(vehicle_id, str) or not vehicle_id.strip():
            raise ValueError("Invalid vehicle ID.")

        self._vehicle_id = vehicle_id.strip()

        return "Vehicle assigned successfully."

    def add_crew(self, astronaut_id):

        if self.status != "Planned":
            raise ValueError("Crew assignment is not allowed.")

        if self.mission_type != "Crewed":
            raise ValueError("This mission does not require crew.")

        if not isinstance(astronaut_id, str) or not astronaut_id.strip():
            raise ValueError("Invalid astronaut ID.")

        astronaut_id = astronaut_id.strip()

        if astronaut_id in self._crew_members:
            raise ValueError("Astronaut already assigned.")

        self._crew_members.append(astronaut_id)

        return "Astronaut added successfully."

    
    def remove_crew(self, astronaut_id):

        if self.status != "Planned":
            raise ValueError("Crew removal is not allowed.")

        if not isinstance(astronaut_id, str) or not astronaut_id.strip():
            raise ValueError("Invalid astronaut ID.")

        astronaut_id = astronaut_id.strip()

        if astronaut_id not in self._crew_members:
            raise ValueError("Astronaut not found.")

        self._crew_members.remove(astronaut_id)

        return "Astronaut removed successfully."


    def start_mission(self):

        if self.status != "Planned":
            raise ValueError("Mission cannot be started.")

        if self.vehicle_id is None:
            raise ValueError("No space vehicle assigned.")

        if self.mission_type == "Crewed" and not self._crew_members:
            raise ValueError("No astronauts assigned.")

        self._status = "Active"

        return f"{self.name} started successfully."

    def complete_mission(self):

        if self.status != "Active":
            raise ValueError("Only active missions can be completed.")

        self._status = "Completed"

        return f"{self.name} completed successfully."

    def abort_mission(self):
        """An interrupted flight uses the registry's existing Cancelled status."""
        if self.status != "Active":
            raise ValueError("Only an active flight can be aborted.")
        self._crew_members.clear()
        self._status = "Cancelled"

    def cancel_mission(self):

        if self.status != "Planned":
            raise ValueError("Only planned missions can be cancelled.")

        self._status = "Cancelled"

        return f"{self.name} cancelled."

    def get_details(self):

        return {
            "mission_id": self.mission_id,
            "name": self.name,
            "destination": self.destination,
            "objective": self.objective,
            "mission_type": self.mission_type,
            "launch_date": self.launch_date,
            "vehicle_id": self.vehicle_id,
            "crew_members": self.crew_members,
            "status": self.status
        }
