"""OrbitOps — satellite management (Week 3, Phase 3.2)."""
from pathlib import Path
import sys
from typing import Callable

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from models.satellite import Satellite
from models.space_vehicle import SpaceVehicle
from services.file_manager import FileManager
from services.mission_control import MissionControl

STATE_FILE = "orbitops.json"
STYLE_PATH = PROJECT_ROOT / "assets" / "style.css"
NOTICE_KEY = "satellite_saved_notice"


def load_control(manager: FileManager) -> MissionControl:
    if not manager.file_exists(STATE_FILE):
        return MissionControl()
    return manager.load_state(STATE_FILE)


def commit_change(manager: FileManager, operation: Callable[[MissionControl], str]) -> str:
    control = load_control(manager)
    result = operation(control)
    manager.save_state(control, STATE_FILE)
    return result


def get_satellites(control):
    return sorted(
        (v for v in control.vehicles.values() if isinstance(v, Satellite)),
        key=lambda v: v.vehicle_id,
    )


def register_satellite(control, vehicle_id, name, satellite_type, altitude, fuel):
    return control.register_vehicle(
        Satellite(vehicle_id, name, satellite_type, altitude, fuel)
    )


def satellite_action(control, vehicle_id, action, strength=None):
    vehicle = control.get_vehicle(vehicle_id)
    if not isinstance(vehicle, Satellite):
        raise ValueError("Select a valid satellite.")
    if action == "start_maintenance":
        return control.start_vehicle_maintenance(vehicle_id)
    if action == "finish_maintenance":
        return control.finish_vehicle_maintenance(vehicle_id)
    if action == "refuel":
        if vehicle.status not in ("Available", "Maintenance"):
            raise ValueError("Only available or maintenance satellites may be refueled.")
        vehicle.refuel()
        return f"{vehicle.name} refueled to 100%."
    if action == "signal":
        vehicle.update_signal(strength)
        return f"Simulated signal updated to {strength:g}%."
    raise ValueError("Invalid satellite operation.")


def apply_action(commit, operation):
    try:
        message = commit(operation)
    except (ValueError, OSError, TypeError, KeyError) as exc:
        st.error(f"Change not saved: {exc}")
        return
    st.session_state[NOTICE_KEY] = message
    st.rerun()


def render_registration(commit):
    with st.container(border=True):
        st.subheader("Register satellite")
        st.caption("Add a satellite to the simulation registry. Orbit altitude is measured in kilometers.")
        with st.form("satellite_registration"):
            left, right = st.columns(2)
            with left:
                vehicle_id = st.text_input("Vehicle ID", placeholder="SAT001")
                satellite_type = st.selectbox("Satellite type", Satellite.VALID_TYPES)
            with right:
                name = st.text_input("Satellite name", placeholder="Orbiter-1")
                altitude = st.number_input("Orbit altitude (km)", min_value=0.01,
                                           value=550.0, step=10.0, format="%.2f")
            fuel = st.number_input("Initial fuel (%)", min_value=0.0, max_value=100.0,
                                   value=100.0, step=5.0)
            submitted = st.form_submit_button("Register satellite", type="primary")
        if submitted:
            apply_action(commit, lambda c: register_satellite(
                c, vehicle_id, name, satellite_type, float(altitude), float(fuel)
            ))


def filter_satellites(fleet, query="", status="All", satellite_type="All"):
    query = query.strip().casefold()
    return [
        sat for sat in fleet
        if (status == "All" or sat.status == status)
        and (satellite_type == "All" or sat.satellite_type == satellite_type)
        and (not query or query in sat.vehicle_id.casefold()
             or query in sat.name.casefold())
    ]


def render_registry(fleet):
    st.subheader("Satellite registry")
    if not fleet:
        st.info("No satellites registered. Add a satellite using the form above.")
        return
    left, middle, right = st.columns([2, 1.1, 1.3])
    with left:
        query = st.text_input("Search satellites", placeholder="ID or name", key="sat_search")
    with middle:
        status = st.selectbox("Status", ["All", *SpaceVehicle.VALID_STATUSES], key="sat_status")
    with right:
        satellite_type = st.selectbox("Type", ["All", *Satellite.VALID_TYPES], key="sat_type")
    selected = filter_satellites(fleet, query, status, satellite_type)
    if not selected:
        st.info("No satellites match these filters.")
        return
    rows = [{
        "Vehicle ID": s.vehicle_id, "Satellite": s.name,
        "Type": s.satellite_type, "Altitude (km)": float(s.orbit_altitude),
        "Status": s.status, "Fuel (%)": float(s.fuel_level),
        "Signal (%)": float(s.signal_strength),
    } for s in selected]
    st.caption(f"{len(rows)} of {len(fleet)} satellites")
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True, row_height=42,
                 column_config={
                     "Altitude (km)": st.column_config.NumberColumn("Altitude (km)", format="%.2f"),
                     "Fuel (%)": st.column_config.ProgressColumn("Fuel (%)", min_value=0, max_value=100, format="%.1f%%"),
                     "Signal (%)": st.column_config.ProgressColumn("Signal (%)", min_value=0, max_value=100, format="%.1f%%"),
                 })


