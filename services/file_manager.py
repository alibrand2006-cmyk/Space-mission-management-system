from models.spacecraft import Spacecraft
from models.satellite import Satellite
from models.astronaut import Astronaut
from models.mission import Mission

import json
import math
import os
import tempfile
import csv
from io import StringIO

from pathlib import Path
from services.mission_control import MissionControl


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def _finite_number(token):
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("Non-finite JSON number.")
    return value


class FileManager:

    def __init__(self, data_dir=None):

        if data_dir is None:
            data_dir = Path(__file__).resolve().parent.parent / "data"

        self._data_dir = Path(data_dir)
        self._data_dir.mkdir(parents=True, exist_ok=True)

    @property
    def data_dir(self):
        return self._data_dir

    def _get_file_path(self, filename):

        if not isinstance(filename, str) or not filename.strip():
            raise ValueError("Invalid filename.")

        filename = filename.strip()

        if "/" in filename or "\\" in filename:
            raise ValueError("Only filenames are allowed.")

        if not filename.endswith(".json"):
            raise ValueError("File must have a .json extension.")

        return self._data_dir / filename

    def file_exists(self, filename):

        path = self._get_file_path(filename)

        return path.is_file()

    def save_json(self, filename, data):

        path = self._get_file_path(filename)

        if not isinstance(data, (dict, list)):
            raise ValueError("Data must be a dictionary or list.")

        temp_path = None

        try:

            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self._data_dir,
                delete=False
            ) as file:

                temp_path = Path(file.name)

                json.dump(
                    data,
                    file,
                    indent=4,
                    ensure_ascii=False,
                    allow_nan=False
                )

            os.replace(temp_path, path)

        finally:

            if temp_path is not None and temp_path.exists():
                temp_path.unlink()

        return f"{filename} saved successfully."

    def load_json(self, filename):

        path = self._get_file_path(filename)

        if not path.is_file():
            raise FileNotFoundError(
                f"{filename} does not exist."
            )

        try:

            with path.open("r", encoding="utf-8") as file:
                data = json.load(
                    file, object_pairs_hook=_unique_object,
                    parse_float=_finite_number, parse_constant=_finite_number,
                )

        except json.JSONDecodeError as error:

            raise ValueError(
                f"{filename} contains invalid JSON."
            ) from error

        if not isinstance(data, (dict, list)):
            raise ValueError("Invalid JSON data structure.")

        return data

    def save_state(self, control, filename="orbitops.json"):

        if not isinstance(control, MissionControl):
            raise ValueError("Invalid MissionControl object.")

        self._validate_state(control)

        data = control.export_state()

        return self.save_json(filename, data)

    
    @staticmethod
    def _restore_crew(crew):

        if not isinstance(crew, list):
            raise ValueError("Invalid crew records.")

        if any(
            not isinstance(item, str)
            or not item.strip()
            or item != item.strip()
            for item in crew
        ):
            raise ValueError("Invalid crew ID.")

        if len(crew) != len(set(crew)):
            raise ValueError("Duplicate crew records.")

        return crew.copy()

    def load_state(self, filename="orbitops.json"):

        data = self.load_json(filename)

        if not isinstance(data, dict):
            raise ValueError("Invalid project state.")

        if type(data.get("schema_version")) is not int:
            raise ValueError("Invalid schema version.")

        if data["schema_version"] != 1:
            raise ValueError("Unsupported schema version.")

        for key in ("vehicles", "astronauts", "missions"):

            if not isinstance(data.get(key), list):
                raise ValueError(f"Invalid {key} records.")

        control = MissionControl()

        try:

            # Restore vehicles

            for record in data["vehicles"]:

                if record["type"] == "Spacecraft":

                    vehicle = Spacecraft(
                        record["vehicle_id"],
                        record["name"],
                        record["crew_capacity"],
                        record["fuel_level"]
                    )

                    crew = self._restore_crew(
                        record["crew_members"]
                    )

                    if len(crew) > vehicle.crew_capacity:
                        raise ValueError(
                            "Crew capacity exceeded."
                        )

                    vehicle._crew_members = crew

                elif record["type"] == "Satellite":

                    vehicle = Satellite(
                        record["vehicle_id"],
                        record["name"],
                        record["satellite_type"],
                        record["orbit_altitude"],
                        record["fuel_level"]
                    )

                else:
                    raise ValueError("Unknown vehicle type.")

                if record["status"] not in vehicle.VALID_STATUSES:
                    raise ValueError("Invalid vehicle status.")

                vehicle._status = record["status"]

                if isinstance(vehicle, Satellite):

                    signal = record["signal_strength"]

                    if vehicle.status == "Active":
                        vehicle.update_signal(signal)

                    elif type(signal) not in (int, float) or signal != 0:
                        raise ValueError("Invalid inactive signal.")

                if vehicle.get_details() != record:
                    raise ValueError("Invalid vehicle record.")

                control.register_vehicle(vehicle)

            # Restore astronauts

            for record in data["astronauts"]:

                astronaut = Astronaut(
                    record["astronaut_id"],
                    record["name"],
                    record["age"],
                    record["specialization"],
                    record["experience"]
                )

                if record["assigned_mission"] is not None:

                    astronaut.assign_mission(
                        record["assigned_mission"]
                    )

                if astronaut.get_details() != record:
                    raise ValueError("Invalid astronaut record.")

                control.register_astronaut(astronaut)

            # Restore missions

            for record in data["missions"]:

                mission = Mission(
                    record["mission_id"],
                    record["name"],
                    record["destination"],
                    record["objective"],
                    record["launch_date"],
                    record["mission_type"]
                )

                if record["vehicle_id"] is not None:
                    mission.assign_vehicle(record["vehicle_id"])

                crew = self._restore_crew(
                    record["crew_members"]
                )

                for astronaut_id in crew:
                    mission.add_crew(astronaut_id)

                if record["status"] not in (
                    "Planned",
                    "Active",
                    "Completed",
                    "Cancelled"
                ):
                    raise ValueError("Invalid mission status.")

                mission._status = record["status"]

                if mission.get_details() != record:
                    raise ValueError("Invalid mission record.")

                control.register_mission(mission)

        except (KeyError, TypeError) as error:

            raise ValueError(
                "Invalid saved project records."
            ) from error

        self._validate_state(control)

        return control

    
    def _validate_state(self, control):

        vehicles = control.vehicles
        astronauts = control.astronauts
        missions = control.missions

        reserved_vehicles = {}
        assigned_astronauts = {}

        for mission in missions.values():

            if mission.vehicle_id is not None:

                if mission.vehicle_id not in vehicles:
                    raise ValueError("Mission vehicle not found.")

                vehicle = vehicles[mission.vehicle_id]

                if mission.mission_type == "Crewed":

                    if not isinstance(vehicle, Spacecraft):
                        raise ValueError("Invalid mission spacecraft.")

                elif not isinstance(vehicle, Satellite):
                    raise ValueError("Invalid mission satellite.")

            for astronaut_id in mission.crew_members:

                if astronaut_id not in astronauts:
                    raise ValueError("Mission astronaut not found.")

            if mission.status == "Cancelled":

                if mission.crew_members:
                    raise ValueError("Cancelled mission has crew.")

                continue

            if mission.status == "Completed":

                if mission.vehicle_id is None:
                    raise ValueError("Completed mission has no vehicle.")

                if (
                    mission.mission_type == "Crewed"
                    and not mission.crew_members
                ):
                    raise ValueError("Completed mission has no crew.")

                continue

            if mission.vehicle_id is None:

                if mission.status == "Active" or mission.crew_members:
                    raise ValueError("Mission resources are incomplete.")

                continue

            vehicle = vehicles[mission.vehicle_id]

            if vehicle.vehicle_id in reserved_vehicles:
                raise ValueError("Vehicle double booking detected.")

            reserved_vehicles[vehicle.vehicle_id] = mission.mission_id

            expected_status = (
                "Active" if mission.status == "Active"
                else "Assigned"
            )

            if vehicle.status != expected_status:
                raise ValueError("Vehicle status is inconsistent.")

            if isinstance(vehicle, Spacecraft):

                if set(vehicle.crew_members) != set(mission.crew_members):
                    raise ValueError("Crew records are inconsistent.")

                if mission.status == "Active" and not mission.crew_members:
                    raise ValueError("Active spacecraft has no crew.")

            for astronaut_id in mission.crew_members:

                if astronaut_id in assigned_astronauts:
                    raise ValueError("Astronaut double booking detected.")

                assigned_astronauts[astronaut_id] = mission.mission_id

        for astronaut in astronauts.values():

            expected_mission = assigned_astronauts.get(
                astronaut.astronaut_id
            )

            if astronaut.assigned_mission != expected_mission:
                raise ValueError("Astronaut assignment is inconsistent.")

        for vehicle in vehicles.values():

            if vehicle.status in ("Assigned", "Active"):

                if vehicle.vehicle_id not in reserved_vehicles:
                    raise ValueError("Vehicle has no assigned mission.")

            elif isinstance(vehicle, Spacecraft):

                if vehicle.crew_members:
                    raise ValueError("Inactive spacecraft has crew.")

    
    @staticmethod
    def _write_missions(file, records):
        fields = [
            "mission_id",
            "name",
            "destination",
            "objective",
            "mission_type",
            "launch_date",
            "vehicle_id",
            "crew_members",
            "status"
        ]

        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for record in records:
            row = record.copy()
            row["crew_members"] = ", ".join(row["crew_members"])
            for key, value in row.items():
                if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
                    row[key] = "'" + value
            writer.writerow(row)

    @classmethod
    def mission_report_bytes(cls, missions):
        """Export just the selected missions without a shared report file."""
        with StringIO(newline="") as output:
            cls._write_missions(output, (m.get_details() for m in missions))
            return output.getvalue().encode("utf-8-sig")

    def export_missions_csv(self, control):

        if not isinstance(control, MissionControl):
            raise ValueError("Invalid MissionControl object.")

        self._validate_state(control)

        path = self._data_dir / "missions_report.csv"

        temp_path = None

        try:

            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8-sig",
                newline="",
                dir=self._data_dir,
                delete=False
            ) as file:

                temp_path = Path(file.name)

                self._write_missions(file, control.get_all_missions())

            os.replace(temp_path, path)

        finally:

            if temp_path is not None and temp_path.exists():
                temp_path.unlink()

        return "Mission report exported successfully."

    def load_or_create_state(self, filename="orbitops.json"):

        try:

            return self.load_state(filename)

        except FileNotFoundError:

            control = MissionControl()

            self.save_state(control, filename)

            return control