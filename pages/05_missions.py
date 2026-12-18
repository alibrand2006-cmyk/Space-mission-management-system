"""OrbitOps — Mission planning and resource assignment."""
from datetime import date
from pathlib import Path
import sys
from typing import Callable

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from models.mission import Mission
from models.spacecraft import Spacecraft
from models.satellite import Satellite
from services.file_manager import FileManager
from services.mission_control import MissionControl

STATE_FILE = "orbitops.json"
STYLE_PATH = ROOT / "assets" / "style.css"
NOTICE_KEY = "mission_saved_notice"
STATUSES = ("Planned", "Active", "Completed", "Cancelled")


def load_control(manager):
    if not manager.file_exists(STATE_FILE):
        return MissionControl()
    return manager.load_state(STATE_FILE)


def commit_change(manager, operation):
    control = load_control(manager)
    result = operation(control)
    manager.save_state(control, STATE_FILE)
    return result


def register_mission(control, mission_id, name, destination, objective, launch_date, mission_type):
    return control.register_mission(
        Mission(mission_id, name, destination, objective, launch_date, mission_type)
    )


def assign_vehicle(control, mission_id, vehicle_id):
    return control.assign_vehicle_to_mission(mission_id, vehicle_id)


def assign_crew(control, mission_id, astronaut_ids):
    """Commit the entire selection only if every assignment succeeds."""
    if not astronaut_ids:
        raise ValueError("Select at least one astronaut.")
    for astronaut_id in astronaut_ids:
        control.assign_astronaut_to_mission(mission_id, astronaut_id)
    return f"{len(astronaut_ids)} crew member(s) assigned."


def eligible_vehicles(control, mission):
    if mission.status != "Planned" or mission.vehicle_id is not None:
        return []
    expected = Spacecraft if mission.mission_type == "Crewed" else Satellite
    reserved = {
        m.vehicle_id for m in control.missions.values()
        if m.status in ("Planned", "Active") and m.vehicle_id is not None
    }
    return sorted([
        v for v in control.vehicles.values()
        if isinstance(v, expected) and v.status == "Available"
        and v.vehicle_id not in reserved
        and (not isinstance(v, Spacecraft) or not v.crew_members)
    ], key=lambda v: v.vehicle_id)


def filter_missions(missions, query="", status="All", mission_type="All"):
    query = query.strip().casefold()
    return [
        m for m in missions
        if (status == "All" or m.status == status)
        and (mission_type == "All" or m.mission_type == mission_type)
        and (not query or any(query in str(v).casefold() for v in (
            m.mission_id, m.name, m.destination, m.objective, m.vehicle_id or ""
        )))
    ]


def apply_action(commit, operation):
    try:
        notice = commit(operation)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        st.error(f"Change not saved: {exc}")
        return
    st.session_state[NOTICE_KEY] = notice
    st.rerun()


def render_registration(commit):
    with st.container(border=True):
        st.subheader("Create mission")
        with st.form("mission_creation"):
            left, right = st.columns(2)
            with left:
                mission_id = st.text_input("Mission ID", placeholder="M001")
                destination = st.text_input("Destination", placeholder="Earth orbit")
                mission_type = st.selectbox("Mission type", Mission.VALID_TYPES)
            with right:
                name = st.text_input("Mission name", placeholder="Orion Research")
                launch_date = st.date_input("Planned launch date", value=date.today())
            objective = st.text_area("Mission objective", placeholder="Describe the simulated mission objective")
            submitted = st.form_submit_button("Create mission", type="primary")
        if submitted:
            if launch_date is None:
                st.error("Select a launch date.")
                return
            apply_action(commit, lambda c: register_mission(
                c, mission_id, name, destination, objective, launch_date.isoformat(), mission_type
            ))


def render_registry(missions):
    st.subheader("Mission registry")
    if not missions:
        st.info("No missions registered. Create your first mission above.")
        return
    a, b, c = st.columns([2, 1, 1.3])
    with a:
        query = st.text_input("Search missions", placeholder="Name, ID, destination", key="mission_search")
    with b:
        status = st.selectbox("Status", ["All", *STATUSES], key="mission_filter")
    with c:
        mission_type = st.selectbox("Type", ["All", *Mission.VALID_TYPES], key="mission_type_filter")
    result = filter_missions(missions, query, status, mission_type)
    if not result:
        st.info("No missions match the active filters.")
        return
    rows = [{
        "Mission ID": m.mission_id, "Mission": m.name, "Type": m.mission_type,
        "Destination": m.destination, "Launch date": m.launch_date, "Status": m.status,
        "Vehicle ID": m.vehicle_id or "Unassigned", "Crew": len(m.crew_members),
    } for m in result]
    st.caption(f"{len(rows)} of {len(missions)} missions")
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True, row_height=42)
    st.download_button(
        "Download filtered missions (CSV)",
        data=FileManager.mission_report_bytes(result),
        file_name="orbitops_missions.csv", mime="text/csv", on_click="ignore",
        help="Includes objectives and crew IDs for the missions shown above.",
    )


