"""OrbitOps — spacecraft management (Week 3, Phase 3.2).

The interface uses the existing OOP models and FileManager. Operational
records belong to the simulator, not the historical Kaggle dataset.
"""
from pathlib import Path
import sys
from typing import Callable

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from models.spacecraft import Spacecraft
from models.space_vehicle import SpaceVehicle
from services.file_manager import FileManager
from services.mission_control import MissionControl

STATE_FILE = "orbitops.json"
STYLE_PATH = PROJECT_ROOT / "assets" / "style.css"
NOTICE_KEY = "spacecraft_saved_notice"
LOW_FUEL_THRESHOLD = 30


def load_control(manager: FileManager) -> MissionControl:
    """Never silently replace malformed or inconsistent saved state."""
    if not manager.file_exists(STATE_FILE):
        return MissionControl()
    return manager.load_state(STATE_FILE)


def commit_change(
    manager: FileManager, operation: Callable[[MissionControl], str]
) -> str:
    """Load the latest state, perform one action, then persist it atomically.

    The UI doesn't mutate its displayed registry directly. If validation or
    saving fails, the error is shown and no successful change is announced.
    """
    control = load_control(manager)
    message = operation(control)
    manager.save_state(control, STATE_FILE)
    return message


def get_spacecraft(control: MissionControl) -> list[Spacecraft]:
    """Select only Spacecraft objects, never satellites."""
    return sorted(
        (v for v in control.vehicles.values() if isinstance(v, Spacecraft)),
        key=lambda v: v.vehicle_id,
    )


def register_spacecraft(control, vehicle_id, name, capacity, fuel):
    return control.register_vehicle(
        Spacecraft(vehicle_id, name, int(capacity), float(fuel))
    )


def spacecraft_action(control, vehicle_id, action):
    vehicle = control.get_vehicle(vehicle_id)
    if not isinstance(vehicle, Spacecraft):
        raise ValueError("Select a valid spacecraft.")

    if action == "start_maintenance":
        return control.start_vehicle_maintenance(vehicle_id)
    if action == "finish_maintenance":
        return control.finish_vehicle_maintenance(vehicle_id)
    if action == "refuel":
        if vehicle.status not in ("Available", "Maintenance"):
            raise ValueError("Only available or maintenance spacecraft may be refueled.")
        vehicle.refuel()
        return f"{vehicle.name} refueled to 100%."
    raise ValueError("Invalid spacecraft action.")


def apply_action(commit, operation):
    try:
        message = commit(operation)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        st.error(f"Change not saved: {exc}")
        return
    st.session_state[NOTICE_KEY] = message
    st.rerun()


def render_registration(commit):
    with st.container(border=True):
        st.subheader("Register spacecraft")
        st.caption("Register a simulated spacecraft in the operational fleet.")
        with st.form("spacecraft_registration", clear_on_submit=False):
            col1, col2 = st.columns(2)
            with col1:
                vehicle_id = st.text_input("Vehicle ID", placeholder="SC001")
            with col2:
                name = st.text_input("Spacecraft name", placeholder="Orion")
            col3, col4 = st.columns(2)
            with col3:
                capacity = st.number_input("Crew capacity", min_value=1, value=4, step=1)
            with col4:
                fuel = st.number_input(
                    "Initial fuel (%)", min_value=0.0, max_value=100.0,
                    value=100.0, step=5.0,
                )
            submitted = st.form_submit_button("Register spacecraft", type="primary")
        if submitted:
            apply_action(commit, lambda c: register_spacecraft(
                c, vehicle_id, name, capacity, fuel
            ))


def render_registry(fleet):
    st.subheader("Fleet registry")
    if not fleet:
        st.info("No spacecraft registered. Add your first spacecraft using the form above.")
        return

    search_col, status_col = st.columns([2, 1])
    with search_col:
        query = st.text_input(
            "Search fleet", placeholder="Search by ID or name", key="sc_search"
        ).strip().casefold()
    with status_col:
        status_filter = st.selectbox(
            "Status", ["All", *SpaceVehicle.VALID_STATUSES], key="sc_filter"
        )

    filtered = [
        vehicle for vehicle in fleet
        if (status_filter == "All" or vehicle.status == status_filter)
        and (not query or query in vehicle.vehicle_id.casefold()
             or query in vehicle.name.casefold())
    ]
    if not filtered:
        st.info("No spacecraft match the selected filters.")
        return

    rows = [
        {
            "Vehicle ID": v.vehicle_id,
            "Spacecraft": v.name,
            "Status": v.status,
            "Fuel (%)": float(v.fuel_level),
            "Crew": len(v.crew_members),
            "Capacity": v.crew_capacity,
        }
        for v in filtered
    ]
    st.caption(f"{len(rows)} of {len(fleet)} spacecraft")
    st.dataframe(
        pd.DataFrame(rows), hide_index=True, width="stretch", row_height=42,
        column_config={
            "Fuel (%)": st.column_config.ProgressColumn(
                "Fuel (%)", min_value=0, max_value=100, format="%.1f%%"
            ),
        },
    )


