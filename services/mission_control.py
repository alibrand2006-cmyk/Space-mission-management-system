
from models.space_vehicle import SpaceVehicle
from models.spacecraft import Spacecraft
from models.satellite import Satellite
from models.astronaut import Astronaut
from models.mission import Mission
from copy import deepcopy
from functools import wraps


def transactional(method):

    @wraps(method)
    def wrapper(self, *args, **kwargs):

        resources = (
            list(self._vehicles.values())
            + list(self._astronauts.values())
            + list(self._missions.values())
        )

        snapshots = [
            (resource, deepcopy(resource.__dict__))
            for resource in resources
        ]

        try:
            return method(self, *args, **kwargs)

        except Exception:

            for resource, state in snapshots:
                resource.__dict__.clear()
                resource.__dict__.update(state)

            raise

    return wrapper

class MissionControl:

    def __init__(self):
        self._vehicles = {}
        self._astronauts = {}
        self._missions = {}

    @property
    def vehicles(self):
        return self._vehicles.copy()

    @property
    def astronauts(self):
        return self._astronauts.copy()

    @property
    def missions(self):
        return self._missions.copy()

    @staticmethod
    def _validate_id(resource_id):

        if not isinstance(resource_id, str) or not resource_id.strip():
            raise ValueError("Invalid resource ID.")

        return resource_id.strip()

    # Vehicle management

    def register_vehicle(self, vehicle):

        if not isinstance(vehicle, SpaceVehicle):
            raise ValueError("Invalid space vehicle.")

        if vehicle.vehicle_id in self._vehicles:
            raise ValueError("Vehicle ID already exists.")

        self._vehicles[vehicle.vehicle_id] = vehicle

        return f"{vehicle.name} registered successfully."

    def get_vehicle(self, vehicle_id):

        vehicle_id = self._validate_id(vehicle_id)

        if vehicle_id not in self._vehicles:
            raise ValueError("Vehicle not found.")

        return self._vehicles[vehicle_id]

    def get_all_vehicles(self):

        return [
            vehicle.get_details()
            for vehicle in self._vehicles.values()
        ]

    # Astronaut management

    def register_astronaut(self, astronaut):

        if not isinstance(astronaut, Astronaut):
            raise ValueError("Invalid astronaut.")

        if astronaut.astronaut_id in self._astronauts:
            raise ValueError("Astronaut ID already exists.")

        self._astronauts[astronaut.astronaut_id] = astronaut

        return f"{astronaut.name} registered successfully."

    def get_astronaut(self, astronaut_id):

        astronaut_id = self._validate_id(astronaut_id)

        if astronaut_id not in self._astronauts:
            raise ValueError("Astronaut not found.")

        return self._astronauts[astronaut_id]

    def get_all_astronauts(self):

        return [
            astronaut.get_details()
            for astronaut in self._astronauts.values()
        ]

    # Mission management

    def register_mission(self, mission):

        if not isinstance(mission, Mission):
            raise ValueError("Invalid mission.")

        if mission.mission_id in self._missions:
            raise ValueError("Mission ID already exists.")

        self._missions[mission.mission_id] = mission

        return f"{mission.name} registered successfully."

    def get_mission(self, mission_id):

        mission_id = self._validate_id(mission_id)

        if mission_id not in self._missions:
            raise ValueError("Mission not found.")

        return self._missions[mission_id]

    def get_all_missions(self):

        return [
            mission.get_details()
            for mission in self._missions.values()
        ]

    # Dashboard statistics

    def get_summary(self):

        return {
            "total_vehicles": len(self._vehicles),
            "total_spacecraft": sum(
                isinstance(vehicle, Spacecraft)
                for vehicle in self._vehicles.values()
            ),
            "total_satellites": sum(
                isinstance(vehicle, Satellite)
                for vehicle in self._vehicles.values()
            ),
            "total_astronauts": len(self._astronauts),
            "available_astronauts": sum(
                astronaut.is_available()
                for astronaut in self._astronauts.values()
            ),
            "total_missions": len(self._missions),
            "planned_missions": sum(
                mission.status == "Planned"
                for mission in self._missions.values()
            ),
            "active_missions": sum(
                mission.status == "Active"
                for mission in self._missions.values()
            ),
            "completed_missions": sum(
                mission.status == "Completed"
                for mission in self._missions.values()
            ),
            "cancelled_missions": sum(
                mission.status == "Cancelled"
                for mission in self._missions.values()
            )
        }

    
    # Resource assignment

    @transactional
    def assign_vehicle_to_mission(self, mission_id, vehicle_id):

        mission = self.get_mission(mission_id)
        vehicle = self.get_vehicle(vehicle_id)

        if mission.status != "Planned":
            raise ValueError("Mission must be planned.")

        if mission.vehicle_id is not None:
            raise ValueError("Mission already has a vehicle.")

        if vehicle.status != "Available":
            raise ValueError("Vehicle is not available.")

        if mission.mission_type == "Crewed":
            if not isinstance(vehicle, Spacecraft):
                raise ValueError(
                    "Crewed missions require a spacecraft."
                )

        elif not isinstance(vehicle, Satellite):
            raise ValueError(
                "This mission requires a satellite."
            )

        if isinstance(vehicle, Spacecraft) and vehicle.crew_members:
            raise ValueError("Spacecraft already has crew.")

        for existing_mission in self._missions.values():

            if (
                existing_mission.vehicle_id == vehicle.vehicle_id
                and existing_mission.status in ("Planned", "Active")
            ):
                raise ValueError(
                    "Vehicle is already assigned to another mission."
                )

        mission.assign_vehicle(vehicle.vehicle_id)
        vehicle.update_status("Assigned")

        return "Vehicle assigned to mission successfully."
    
    @transactional
    def assign_astronaut_to_mission(self, mission_id, astronaut_id):

        mission = self.get_mission(mission_id)
        astronaut = self.get_astronaut(astronaut_id)

        if mission.status != "Planned":
            raise ValueError("Mission must be planned.")

        if mission.mission_type != "Crewed":
            raise ValueError("This mission does not require crew.")

        if mission.vehicle_id is None:
            raise ValueError("Assign a spacecraft first.")

        if not astronaut.is_available():
            raise ValueError("Astronaut is not available.")

        vehicle = self.get_vehicle(mission.vehicle_id)

        if not isinstance(vehicle, Spacecraft):
            raise ValueError("Assigned vehicle is not a spacecraft.")

        if vehicle.status != "Assigned":
            raise ValueError("Spacecraft is not ready.")

        if (
            astronaut.astronaut_id in mission.crew_members
            or astronaut.astronaut_id in vehicle.crew_members
        ):
            raise ValueError("Astronaut already assigned.")

        if len(vehicle.crew_members) >= vehicle.crew_capacity:
            raise ValueError("Spacecraft crew capacity is full.")

        vehicle.assign_crew(astronaut.astronaut_id)
        mission.add_crew(astronaut.astronaut_id)
        astronaut.assign_mission(mission.mission_id)

        return "Astronaut assigned successfully."
    
    @transactional
    def remove_astronaut_from_mission(self, mission_id, astronaut_id):

        mission = self.get_mission(mission_id)
        astronaut = self.get_astronaut(astronaut_id)

        if mission.status != "Planned":
            raise ValueError("Mission must be planned.")

        if astronaut.assigned_mission != mission.mission_id:
            raise ValueError("Astronaut is not assigned to this mission.")

        if mission.vehicle_id is None:
            raise ValueError("No spacecraft assigned.")

        vehicle = self.get_vehicle(mission.vehicle_id)

        if not isinstance(vehicle, Spacecraft):
            raise ValueError("Invalid spacecraft.")

        if vehicle.status != "Assigned":
            raise ValueError("Spacecraft is not ready.")

        if (
            astronaut.astronaut_id not in mission.crew_members
            or astronaut.astronaut_id not in vehicle.crew_members
        ):
            raise ValueError("Crew records are inconsistent.")

        vehicle.remove_crew(astronaut.astronaut_id)
        mission.remove_crew(astronaut.astronaut_id)
        astronaut.release_mission()

        # Vehicle remains reserved for the mission
        if vehicle.status == "Available":
            vehicle.update_status("Assigned")

        return "Astronaut removed successfully."

    
    # Mission lifecycle management

    def _validate_mission_resources(self, mission):

        if mission.vehicle_id is None:
            raise ValueError("No vehicle assigned.")

        vehicle = self.get_vehicle(mission.vehicle_id)

        if mission.mission_type == "Crewed":

            if not isinstance(vehicle, Spacecraft):
                raise ValueError("Invalid spacecraft.")

            if set(mission.crew_members) != set(vehicle.crew_members):
                raise ValueError("Crew records are inconsistent.")

        else:

            if not isinstance(vehicle, Satellite):
                raise ValueError("Invalid satellite.")

            if mission.crew_members:
                raise ValueError("Unexpected crew assignment.")

        for astronaut_id in mission.crew_members:

            astronaut = self.get_astronaut(astronaut_id)

            if astronaut.assigned_mission != mission.mission_id:
                raise ValueError("Astronaut assignment is inconsistent.")

        return vehicle
    
    @transactional
    def launch_mission(self, mission_id):

        mission = self.get_mission(mission_id)

        if mission.status != "Planned":
            raise ValueError("Only planned missions can be launched.")

        vehicle = self._validate_mission_resources(mission)

        if vehicle.status != "Assigned":
            raise ValueError("Vehicle is not ready for launch.")

        if mission.mission_type == "Crewed":

            if not mission.crew_members:
                raise ValueError("No astronauts assigned.")

            if vehicle.fuel_level < 30:
                raise ValueError("Insufficient spacecraft fuel.")

        elif vehicle.fuel_level < 20:
            raise ValueError("Insufficient satellite fuel.")

        vehicle.launch()
        mission.start_mission()

        return f"{mission.name} launched successfully."
    
    @transactional
    def complete_mission(self, mission_id):

        mission = self.get_mission(mission_id)

        if mission.status != "Active":
            raise ValueError("Only active missions can be completed.")

        vehicle = self._validate_mission_resources(mission)

        if vehicle.status != "Active":
            raise ValueError("Vehicle is not active.")

        vehicle.update_status("Completed")
        mission.complete_mission()

        for astronaut_id in mission.crew_members:

            astronaut = self.get_astronaut(astronaut_id)
            astronaut.release_mission()

        if isinstance(vehicle, Spacecraft):
            vehicle.clear_completed_crew()

        return f"{mission.name} completed successfully."
    
    @transactional
    def abort_mission(self, mission_id):
        mission = self.get_mission(mission_id)
        if mission.status != "Active":
            raise ValueError("Only active missions can be aborted.")
        vehicle = self._validate_mission_resources(mission)
        if vehicle.status != "Active":
            raise ValueError("Vehicle is not active.")
        vehicle.update_status("Maintenance")
        for aid in mission.crew_members:
            self.get_astronaut(aid).release_mission()
        if isinstance(vehicle, Spacecraft):
            vehicle.clear_recovered_crew()
        mission.abort_mission()
        return f"{mission.name} aborted. Vehicle sent to maintenance."

    @transactional
    def cancel_mission(self, mission_id):

        mission = self.get_mission(mission_id)

        if mission.status != "Planned":
            raise ValueError("Only planned missions can be cancelled.")

        if mission.vehicle_id is not None:

            vehicle = self._validate_mission_resources(mission)

            if vehicle.status != "Assigned":
                raise ValueError("Vehicle reservation is inconsistent.")

            for astronaut_id in mission.crew_members:

                self.remove_astronaut_from_mission(
                    mission.mission_id,
                    astronaut_id
                )

            vehicle.update_status("Available")

        elif mission.crew_members:
            raise ValueError("Crew records are inconsistent.")

        mission.cancel_mission()

        return f"{mission.name} cancelled successfully."

    
    # Vehicle maintenance management
    @transactional
    def start_vehicle_maintenance(self, vehicle_id):

        vehicle = self.get_vehicle(vehicle_id)

        for mission in self._missions.values():

            if (
                mission.vehicle_id == vehicle.vehicle_id
                and mission.status in ("Planned", "Active")
            ):
                raise ValueError(
                    "Vehicle is assigned to an ongoing mission."
                )

        if vehicle.status not in ("Available", "Completed"):
            raise ValueError(
                "Vehicle cannot enter maintenance."
            )

        vehicle.update_status("Maintenance")

        return "Vehicle maintenance started successfully."
    
    @transactional
    def finish_vehicle_maintenance(self, vehicle_id):

        vehicle = self.get_vehicle(vehicle_id)

        if vehicle.status != "Maintenance":
            raise ValueError("Vehicle is not under maintenance.")

        if isinstance(vehicle, Spacecraft) and vehicle.crew_members:
            raise ValueError(
                "Previous crew records must be cleared first."
            )

        vehicle.update_status("Available")

        return "Vehicle maintenance completed successfully."

    def export_state(self):

        return {
            "schema_version": 1,
            "vehicles": self.get_all_vehicles(),
            "astronauts": self.get_all_astronauts(),
            "missions": self.get_all_missions()
        }