def render_resources(control, mission, commit):
    if mission.status != "Planned":
        st.info("Resource assignment is available only for planned missions.")
        return

    mission_id = mission.mission_id
    vehicle = control.vehicles.get(mission.vehicle_id)
    if vehicle is None:
        st.markdown("**Assign vehicle**")
        expected_label = "spacecraft" if mission.mission_type == "Crewed" else "satellite"
        eligible = eligible_vehicles(control, mission)
        if not eligible:
            st.warning(f"No available {expected_label} found. Register or release a compatible vehicle first.")
            return
        by_id = {v.vehicle_id: v for v in eligible}
        chosen = st.selectbox(
            f"Available {expected_label}", list(by_id),
            format_func=lambda k: f"{by_id[k].name} · {k} · {by_id[k].fuel_level:g}% fuel",
            key=f"mission_vehicle_{mission_id}",
        )
        if st.button("Assign vehicle", key=f"assign_vehicle_{mission_id}", type="primary"):
            apply_action(commit, lambda c: assign_vehicle(c, mission_id, chosen))
        return

    st.success(f"Vehicle assigned: {vehicle.name} ({vehicle.vehicle_id})")
    if mission.mission_type != "Crewed":
        st.caption("This mission does not use astronauts in the OrbitOps backend.")
        return
    if not isinstance(vehicle, Spacecraft):
        st.error("Inconsistent assigned spacecraft. Check the saved mission records.")
        return
    st.markdown("**Assign crew**")
    remaining = vehicle.crew_capacity - len(mission.crew_members)
    st.caption(f"Crew occupancy: {len(mission.crew_members)}/{vehicle.crew_capacity}")
    available = {a.astronaut_id: a for a in control.astronauts.values() if a.is_available()}
    if remaining > 0 and available:
        chosen = st.multiselect(
            "Available astronauts", sorted(available),
            format_func=lambda k: f"{available[k].name} · {k} · {available[k].specialization}",
            max_selections=remaining, key=f"mission_crew_{mission_id}",
        )
        if st.button("Assign selected crew", type="primary", disabled=not chosen,
                     key=f"assign_crew_{mission_id}"):
            apply_action(commit, lambda c: assign_crew(c, mission_id, chosen))
    elif remaining <= 0:
        st.info("Spacecraft crew capacity reached.")
    else:
        st.info("No available astronauts. Register a crew member first.")

    if mission.crew_members:
        st.markdown("**Remove assigned crew**")
        crew = control.astronauts
        remove_id = st.selectbox(
            "Crew member", mission.crew_members,
            format_func=lambda k: f"{crew[k].name} · {k}" if k in crew else k,
            key=f"mission_remove_crew_{mission_id}",
        )
        if st.button("Remove crew member", key=f"remove_crew_{mission_id}"):
            apply_action(commit, lambda c: c.remove_astronaut_from_mission(mission_id, remove_id))


def render_details(control, missions, commit):
    if not missions:
        return
    with st.container(border=True):
        st.subheader("Mission details and resource assignment")
        by_id = {m.mission_id: m for m in missions}
        chosen = st.selectbox("Select mission", list(by_id),
                              format_func=lambda k: f"{by_id[k].name} · {k}",
                              key="mission_details")
        mission = by_id[chosen]
        a, b, c = st.columns(3)
        a.metric("Status", mission.status, border=True)
        b.metric("Vehicle", mission.vehicle_id or "Unassigned", border=True)
        c.metric("Crew members", len(mission.crew_members), border=True)
        st.write("Destination:", mission.destination)
        st.write("Type:", mission.mission_type)
        st.write("Planned launch date:", mission.launch_date)
        st.write("Objective:", mission.objective)
        if mission.crew_members:
            crew = control.astronauts
            st.write("Crew:", ", ".join(crew[k].name if k in crew else k for k in mission.crew_members))
        render_resources(control, mission, commit)
        st.caption("Launch, completion and cancellation are handled in Launch Control.")


def render_missions(control: MissionControl, commit: Callable[[Callable[[MissionControl], str]], str]):
    if STYLE_PATH.is_file():
        st.html("<style>" + STYLE_PATH.read_text(encoding="utf-8") + "</style>")
    st.html("""
    <div class="oo-console-header scene-5">
      <div>
        
        <h1 class="oo-topbar-title">Missions</h1>
        <p class="oo-topbar-subtitle">Mission planning, vehicle allocation and crew assignments</p>
      </div>
    </div>""")
    notice = st.session_state.pop(NOTICE_KEY, None)
    if notice:
        st.success(notice)
    missions = sorted(control.missions.values(), key=lambda m: m.mission_id)
    summary = control.get_summary()
    metrics = [("Total missions", summary["total_missions"]),
               ("Planned", summary["planned_missions"]),
               ("Active", summary["active_missions"]),
               ("Completed", summary["completed_missions"]),
               ("Cancelled", summary["cancelled_missions"])]
    for col, (label, value) in zip(st.columns(5), metrics):
        col.metric(label, value, border=True)
    choices = ['Mission registry', 'Plan mission', 'Assignments']
    view = st.segmented_control("Workspace section", choices, default=choices[0], label_visibility="collapsed", key="05_section") or choices[0]
    if view == 'Mission registry':
        render_registry(missions)
    elif view == 'Plan mission':
        render_registration(commit)
    elif view == 'Assignments':
        render_details(control, missions, commit)


if __name__ == "__main__":
    st.set_page_config(page_title="OrbitOps — Missions", layout="wide")
    try:
        manager = FileManager()
        control = load_control(manager)
    except (ValueError, OSError, TypeError, KeyError) as exc:
        st.error(f"Could not load operational state: {exc}")
        st.info("Existing records have not been overwritten.")
        st.stop()
    render_missions(control, lambda operation: commit_change(manager, operation))
