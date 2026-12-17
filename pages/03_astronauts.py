"""OrbitOps — astronaut management (Week 3, Phase 3.2)."""
from pathlib import Path
import sys
from typing import Callable

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from models.astronaut import Astronaut
from services.file_manager import FileManager
from services.mission_control import MissionControl

STATE_FILE = "orbitops.json"
STYLE_PATH = PROJECT_ROOT / "assets" / "style.css"
NOTICE_KEY = "astronaut_saved_notice"


def load_control(manager: FileManager) -> MissionControl:
    """Read saved state without replacing damaged records."""
    if not manager.file_exists(STATE_FILE):
        return MissionControl()
    return manager.load_state(STATE_FILE)


def commit_change(manager: FileManager, operation: Callable[[MissionControl], str]) -> str:
    """Reload the registry, apply an operation and atomically save valid state."""
    control = load_control(manager)
    message = operation(control)
    manager.save_state(control, STATE_FILE)
    return message


def register_astronaut(control, astronaut_id, name, age, specialization, experience):
    """Use the actual Astronaut constructor and registration validation."""
    astronaut = Astronaut(astronaut_id, name, age, specialization, experience)
    return control.register_astronaut(astronaut)


def get_astronauts(control: MissionControl) -> list[Astronaut]:
    return sorted(control.astronauts.values(), key=lambda person: person.astronaut_id)


def filter_astronauts(crew, query="", status="All", specialization=None):
    query = query.strip().casefold()
    return [
        person for person in crew
        if (status == "All" or person.status == status)
        and (not specialization or person.specialization in specialization)
        and (not query or any(query in str(value).casefold() for value in (
            person.astronaut_id, person.name, person.specialization,
            person.assigned_mission or "",
        )))
    ]


def render_registration(commit):
    with st.container(border=True):
        st.subheader("Register astronaut")
        st.caption("Add a crew member to the OrbitOps simulation registry.")
        with st.form("astronaut_registration", clear_on_submit=False):
            left, right = st.columns(2)
            with left:
                astronaut_id = st.text_input("Astronaut ID", placeholder="A001")
                age = st.number_input("Age", min_value=18, max_value=70, value=32, step=1)
            with right:
                name = st.text_input("Full name", placeholder="Alex Morgan")
                experience = st.number_input(
                    "Experience (years)", min_value=0, max_value=52, value=5, step=1,
                    help="Experience cannot exceed age minus 18.",
                )
            specialization = st.text_input(
                "Specialization", placeholder="Mission Pilot",
            )
            submitted = st.form_submit_button("Register astronaut", type="primary")
        if submitted:
            try:
                message = commit(lambda c: register_astronaut(
                    c, astronaut_id, name, int(age), specialization, int(experience)
                ))
            except (ValueError, OSError, KeyError, TypeError) as exc:
                st.error(f"Registration not saved: {exc}")
                return
            st.session_state[NOTICE_KEY] = message
            st.rerun()


def render_registry(crew):
    st.subheader("Crew registry")
    if not crew:
        st.info("No astronauts registered. Add the first crew member using the form above.")
        return

    left, middle, right = st.columns([2, 1, 1.4])
    with left:
        query = st.text_input(
            "Search crew", placeholder="Name, ID, specialization or mission",
            key="astronaut_search",
        )
    with middle:
        status = st.selectbox("Availability", ["All", "Available", "Assigned"], key="astronaut_status")
    with right:
        specialization = st.multiselect(
            "Specialization", sorted({a.specialization for a in crew}),
            placeholder="All specializations", key="astronaut_specialization",
        )

    filtered = filter_astronauts(crew, query, status, specialization)
    if not filtered:
        st.info("No crew members match the current filters.")
        return

    rows = [{
        "Astronaut ID": a.astronaut_id,
        "Name": a.name,
        "Age": a.age,
        "Specialization": a.specialization,
        "Experience (years)": a.experience,
        "Availability": a.status,
        "Mission ID": a.assigned_mission or "—",
    } for a in filtered]
    st.caption(f"{len(rows)} of {len(crew)} astronauts")
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", row_height=42)


def render_profile(crew, control):
    if not crew:
        return
    with st.container(border=True):
        st.subheader("Crew member details")
        by_id = {a.astronaut_id: a for a in crew}
        chosen_id = st.selectbox(
            "Select astronaut",
            list(by_id),
            format_func=lambda key: f"{by_id[key].name} · {key}",
            key="astronaut_profile",
        )
        person = by_id[chosen_id]
        st.markdown(f"**{person.name}**")
        a, b, c = st.columns(3)
        a.metric("Availability", person.status, border=True)
        b.metric("Age", person.age, border=True)
        c.metric("Experience", f"{person.experience} years", border=True)
        st.write("Specialization:", person.specialization)
        if person.assigned_mission:
            mission = control.missions.get(person.assigned_mission)
            if mission is None:
                st.warning(f"Assigned mission: {person.assigned_mission} (record not found)")
            else:
                st.write("Assigned mission:", mission.name)
                st.caption(f"Mission ID: {mission.mission_id} · Status: {mission.status}")
        else:
            st.success("Available for assignment.")
        st.caption("Crew assignment and release are managed through Mission Control to keep mission and spacecraft records consistent.")


def render_astronauts(control: MissionControl, commit: Callable[[Callable[[MissionControl], str]], str]):
    """Reusable renderer for later integration into the main Streamlit application."""
    if STYLE_PATH.is_file():
        st.html("<style>" + STYLE_PATH.read_text(encoding="utf-8") + "</style>")

    st.html("""
    <div class="oo-console-header scene-3">
      <div>
        
        <h1 class="oo-topbar-title">Astronauts</h1>
        <p class="oo-topbar-subtitle">Crew roster, specialization and availability</p>
      </div>
    </div>""")
    message = st.session_state.pop(NOTICE_KEY, None)
    if message:
        st.success(message)

    crew = get_astronauts(control)
    available = sum(a.is_available() for a in crew)
    metrics = [
        ("Total astronauts", len(crew)),
        ("Available", available),
        ("Assigned", len(crew) - available),
        ("Specializations", len({a.specialization.casefold() for a in crew})),
    ]
    for col, (label, value) in zip(st.columns(4), metrics):
        col.metric(label, value, border=True)

    choices = ['Crew roster', 'Register astronaut', 'Crew profiles']
    view = st.segmented_control("Workspace section", choices, default=choices[0], label_visibility="collapsed", key="03_section") or choices[0]
    if view == 'Crew roster':
        render_registry(crew)
    elif view == 'Register astronaut':
        render_registration(commit)
    elif view == 'Crew profiles':
        render_profile(crew, control)


if __name__ == "__main__":
    st.set_page_config(page_title="OrbitOps — Astronauts", layout="wide")
    try:
        manager = FileManager()
        registry = load_control(manager)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        st.error(f"Could not load operational state: {exc}")
        st.info("Existing records have not been overwritten. Resolve the JSON error before continuing.")
        st.stop()
    render_astronauts(registry, lambda operation: commit_change(manager, operation))
