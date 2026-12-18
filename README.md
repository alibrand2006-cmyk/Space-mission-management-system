# OrbitOps
A single-user Streamlit mission simulator for the OOP lab. Positions, resource consumption and emergency drills are educational models. The historical launch archive is separate from the operational registry.

## Windows setup
Extract the full project into a new folder. Open PowerShell in the folder containing app.py. With Python 3.12 installed, run these commands once.

```powershell
py -3.12 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

Double-click Start_OrbitOps.bat. Keep the window minimized while using the app. If the browser does not open, visit http://127.0.0.1:8527 while the launcher is running. Stop it with Ctrl+C. For a desktop shortcut, right-click the batch file and choose Send to > Desktop (create shortcut).

An existing environment can also run the project with `python -m streamlit run app.py` from the project root. The app needs the local assets, static and .streamlit folders.

## Mission walkthrough
Register a vehicle and crew. Plan a mission and assign compatible resources under Missions. Run the pre-launch checks and countdown in Launch control. Clear automatic completion before launch to explore the active flight. Select the vehicle in Overview or 3D space view.

Run 60 min advances one simulated minute per second. A run is calculated from time stamps when viewed, including time spent away. Hold freezes the clock. Save power slows battery consumption. Emergency drills affect only the model. The registry stores the actual launch charge separately.

At 20% or below the battery warning appears. At zero the model stops and a flight hold is saved on the next telemetry read or completion check. The mission stays Active with its assignments reserved. Use Reset model to reset all simulated reserves, time and chart history, then Resume mission. For simulated link loss, restore the link first. Abort cancels the mission and sends the vehicle to maintenance.

## Design and files
- app.py routes eight pages. models/ defines the abstract SpaceVehicle and its Spacecraft and Satellite implementations, plus Mission and Astronaut.
- services/mission_control.py coordinates validated lifecycle changes. services/file_manager.py serializes and restores objects using JSON and replaces saved files atomically.
- orbitops_resources.py models power, fuel and crew oxygen. orbitops_tracker.py and orbitops_flight.py connect the browser views to Streamlit.
- Back up data/orbitops.json, data/flight_controls.json and data/flight_events.jsonl together before replacing files. The full archive includes a personal snapshot. Keep it private. Avoid simultaneous writers. Public hosting needs separate storage and access controls.
- Historical data credits are in data/reference/SOURCES.md.

## Verification
Run from the root with the project environment active.

```powershell
python -m unittest discover -s tests
python verify_phase4.py
```

## Verify registry updates

From the project root, use the same Python environment as the app.

```shell
python -m unittest discover -s tests
python verify_phase4.py
```

The registry integration tests use temporary folders. They check concurrent
registrations, duplicate launch rejection, fuel after reload and crew release.
The app serializes registry changes within one Python process. Run only one
server per data folder. Separate processes do not share this lock.

If a registry fails validation, keep a backup before editing it. Check for
duplicate fields and non-finite numbers. Restore a known good copy if needed.
