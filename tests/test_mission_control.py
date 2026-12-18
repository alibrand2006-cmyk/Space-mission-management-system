
import unittest

from services.mission_control import MissionControl
from models.spacecraft import Spacecraft
from models.satellite import Satellite
from models.astronaut import Astronaut
from models.mission import Mission
from unittest.mock import patch



class TestMissionControl(unittest.TestCase):

    def setUp(self):

        self.control = MissionControl()

        self.spacecraft = Spacecraft(
            "V001", "Explorer", 4
        )

        self.satellite = Satellite(
            "V002", "OrbitSat", "Communication", 500
        )

        self.astronaut = Astronaut(
            "A001", "Abdullah", 25, "Pilot", 5
        )

        self.mission = Mission(
            "M001", "Lunar Explorer", "Moon",
            "Research", "2027-06-15", "Crewed"
        )

    def test_initial_state(self):

        self.assertEqual(self.control.vehicles, {})
        self.assertEqual(self.control.astronauts, {})
        self.assertEqual(self.control.missions, {})

    def test_register_spacecraft(self):

        self.control.register_vehicle(self.spacecraft)

        self.assertIs(
            self.control.get_vehicle("V001"),
            self.spacecraft
        )

    def test_register_satellite(self):

        self.control.register_vehicle(self.satellite)

        self.assertIs(
            self.control.get_vehicle("V002"),
            self.satellite
        )

    def test_duplicate_vehicle(self):

        self.control.register_vehicle(self.spacecraft)

        with self.assertRaises(ValueError):
            self.control.register_vehicle(self.spacecraft)

    def test_invalid_vehicle(self):

        with self.assertRaises(ValueError):
            self.control.register_vehicle("Invalid")

    def test_missing_vehicle(self):

        with self.assertRaises(ValueError):
            self.control.get_vehicle("V999")

    def test_register_astronaut(self):

        self.control.register_astronaut(self.astronaut)

        self.assertIs(
            self.control.get_astronaut("A001"),
            self.astronaut
        )

    def test_duplicate_astronaut(self):

        self.control.register_astronaut(self.astronaut)

        with self.assertRaises(ValueError):
            self.control.register_astronaut(self.astronaut)

    def test_invalid_astronaut(self):

        with self.assertRaises(ValueError):
            self.control.register_astronaut(None)

    def test_missing_astronaut(self):

        with self.assertRaises(ValueError):
            self.control.get_astronaut("A999")

    def test_register_mission(self):

        self.control.register_mission(self.mission)

        self.assertIs(
            self.control.get_mission("M001"),
            self.mission
        )

    def test_duplicate_mission(self):

        self.control.register_mission(self.mission)

        with self.assertRaises(ValueError):
            self.control.register_mission(self.mission)

    def test_invalid_mission(self):

        with self.assertRaises(ValueError):
            self.control.register_mission(123)

    def test_missing_mission(self):

        with self.assertRaises(ValueError):
            self.control.get_mission("M999")

    def test_get_all_resources(self):

        self.control.register_vehicle(self.spacecraft)
        self.control.register_vehicle(self.satellite)
        self.control.register_astronaut(self.astronaut)
        self.control.register_mission(self.mission)

        self.assertEqual(
            len(self.control.get_all_vehicles()), 2
        )

        self.assertEqual(
            len(self.control.get_all_astronauts()), 1
        )

        self.assertEqual(
            len(self.control.get_all_missions()), 1
        )

    def test_id_normalization(self):

        self.control.register_vehicle(self.spacecraft)

        self.assertIs(
            self.control.get_vehicle(" V001 "),
            self.spacecraft
        )

    def test_invalid_resource_id(self):

        for value in ["", " ", None, 123]:

            with self.subTest(value=value):

                with self.assertRaises(ValueError):
                    self.control.get_vehicle(value)

    def test_dictionary_encapsulation(self):

        self.control.register_vehicle(self.spacecraft)

        vehicles = self.control.vehicles
        vehicles.clear()

        self.assertEqual(len(self.control.vehicles), 1)

    def test_summary(self):

        self.control.register_vehicle(self.spacecraft)
        self.control.register_vehicle(self.satellite)
        self.control.register_astronaut(self.astronaut)
        self.control.register_mission(self.mission)

        summary = self.control.get_summary()

        self.assertEqual(summary["total_vehicles"], 2)
        self.assertEqual(summary["total_spacecraft"], 1)
        self.assertEqual(summary["total_satellites"], 1)
        self.assertEqual(summary["total_astronauts"], 1)
        self.assertEqual(summary["available_astronauts"], 1)
        self.assertEqual(summary["total_missions"], 1)
        self.assertEqual(summary["planned_missions"], 1)
        self.assertEqual(summary["active_missions"], 0)
        self.assertEqual(summary["completed_missions"], 0)
        self.assertEqual(summary["cancelled_missions"], 0)

    
    def prepare_resources(self):

        self.control.register_vehicle(self.spacecraft)
        self.control.register_vehicle(self.satellite)
        self.control.register_astronaut(self.astronaut)
        self.control.register_mission(self.mission)

    def test_assign_vehicle_to_mission(self):

        self.prepare_resources()

        self.control.assign_vehicle_to_mission("M001", "V001")

        self.assertEqual(self.mission.vehicle_id, "V001")
        self.assertEqual(self.spacecraft.status, "Assigned")

    def test_assign_unavailable_vehicle(self):

        self.prepare_resources()
        self.spacecraft.update_status("Maintenance")

        with self.assertRaises(ValueError):
            self.control.assign_vehicle_to_mission("M001", "V001")

        self.assertIsNone(self.mission.vehicle_id)

    def test_duplicate_vehicle_assignment(self):

        self.prepare_resources()

        self.control.assign_vehicle_to_mission("M001", "V001")

        with self.assertRaises(ValueError):
            self.control.assign_vehicle_to_mission("M001", "V001")

    def test_wrong_vehicle_type(self):

        self.prepare_resources()

        with self.assertRaises(ValueError):
            self.control.assign_vehicle_to_mission("M001", "V002")

        self.assertEqual(self.satellite.status, "Available")
        self.assertIsNone(self.mission.vehicle_id)

    def test_vehicle_double_booking(self):

        self.prepare_resources()

        second_mission = Mission(
            "M002", "Mars Explorer", "Mars",
            "Research", "2027-08-20", "Crewed"
        )

        self.control.register_mission(second_mission)
        self.control.assign_vehicle_to_mission("M001", "V001")

        with self.assertRaises(ValueError):
            self.control.assign_vehicle_to_mission("M002", "V001")

        self.assertIsNone(second_mission.vehicle_id)

    def test_assign_satellite_to_mission(self):

        self.prepare_resources()

        mission = Mission(
            "M002", "Orbit Mission", "Earth Orbit",
            "Communication", "2027-06-15",
            "Satellite Deployment"
        )

        self.control.register_mission(mission)
        self.control.assign_vehicle_to_mission("M002", "V002")

        self.assertEqual(mission.vehicle_id, "V002")
        self.assertEqual(self.satellite.status, "Assigned")

    def test_assign_astronaut_to_mission(self):

        self.prepare_resources()

        self.control.assign_vehicle_to_mission("M001", "V001")
        self.control.assign_astronaut_to_mission("M001", "A001")

        self.assertIn("A001", self.mission.crew_members)
        self.assertIn("A001", self.spacecraft.crew_members)
        self.assertEqual(self.astronaut.assigned_mission, "M001")
        self.assertEqual(self.astronaut.status, "Assigned")

    def test_assign_astronaut_without_vehicle(self):

        self.prepare_resources()

        with self.assertRaises(ValueError):
            self.control.assign_astronaut_to_mission("M001", "A001")

        self.assertTrue(self.astronaut.is_available())

    def test_duplicate_astronaut_assignment(self):

        self.prepare_resources()

        self.control.assign_vehicle_to_mission("M001", "V001")
        self.control.assign_astronaut_to_mission("M001", "A001")

        with self.assertRaises(ValueError):
            self.control.assign_astronaut_to_mission("M001", "A001")

        self.assertEqual(len(self.mission.crew_members), 1)

    def test_astronaut_double_booking(self):

        self.prepare_resources()

        second_vehicle = Spacecraft("V003", "Discovery", 4)

        second_mission = Mission(
            "M002", "Mars Mission", "Mars",
            "Research", "2027-08-20", "Crewed"
        )

        self.control.register_vehicle(second_vehicle)
        self.control.register_mission(second_mission)

        self.control.assign_vehicle_to_mission("M001", "V001")
        self.control.assign_vehicle_to_mission("M002", "V003")

        self.control.assign_astronaut_to_mission("M001", "A001")

        with self.assertRaises(ValueError):
            self.control.assign_astronaut_to_mission("M002", "A001")

        self.assertEqual(second_mission.crew_members, [])
        self.assertEqual(second_vehicle.crew_members, [])
        self.assertEqual(self.astronaut.assigned_mission, "M001")

    def test_crew_capacity_validation(self):

        self.prepare_resources()

        vehicle = Spacecraft("V003", "Small Explorer", 1)

        astronaut = Astronaut(
            "A002", "Ali", 26, "Engineer", 5
        )

        self.control.register_vehicle(vehicle)
        self.control.register_astronaut(astronaut)

        self.control.assign_vehicle_to_mission("M001", "V003")
        self.control.assign_astronaut_to_mission("M001", "A001")

        with self.assertRaises(ValueError):
            self.control.assign_astronaut_to_mission("M001", "A002")

        self.assertEqual(len(vehicle.crew_members), 1)
        self.assertEqual(len(self.mission.crew_members), 1)
        self.assertTrue(astronaut.is_available())

    def test_remove_astronaut_from_mission(self):

        self.prepare_resources()

        self.control.assign_vehicle_to_mission("M001", "V001")
        self.control.assign_astronaut_to_mission("M001", "A001")
        self.control.remove_astronaut_from_mission("M001", "A001")

        self.assertEqual(self.mission.crew_members, [])
        self.assertEqual(self.spacecraft.crew_members, [])
        self.assertTrue(self.astronaut.is_available())
        self.assertEqual(self.spacecraft.status, "Assigned")

    def test_remove_unassigned_astronaut(self):

        self.prepare_resources()

        with self.assertRaises(ValueError):
            self.control.remove_astronaut_from_mission("M001", "A001")

    def test_assignment_to_cancelled_mission(self):

        self.prepare_resources()
        self.mission.cancel_mission()

        with self.assertRaises(ValueError):
            self.control.assign_vehicle_to_mission("M001", "V001")

        self.assertEqual(self.spacecraft.status, "Available")

    def test_assignment_id_normalization(self):

        self.prepare_resources()

        self.control.assign_vehicle_to_mission(" M001 ", " V001 ")
        self.control.assign_astronaut_to_mission(" M001 ", " A001 ")

        self.assertEqual(self.mission.vehicle_id, "V001")
        self.assertEqual(self.mission.crew_members, ["A001"])

    
    def prepare_crewed_mission(self):

        self.prepare_resources()

        self.control.assign_vehicle_to_mission("M001", "V001")
        self.control.assign_astronaut_to_mission("M001", "A001")

    def test_launch_crewed_mission(self):

        self.prepare_crewed_mission()

        self.control.launch_mission("M001")

        self.assertEqual(self.mission.status, "Active")
        self.assertEqual(self.spacecraft.status, "Active")
        self.assertEqual(self.spacecraft.fuel_level, 70)
        self.assertEqual(self.astronaut.assigned_mission, "M001")

    def test_launch_satellite_mission(self):

        self.prepare_resources()

        mission = Mission(
            "M002", "Satellite Mission", "Earth Orbit",
            "Communication", "2027-06-15",
            "Satellite Deployment"
        )

        self.control.register_mission(mission)
        self.control.assign_vehicle_to_mission("M002", "V002")

        self.control.launch_mission("M002")

        self.assertEqual(mission.status, "Active")
        self.assertEqual(self.satellite.status, "Active")
        self.assertEqual(self.satellite.fuel_level, 80)
        self.assertEqual(self.satellite.signal_strength, 100)

    def test_launch_without_vehicle(self):

        self.prepare_resources()

        with self.assertRaises(ValueError):
            self.control.launch_mission("M001")

        self.assertEqual(self.mission.status, "Planned")

    def test_launch_without_crew(self):

        self.prepare_resources()

        self.control.assign_vehicle_to_mission("M001", "V001")

        with self.assertRaises(ValueError):
            self.control.launch_mission("M001")

        self.assertEqual(self.mission.status, "Planned")
        self.assertEqual(self.spacecraft.status, "Assigned")
        self.assertEqual(self.spacecraft.fuel_level, 100)

    def test_launch_with_insufficient_fuel(self):

        self.prepare_crewed_mission()

        self.spacecraft.fuel_level = 20

        with self.assertRaises(ValueError):
            self.control.launch_mission("M001")

        self.assertEqual(self.mission.status, "Planned")
        self.assertEqual(self.spacecraft.status, "Assigned")
        self.assertEqual(self.spacecraft.fuel_level, 20)

    def test_duplicate_mission_launch(self):

        self.prepare_crewed_mission()

        self.control.launch_mission("M001")

        with self.assertRaises(ValueError):
            self.control.launch_mission("M001")

        self.assertEqual(self.spacecraft.fuel_level, 70)

    def test_complete_active_mission(self):

        self.prepare_crewed_mission()

        self.control.launch_mission("M001")
        self.control.complete_mission("M001")

        self.assertEqual(self.mission.status, "Completed")
        self.assertEqual(self.spacecraft.status, "Completed")
        self.assertTrue(self.astronaut.is_available())
        self.assertIsNone(self.astronaut.assigned_mission)

    def test_complete_planned_mission(self):

        self.prepare_crewed_mission()

        with self.assertRaises(ValueError):
            self.control.complete_mission("M001")

        self.assertEqual(self.mission.status, "Planned")
        self.assertEqual(self.spacecraft.status, "Assigned")

    def test_cancel_planned_mission(self):

        self.prepare_crewed_mission()

        self.control.cancel_mission("M001")

        self.assertEqual(self.mission.status, "Cancelled")
        self.assertEqual(self.spacecraft.status, "Available")
        self.assertTrue(self.astronaut.is_available())
        self.assertEqual(self.spacecraft.crew_members, [])
        self.assertEqual(self.mission.crew_members, [])

    def test_cancel_active_mission(self):

        self.prepare_crewed_mission()

        self.control.launch_mission("M001")

        with self.assertRaises(ValueError):
            self.control.cancel_mission("M001")

        self.assertEqual(self.mission.status, "Active")
        self.assertEqual(self.spacecraft.status, "Active")

    def test_cancel_mission_without_resources(self):

        self.prepare_resources()

        self.control.cancel_mission("M001")

        self.assertEqual(self.mission.status, "Cancelled")

    def test_complete_satellite_mission(self):

        self.prepare_resources()

        mission = Mission(
            "M002", "Orbit Mission", "Earth Orbit",
            "Research", "2027-06-15",
            "Satellite Deployment"
        )

        self.control.register_mission(mission)
        self.control.assign_vehicle_to_mission("M002", "V002")
        self.control.launch_mission("M002")
        self.control.complete_mission("M002")

        self.assertEqual(mission.status, "Completed")
        self.assertEqual(self.satellite.status, "Completed")
        self.assertEqual(self.satellite.signal_strength, 0)

    def test_resource_reuse_after_cancellation(self):

        self.prepare_crewed_mission()

        self.control.cancel_mission("M001")

        mission = Mission(
            "M002", "Mars Explorer", "Mars",
            "Research", "2027-08-20", "Crewed"
        )

        self.control.register_mission(mission)
        self.control.assign_vehicle_to_mission("M002", "V001")
        self.control.assign_astronaut_to_mission("M002", "A001")

        self.assertEqual(mission.vehicle_id, "V001")
        self.assertEqual(self.astronaut.assigned_mission, "M002")

    def test_summary_after_completion(self):

        self.prepare_crewed_mission()

        self.control.launch_mission("M001")
        self.control.complete_mission("M001")

        summary = self.control.get_summary()

        self.assertEqual(summary["completed_missions"], 1)
        self.assertEqual(summary["active_missions"], 0)
        self.assertEqual(summary["planned_missions"], 0)
        self.assertEqual(summary["available_astronauts"], 1)

    def test_inconsistent_crew_records(self):

        self.prepare_crewed_mission()

        self.mission.remove_crew("A001")

        with self.assertRaises(ValueError):
            self.control.launch_mission("M001")

        self.assertEqual(self.mission.status, "Planned")
        self.assertEqual(self.spacecraft.fuel_level, 100)

    
    def test_start_vehicle_maintenance(self):

        self.prepare_resources()

        self.control.start_vehicle_maintenance("V001")

        self.assertEqual(
            self.spacecraft.status, "Maintenance"
        )

    def test_finish_vehicle_maintenance(self):

        self.prepare_resources()

        self.control.start_vehicle_maintenance("V001")
        self.control.finish_vehicle_maintenance("V001")

        self.assertEqual(
            self.spacecraft.status, "Available"
        )

    def test_maintenance_assigned_vehicle(self):

        self.prepare_crewed_mission()

        with self.assertRaises(ValueError):
            self.control.start_vehicle_maintenance("V001")

        self.assertEqual(
            self.spacecraft.status, "Assigned"
        )

    def test_maintenance_active_vehicle(self):

        self.prepare_crewed_mission()
        self.control.launch_mission("M001")

        with self.assertRaises(ValueError):
            self.control.start_vehicle_maintenance("V001")

        self.assertEqual(
            self.spacecraft.status, "Active"
        )

    def test_duplicate_maintenance(self):

        self.prepare_resources()
        self.control.start_vehicle_maintenance("V001")

        with self.assertRaises(ValueError):
            self.control.start_vehicle_maintenance("V001")

    def test_finish_without_maintenance(self):

        self.prepare_resources()

        with self.assertRaises(ValueError):
            self.control.finish_vehicle_maintenance("V001")

    def test_assign_vehicle_under_maintenance(self):

        self.prepare_resources()
        self.control.start_vehicle_maintenance("V001")

        with self.assertRaises(ValueError):
            self.control.assign_vehicle_to_mission(
                "M001", "V001"
            )

        self.assertIsNone(self.mission.vehicle_id)

    def test_assignment_after_maintenance(self):

        self.prepare_resources()

        self.control.start_vehicle_maintenance("V001")
        self.control.finish_vehicle_maintenance("V001")
        self.control.assign_vehicle_to_mission(
            "M001", "V001"
        )

        self.assertEqual(self.mission.vehicle_id, "V001")
        self.assertEqual(self.spacecraft.status, "Assigned")

    def test_satellite_maintenance_and_reuse(self):

        self.prepare_resources()

        mission = Mission(
            "M002", "Orbit Mission", "Earth Orbit",
            "Research", "2027-06-15",
            "Satellite Deployment"
        )

        self.control.register_mission(mission)
        self.control.assign_vehicle_to_mission(
            "M002", "V002"
        )
        self.control.launch_mission("M002")
        self.control.complete_mission("M002")

        self.control.start_vehicle_maintenance("V002")
        self.control.finish_vehicle_maintenance("V002")

        second_mission = Mission(
            "M003", "Second Orbit Mission", "Earth Orbit",
            "Communication", "2027-08-20",
            "Satellite Deployment"
        )

        self.control.register_mission(second_mission)
        self.control.assign_vehicle_to_mission(
            "M003", "V002"
        )

        self.assertEqual(self.satellite.status, "Assigned")
        self.assertEqual(second_mission.vehicle_id, "V002")
        self.assertEqual(mission.status, "Completed")
        self.assertEqual(mission.vehicle_id, "V002")

    def test_completed_spacecraft_crew_safety(self):

        self.prepare_crewed_mission()

        self.control.launch_mission("M001")
        self.control.complete_mission("M001")

        self.assertEqual(self.spacecraft.crew_members, [])
        self.assertEqual(self.mission.crew_members, ["A001"])
        self.assertTrue(self.astronaut.is_available())

        self.control.start_vehicle_maintenance("V001")
        self.control.finish_vehicle_maintenance("V001")

        self.assertEqual(self.spacecraft.status, "Available")
        self.assertEqual(self.mission.status, "Completed")

    def test_spacecraft_reuse_after_completion(self):

        self.prepare_crewed_mission()

        self.control.launch_mission("M001")
        self.control.complete_mission("M001")

        self.control.start_vehicle_maintenance("V001")
        self.control.finish_vehicle_maintenance("V001")

        second_mission = Mission(
            "M002", "Mars Explorer", "Mars",
            "Research", "2027-08-20", "Crewed"
        )

        self.control.register_mission(second_mission)

        self.control.assign_vehicle_to_mission("M002", "V001")
        self.control.assign_astronaut_to_mission("M002", "A001")

        self.assertEqual(self.spacecraft.status, "Assigned")
        self.assertEqual(self.astronaut.assigned_mission, "M002")
        self.assertEqual(self.mission.status, "Completed")
        self.assertEqual(self.mission.crew_members, ["A001"])

    def test_clear_crew_during_active_mission(self):

        self.prepare_crewed_mission()
        self.control.launch_mission("M001")

        with self.assertRaises(ValueError):
            self.spacecraft.clear_completed_crew()

        self.assertEqual(self.spacecraft.crew_members, ["A001"])

    def test_assignment_rollback(self):

        self.prepare_resources()
        self.control.assign_vehicle_to_mission("M001", "V001")

        with patch.object(
            Astronaut,
            "assign_mission",
            side_effect=RuntimeError("Assignment failed")
        ):
            with self.assertRaises(RuntimeError):
                self.control.assign_astronaut_to_mission(
                    "M001", "A001"
                )

        self.assertEqual(self.mission.crew_members, [])
        self.assertEqual(self.spacecraft.crew_members, [])
        self.assertTrue(self.astronaut.is_available())


    def test_launch_rollback(self):

        self.prepare_crewed_mission()

        with patch.object(
            Mission,
            "start_mission",
            side_effect=RuntimeError("Launch failed")
        ):
            with self.assertRaises(RuntimeError):
                self.control.launch_mission("M001")

        self.assertEqual(self.mission.status, "Planned")
        self.assertEqual(self.spacecraft.status, "Assigned")
        self.assertEqual(self.spacecraft.fuel_level, 100)


    def test_completion_rollback(self):

        self.prepare_crewed_mission()
        self.control.launch_mission("M001")

        with patch.object(
            Astronaut,
            "release_mission",
            side_effect=RuntimeError("Release failed")
        ):
            with self.assertRaises(RuntimeError):
                self.control.complete_mission("M001")

        self.assertEqual(self.mission.status, "Active")
        self.assertEqual(self.spacecraft.status, "Active")
        self.assertEqual(self.astronaut.assigned_mission, "M001")
        self.assertEqual(self.spacecraft.crew_members, ["A001"])


    def test_cancellation_rollback(self):

        self.prepare_crewed_mission()

        with patch.object(
            Mission,
            "cancel_mission",
            side_effect=RuntimeError("Cancellation failed")
        ):
            with self.assertRaises(RuntimeError):
                self.control.cancel_mission("M001")

        self.assertEqual(self.mission.status, "Planned")
        self.assertEqual(self.spacecraft.status, "Assigned")
        self.assertEqual(self.mission.crew_members, ["A001"])
        self.assertEqual(self.spacecraft.crew_members, ["A001"])
        self.assertEqual(self.astronaut.assigned_mission, "M001")

if __name__ == "__main__":
    unittest.main()
