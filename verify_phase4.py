"""Isolated lifecycle smoke test. Does not touch the project registry."""
from tempfile import TemporaryDirectory
from services.file_manager import FileManager
from services.mission_control import MissionControl
from models.astronaut import Astronaut
from models.spacecraft import Spacecraft
from models.mission import Mission

with TemporaryDirectory() as temp:
    store=FileManager(temp)
    c=MissionControl()
    c.register_vehicle(Spacecraft("SC1","Orion",2))
    c.register_astronaut(Astronaut("A1","Pilot",32,"Pilot",5))
    c.register_mission(Mission("M1","Survey","Earth orbit","Survey coast","2026-12-17","Crewed"))
    c.assign_vehicle_to_mission("M1","SC1")
    c.assign_astronaut_to_mission("M1","A1")
    c.launch_mission("M1")
    store.save_state(c)
    c=store.load_state()
    try:
        c.launch_mission("M1")
    except ValueError:
        pass
    else:
        raise AssertionError("Duplicate launch allowed")
    assert c.vehicles["SC1"].fuel_level==70
    c.abort_mission("M1")
    store.save_state(c)
    a=store.load_state()
    assert a.missions["M1"].status=="Cancelled"
    assert a.vehicles["SC1"].status=="Maintenance"
    assert a.vehicles["SC1"].fuel_level==70
    assert a.astronauts["A1"].is_available()
    a.finish_vehicle_maintenance("SC1")
    print("PASS: duplicate launch blocked, abort, crew release, fuel, reload and recovery")