def render_operations(fleet, commit):
    if not fleet:
        return
    with st.container(border=True):
        st.subheader("Satellite operations")
        by_id = {sat.vehicle_id: sat for sat in fleet}
        selected_id = st.selectbox("Select satellite", list(by_id),
                                   format_func=lambda key: f"{by_id[key].name} · {key}",
                                   key="sat_operations_vehicle")
        sat = by_id[selected_id]
        a, b, c, d = st.columns(4)
        a.metric("Status", sat.status, border=True)
        b.metric("Altitude", f"{sat.orbit_altitude:,.1f} km", border=True)
        c.metric("Fuel", f"{sat.fuel_level:g}%", border=True)
        d.metric("Signal", f"{sat.signal_strength:g}%" if sat.status == "Active" else "Offline", border=True)
        st.write("Satellite type:", sat.satellite_type)
        st.progress(float(sat.fuel_level) / 100, text="Fuel level")
        if sat.fuel_level < 20:
            st.warning("Fuel below the simulation's 20% satellite deployment threshold.")
        if sat.status == "Active":
            st.progress(float(sat.signal_strength) / 100, text="Simulated signal strength")
            with st.form(f"signal_update_{selected_id}"):
                strength = st.slider("Set simulated signal (%)", min_value=0.0, max_value=100.0,
                                     value=float(sat.signal_strength), step=1.0)
                signal_submit = st.form_submit_button("Update simulated signal")
            if signal_submit:
                apply_action(commit, lambda c: satellite_action(c, selected_id, "signal", float(strength)))
        else:
            st.caption("Signal is offline until the satellite is deployed through Mission Control.")

        start, finish, fuel = st.columns(3)
        with start:
            start_clicked = st.button("Start maintenance", key="sat_start",
                                      disabled=sat.status not in ("Available", "Completed"), width="stretch")
        with finish:
            finish_clicked = st.button("Finish maintenance", key="sat_finish",
                                       disabled=sat.status != "Maintenance", width="stretch")
        with fuel:
            fuel_clicked = st.button("Refuel to 100%", key="sat_refuel",
                                     disabled=sat.status not in ("Available", "Maintenance") or sat.fuel_level >= 100,
                                     width="stretch")
        if start_clicked:
            apply_action(commit, lambda c: satellite_action(c, selected_id, "start_maintenance"))
        elif finish_clicked:
            apply_action(commit, lambda c: satellite_action(c, selected_id, "finish_maintenance"))
        elif fuel_clicked:
            apply_action(commit, lambda c: satellite_action(c, selected_id, "refuel"))
        st.caption("Deployment and mission assignment are handled by Mission Control.")


def render_satellites(control: MissionControl, commit: Callable[[Callable[[MissionControl], str]], str]):
    if STYLE_PATH.is_file():
        st.html("<style>" + STYLE_PATH.read_text(encoding="utf-8") + "</style>")
    st.html("""
    <div class="oo-console-header scene-4">
      <div>
        
        <h1 class="oo-topbar-title">Satellites</h1>
        <p class="oo-topbar-subtitle">Registry, orbital altitude and simulated signal</p>
      </div>
    </div>""")
    notice = st.session_state.pop(NOTICE_KEY, None)
    if notice:
        st.success(notice)
    fleet = get_satellites(control)
    metrics = [
        ("Total satellites", len(fleet)),
        ("Available", sum(s.status == "Available" for s in fleet)),
        ("Active", sum(s.status == "Active" for s in fleet)),
        ("Maintenance", sum(s.status == "Maintenance" for s in fleet)),
    ]
    for col, (label, value) in zip(st.columns(4), metrics):
        col.metric(label, value, border=True)
    choices = ['Satellite registry', 'Register satellite', 'Operations']
    view = st.segmented_control("Workspace section", choices, default=choices[0], label_visibility="collapsed", key="04_section") or choices[0]
    if view == 'Satellite registry':
        render_registry(fleet)
    elif view == 'Register satellite':
        render_registration(commit)
    elif view == 'Operations':
        render_operations(fleet, commit)


if __name__ == "__main__":
    st.set_page_config(page_title="OrbitOps — Satellites", layout="wide")
    try:
        manager = FileManager()
        registry = load_control(manager)
    except (ValueError, OSError, TypeError, KeyError) as exc:
        st.error(f"Could not load operational state: {exc}")
        st.info("Existing records have not been overwritten. Resolve the JSON error before continuing.")
        st.stop()
    render_satellites(registry, lambda operation: commit_change(manager, operation))