def render_operations(fleet, commit):
    if not fleet:
        return
    with st.container(border=True):
        st.subheader("Spacecraft operations")
        by_id = {v.vehicle_id: v for v in fleet}
        selected_id = st.selectbox(
            "Select spacecraft", list(by_id),
            format_func=lambda key: f"{by_id[key].name} · {key}",
            key="sc_operations_vehicle",
        )
        vehicle = by_id[selected_id]
        a, b, c = st.columns(3)
        a.metric("Status", vehicle.status, border=True)
        b.metric("Fuel", f"{vehicle.fuel_level:g}%", border=True)
        c.metric("Crew occupancy", f"{len(vehicle.crew_members)}/{vehicle.crew_capacity}", border=True)
        st.progress(float(vehicle.fuel_level) / 100, text="Fuel level")
        if vehicle.fuel_level < LOW_FUEL_THRESHOLD:
            st.warning("Fuel below the simulation's 30% spacecraft launch threshold.")
        if vehicle.crew_members:
            st.write("Assigned crew IDs: " + ", ".join(vehicle.crew_members))

        start, finish, fuel = st.columns(3)
        with start:
            start_clicked = st.button(
                "Start maintenance", key="sc_start_maintenance",
                disabled=vehicle.status not in ("Available", "Completed"),
                width="stretch",
            )
        with finish:
            finish_clicked = st.button(
                "Finish maintenance", key="sc_finish_maintenance",
                disabled=vehicle.status != "Maintenance", width="stretch",
            )
        with fuel:
            refuel_clicked = st.button(
                "Refuel to 100%", key="sc_refuel",
                disabled=(vehicle.status not in ("Available", "Maintenance")
                          or vehicle.fuel_level >= 100),
                width="stretch",
            )
        if start_clicked:
            apply_action(commit, lambda c: spacecraft_action(c, selected_id, "start_maintenance"))
        elif finish_clicked:
            apply_action(commit, lambda c: spacecraft_action(c, selected_id, "finish_maintenance"))
        elif refuel_clicked:
            apply_action(commit, lambda c: spacecraft_action(c, selected_id, "refuel"))
        st.caption("Mission assignment and launch are handled by Mission Control, not this page.")


def render_spacecraft(
    control: MissionControl, commit: Callable[[Callable[[MissionControl], str]], str]
):
    """Reusable page renderer; commit persists actions via the application store."""
    if STYLE_PATH.is_file():
        st.html("<style>" + STYLE_PATH.read_text(encoding="utf-8") + "</style>")

    st.html("""
    <div class="oo-console-header scene-2">
        <div>
            
            <h1 class="oo-topbar-title">Spacecraft</h1>
            <p class="oo-topbar-subtitle">Fleet inventory, fuel and maintenance</p>
        </div>
    </div>
    """)
    message = st.session_state.pop(NOTICE_KEY, None)
    if message:
        st.success(message)

    fleet = get_spacecraft(control)
    metrics = [
        ("Total spacecraft", len(fleet)),
        ("Available", sum(v.status == "Available" for v in fleet)),
        ("On mission", sum(v.status == "Active" for v in fleet)),
        ("Maintenance", sum(v.status == "Maintenance" for v in fleet)),
    ]
    for column, (label, value) in zip(st.columns(4), metrics):
        column.metric(label, value, border=True)

    choices = ['Fleet registry', 'Register spacecraft', 'Operations']
    view = st.segmented_control("Workspace section", choices, default=choices[0], label_visibility="collapsed", key="02_section") or choices[0]
    if view == 'Fleet registry':
        render_registry(fleet)
    elif view == 'Register spacecraft':
        render_registration(commit)
    elif view == 'Operations':
        render_operations(fleet, commit)


if __name__ == "__main__":
    st.set_page_config(page_title="OrbitOps — Spacecraft", layout="wide")
    try:
        manager = FileManager()
        registry = load_control(manager)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        st.error(f"Could not load the operational state: {exc}")
        st.info("Existing records have not been overwritten. Resolve the JSON error before continuing.")
        st.stop()
    render_spacecraft(registry, lambda operation: commit_change(manager, operation))
