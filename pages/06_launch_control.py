"""OrbitOps — simulated mission launch and lifecycle control."""
from pathlib import Path
import sys
import time
import math
import json
from datetime import datetime, timezone
from typing import Callable

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from models.spacecraft import Spacecraft
from models.satellite import Satellite
from services.file_manager import FileManager
from services.mission_control import MissionControl

STATE_FILE = "orbitops.json"
STYLE_PATH = ROOT / "assets" / "style.css"
NOTICE_KEY = "launch_saved_notice"


import base64
import io
import secrets
from PIL import Image

from orbitops_flight import flight
from orbitops_resources import ResourceRun, panel

@st.cache_data(show_spinner=False,max_entries=8)
def flight_map(path,stamp):
    with Image.open(path) as image:
        image.thumbnail((1024,512),Image.Resampling.LANCZOS)
        buf=io.BytesIO()
        image.convert("RGB").save(buf,"JPEG",quality=85)
        return "data:image/jpeg;base64,"+base64.b64encode(buf.getvalue()).decode()

def surface(name):
    path=ROOT/"assets"/(name+"_texture.jpg")
    return flight_map(str(path),path.stat().st_mtime_ns) if path.exists() else ""

def begin_trip(mid,auto):
    st.session_state.trip=(mid,secrets.token_hex(10),auto)

def journey(m,commit,held=False):
    mid=m.mission_id
    completed=m.status=="Completed"
    dest=m.destination.lower()
    body=next((k for k,terms in [("mars",("mars","martian")),("moon",("moon","lunar")),("earth",("earth","leo","iss"))] if any(t in dest for t in terms)),"other")
    trip=st.session_state.get("trip")
    if trip and trip[0]!=mid:
        st.session_state.pop("trip",None)
        trip=None
    if completed:
        st.success(f"Mission complete · {mid} · {m.destination}")
        if st.button("Replay journey",key="replay_"+mid):
            begin_trip(mid,False)
            st.rerun()
    elif held and not trip:
        return
    elif not trip:
        st.caption("Fly the saved route without a second fuel charge. Arrival completes the mission and releases its crew.")
        if st.button("Fly & complete mission",type="primary",key="fly_"+mid):
            begin_trip(mid,True)
            st.rerun()
    if not trip: return
    auto=trip[2] and not completed
    if st.button("Stop flight playback" + (" · keep mission active" if not completed else ""),key="hold_"+mid):
        st.session_state.pop("trip",None)
        st.rerun()
    result=flight(token=trip[1],target=m.destination,body=body,vehicle=m.vehicle_id,
        mid=mid,earth=surface("earth"),planet=surface(body) if body in ("moon","mars") else "",
        satellite=isinstance(m.mission_type,str) and m.mission_type=="Satellite Deployment",
        locked=held,auto=auto,completed=completed,key="trip_"+trip[1],default=None)
    if result==trip[1] and not held:
        st.session_state.pop("trip",None)
        if auto: apply_action(commit,mid,"complete",signature(m))
        elif not completed:
            st.session_state[NOTICE_KEY]="Destination reached. Confirm completion below when ready."
            st.rerun()
        else: st.rerun()


def load_control(manager):
    if not manager.file_exists(STATE_FILE):
        return MissionControl()
    return manager.load_state(STATE_FILE)


def commit_change(manager, operation):
    control = load_control(manager)
    result = operation(control)
    manager.save_state(control, STATE_FILE)
    return result


def readiness_checks(control, mission):
    """Read-only readiness preview; MissionControl remains the final authority."""
    vehicle = control.vehicles.get(mission.vehicle_id)
    crewed = mission.mission_type == "Crewed"
    expected_type = Spacecraft if crewed else Satellite
    required_fuel = 30 if crewed else 20
    type_ok = isinstance(vehicle, expected_type)
    assigned = vehicle is not None and vehicle.status == "Assigned"
    crew = mission.crew_members
    crew_ok = (
        bool(crew) and isinstance(vehicle, Spacecraft)
        and set(crew) == set(vehicle.crew_members)
        and all(
            aid in control.astronauts
            and control.astronauts[aid].assigned_mission == mission.mission_id
            for aid in crew
        )
    ) if crewed else not crew
    return [
        ("Mission is planned", mission.status == "Planned",
         mission.status),
        ("Compatible vehicle assigned", type_ok,
         vehicle.name if vehicle else "No vehicle assigned"),
        ("Vehicle is reserved for launch", assigned,
         vehicle.status if vehicle else "Unassigned"),
        ("Fuel sufficient", vehicle is not None and vehicle.fuel_level >= required_fuel,
         f"{vehicle.fuel_level:g}% available · {required_fuel}% required" if vehicle
         else f"{required_fuel}% required"),
        ("Crew assignment valid" if crewed else "Uncrewed configuration", crew_ok,
         f"{len(crew)} assigned astronaut(s)" if crewed else "No crew required"),
    ]


def perform_lifecycle_action(control, mission_id, action):
    """Delegate all state transitions to the existing domain service."""
    actions = {
        "launch": control.launch_mission,
        "abort": control.abort_mission,
        "complete": control.complete_mission,
        "cancel": control.cancel_mission,
    }
    if action not in actions:
        raise ValueError("Invalid mission operation.")
    return actions[action](mission_id)


JOURNAL=ROOT/"data"/"flight_events.jsonl"

def signature(m):
    return (m.vehicle_id,tuple(m.crew_members),m.destination,m.launch_date,m.mission_type)

def record(mid,event,m=None,before=None,after=None):
    row={"UTC":datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),"Mission":mid,
         "Event":event,"Vehicle":m.vehicle_id if m else None,
         "Crew":", ".join(m.crew_members) if m else "",
         "Fuel":f"{before:g}% → {after:g}%" if before is not None and after is not None else "—"}
    try:
        JOURNAL.parent.mkdir(parents=True,exist_ok=True)
        with JOURNAL.open("a",encoding="utf-8") as out:
            out.write(json.dumps(row)+"\n")
    except OSError:
        st.session_state.journal_warning="Event log unavailable. Check data folder permissions."

def history(mid):
    st.subheader("Flight events")
    rows=[]
    try:
        if JOURNAL.exists():
            with JOURNAL.open(encoding="utf-8") as stream:
                for line in stream:
                    try: row=json.loads(line)
                    except ValueError: continue
                    if isinstance(row,dict) and row.get("Mission")==mid: rows.append(row)
    except (OSError,UnicodeError):
        st.warning("Cannot read flight events.")
        return
    if rows: st.dataframe(pd.DataFrame(rows[::-1]),hide_index=True,width="stretch")
    else: st.caption("Events appear here from your next launch control action.")

def apply_action(commit,mission_id,action,expected=None):
    from copy import deepcopy
    facts={}
    def execute(c):
        m=c.get_mission(mission_id)
        if expected is not None and signature(m)!=expected:
            raise ValueError("Assignments changed. Restart countdown.")
        v=c.vehicles.get(m.vehicle_id)
        facts.update(m=deepcopy(m),before=v.fuel_level if v else None)
        if action=="complete" and ResourceRun(m,v).mode!="Running":
            raise ValueError("Resume flight before completion.")
        result=perform_lifecycle_action(c,mission_id,action)
        facts["after"]=v.fuel_level if v else None
        return result
    try:
        message=commit(execute)
    except (ValueError,OSError,TypeError,KeyError) as exc:
        record(mission_id,"Blocked: "+str(exc))
        st.session_state.journal_warning="Operation not saved: "+str(exc)
        st.rerun()
    record(mission_id,{"launch":"Liftoff","complete":"Completed","cancel":"Cancelled before flight","abort":"Emergency abort"}[action],**facts)
    st.session_state.pop("trip",None)
    if action=="launch":
        begin_trip(mission_id,st.session_state.pop("auto_trip",False))
    if action=="complete":
        st.session_state.launch_effect=(mission_id,action)
    st.session_state[NOTICE_KEY]=message
    st.rerun()

@st.fragment(run_every=0.5)
def countdown(mid,commit):
    timer=st.session_state.get("flight_timer")
    if not timer or timer[0]!=mid: return
    left=timer[1]-time.monotonic()
    if left < -2:
        st.session_state.pop("flight_timer",None)
        record(mid,"Countdown expired")
        st.rerun()
    if left<=0:
        st.session_state.pop("flight_timer",None)
        apply_action(commit,mid,"launch",timer[2])
        return
    st.subheader(f"T − 00:{min(10,math.ceil(left)):02d}")
    st.progress(max(0.,1-left/10),text="Automatic simulated liftoff at zero")
    if st.button("Stop countdown",key="stop_"+mid,width="stretch"):
        st.session_state.pop("flight_timer",None)
        record(mid,"Countdown stopped")
        st.rerun()


def render_queue(missions):
    import html
    colors={"Planned":"#d8a56b","Active":"#7cd8c3","Completed":"#8ec1de","Cancelled":"#efa09b"}
    events=[]
    for m in sorted(missions,key=lambda x:str(x.launch_date)):
        date,name,mid,status=map(lambda x:html.escape(str(x)),(m.launch_date,m.name,m.mission_id,m.status))
        ink=colors.get(m.status,"#bdcedf")
        events.append(f'<article style="--ink:{ink}"><small>{date}</small><strong>{name}</strong><span>{mid} · {status}</span></article>')
    st.subheader("Planned launch dates")
    st.html('<div class="rail">'+"".join(events)+'</div>')
    with st.container(border=True):
        st.subheader("Mission queue")
        rows = [{
            "Mission ID": m.mission_id,
            "Mission": m.name,
            "Type": m.mission_type,
            "Planned date": m.launch_date,
            "Vehicle": m.vehicle_id or "Unassigned",
            "Status": m.status,
        } for m in missions]
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True, row_height=42)


def render_planned(control, mission, commit):
    st.subheader("Pre-launch checks")
    checks = readiness_checks(control, mission)
    ready = all(passed for _, passed, _ in checks)
    st.dataframe(pd.DataFrame([
        {"Check": name, "Result": "PASS" if passed else "BLOCKED", "Details": details}
        for name, passed, details in checks
    ]), width="stretch", hide_index=True, row_height=42)

    if ready:
        st.success("Ready for simulated launch.")
    else:
        st.warning("Launch blocked. Resolve the checks above in Mission Management or the vehicle registry.")
    st.caption("The planned date is informational in the current backend. Launch is manually triggered in this educational simulator.")

    if st.session_state.get("flight_timer"):
        countdown(mission.mission_id,commit)
        return
    auto=st.checkbox("Complete mission automatically on simulated arrival",value=True,key="auto_"+mission.mission_id)
    launch_col, cancel_col = st.columns(2)
    with launch_col:
        if st.button("Start 10-second countdown", type="primary", disabled=not ready,
                     key=f"launch_{mission.mission_id}", width="stretch"):
            st.session_state.auto_trip=auto
            st.session_state.flight_timer=(mission.mission_id,time.monotonic()+10,signature(mission))
            record(mission.mission_id,"Countdown started",mission)
            st.rerun()
    with cancel_col:
        confirmed = st.checkbox("Confirm cancellation", key=f"cancel_confirm_{mission.mission_id}")
        if st.button("Cancel planned mission", disabled=not confirmed,
                     key=f"cancel_{mission.mission_id}", width="stretch"):
            apply_action(commit, mission.mission_id, "cancel")


class FlightDesk:
    """Persist simulation interlocks separately from the mission registry."""
    filename = "flight_controls.json"

    def __init__(self, mission):
        self.mid = mission.mission_id
        self.manager = FileManager()
        self.rows = self.manager.load_json(self.filename) if self.manager.file_exists(self.filename) else {}
        if not isinstance(self.rows, dict):
            raise ValueError("Invalid flight controls file.")
        self.mode = self.rows.get(self.mid, "Running")
        if self.mode not in ("Running", "Hold", "Link lost"):
            raise ValueError("Unknown flight control state.")

    def command(self, mission, action):
        transitions = {
            ("Running", "Hold mission"): "Hold",
            ("Hold", "Resume mission"): "Running",
            ("Running", "Simulate link loss"): "Link lost",
            ("Hold", "Simulate link loss"): "Link lost",
            ("Link lost", "Restore link"): "Hold",
        }
        current = load_control(self.manager).get_mission(self.mid)
        fresh = FlightDesk(current)
        if current.status != "Active" or signature(current) != signature(mission) or fresh.mode != self.mode:
            raise ValueError("Flight changed. Refresh before retrying.")
        registry = load_control(self.manager)
        ResourceRun(current, registry.get_vehicle(current.vehicle_id)).change_mode(transitions[self.mode, action])
        record(self.mid, action, current)


def render_active(control, mission, commit):
    mid = mission.mission_id
    vehicle = control.get_vehicle(mission.vehicle_id)
    desk = FlightDesk(mission)
    resources = ResourceRun(mission, vehicle)
    if resources.mode != desk.mode:
        st.rerun()
    held = desk.mode != "Running"
    lost = desk.mode == "Link lost"
    sat = isinstance(vehicle, Satellite)
    fuel = vehicle.fuel_level
    signal = 0 if lost else (vehicle.signal_strength if sat else 100)
    st.subheader("Flight console")
    st.caption(f"{mid}   /   {mission.destination}   ·   Simulated telemetry")
    panel(mission,vehicle,record)
    if desk.mode != FlightDesk(mission).mode:
        st.rerun()
    if any(s in mission.destination.lower() for s in ("earth","leo","iss")):
        alt = vehicle.orbit_altitude if sat else 400
        speed = math.sqrt(398600.4418 / (6371 + alt))
        st.caption(f"Earth orbit model   /   {alt:g} km" + ("" if sat else " assumed") +
                   f"   ·   {speed:.2f} km/s   ·   {2*math.pi*(6371+alt)/speed/60:.1f} min per orbit")
    if lost:
        st.error("Signal lost · Flight on hold. Restore the link, then resume.")
    elif held and not resources.depleted:
        st.warning("On hold · Crew and vehicle remain assigned. Resume to continue.")
    elif not held and signal > 30:
        st.success("Communication link established")
    if not lost and signal <= 30:
        st.warning("Weak or missing saved signal. Check satellite operations.")
    if fuel <= 20:
        st.warning("Low fuel · At or below 20% reserve. Review the flight before continuing.")
    left,right = st.columns(2)
    for col,action in [(left,"Resume mission" if held else "Hold mission"),
                       (right,"Restore link" if lost else "Simulate link loss")]:
        if col.button(action, key=action+mid, disabled=(lost or resources.depleted) and col is left, width="stretch"):
            desk.command(mission, action)
            st.rerun()
    with st.expander("Emergency abort"):
        st.warning("Cancels this mission, releases crew and sends the vehicle to maintenance. Fuel stays spent.")
        agreed = st.checkbox(f"Confirm emergency abort of {mid}", key="abort_ok_"+mid)
        if st.button("Abort active mission", disabled=not agreed, key="abort_"+mid):
            apply_action(commit,mid,"abort",signature(mission))
    journey(mission,commit,held)
    if not held and not st.session_state.get("trip"):
        st.caption("Completion releases the crew. Vehicle reuse requires maintenance.")
        confirmed = st.checkbox("Confirm mission completion", key="complete_confirm_"+mid)
        if st.button("Complete mission", disabled=not confirmed, key="complete_"+mid):
            apply_action(commit,mid,"complete",signature(mission))


def render_selected(control, missions, commit):
    with st.container(border=True):
        st.subheader("Mission control")
        by_id = {m.mission_id: m for m in missions}
        selected = st.selectbox("Select mission", list(by_id),
            format_func=lambda k: f"{by_id[k].name} · {k}",
            key="launch_selected_mission")
        mission = by_id[selected]
        pending=st.session_state.get("flight_timer")
        if pending and (pending[0]!=selected or mission.status!="Planned"):
            st.session_state.pop("flight_timer",None)
        vehicle = control.vehicles.get(mission.vehicle_id)
        cols = st.columns(4)
        metrics = [
            ("Mission status", mission.status),
            ("Vehicle", mission.vehicle_id or "Unassigned"),
            ("Fuel", f"{vehicle.fuel_level:g}%" if vehicle else "—"),
            ("Crew", len(mission.crew_members)),
        ]
        for col, (label, value) in zip(cols, metrics):
            col.metric(label, value, border=True)
        stage={"Planned":0,"Active":1,"Completed":2,"Cancelled":2}[mission.status]
        st.progress(stage/2,text="Mission stage   ·   Planned   /   Active   /   "+("Cancelled" if mission.status=="Cancelled" else "Completed"))
        effect=st.session_state.pop("launch_effect",None)
        if effect and effect[0]==selected:
            scene=(ROOT/"assets"/"ascent.html").read_text(encoding="utf-8")
            st.iframe(scene.replace("__EFFECT__",effect[1]),height=232)
        if mission.status=="Completed":
            journey(mission,commit)
        st.write("Mission type:", mission.mission_type)
        st.write("Destination:", mission.destination)
        st.write("Planned launch date:", mission.launch_date)
        if mission.status == "Planned":
            render_planned(control, mission, commit)
        elif mission.status == "Active":
            try:
                render_active(control, mission, commit)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                st.error(f"Flight console unavailable · {exc}")
        elif mission.status=="Cancelled":
            st.info("Cancelled mission.")


def render_launch_control(control: MissionControl,
                          commit: Callable[[Callable[[MissionControl], str]], str]):
    if STYLE_PATH.is_file():
        st.html("<style>" + STYLE_PATH.read_text(encoding="utf-8") + "</style>")
    st.html("""
    <div class="oo-console-header scene-6">
      <div>
        
        <h1 class="oo-topbar-title">Launch control</h1>
        <p class="oo-topbar-subtitle">Readiness checks, simulated launch and mission lifecycle</p>
      </div>
    </div>""")
    notice = st.session_state.pop(NOTICE_KEY, None)
    if notice:
        st.success(notice)
    warning=st.session_state.pop("journal_warning",None)
    if warning: st.warning(warning)
    summary = control.get_summary()
    for col, status in zip(st.columns(4), ("Planned", "Active", "Completed", "Cancelled")):
        col.metric(status, summary[f"{status.lower()}_missions"], border=True)
    missions = sorted(control.missions.values(), key=lambda m: m.mission_id)
    if not missions:
        st.info("Create a mission and assign its resources in Mission Management first.")
        return
    choices = ['Launch queue', 'Mission controls']
    view = st.segmented_control("Workspace section", choices, default=choices[0], label_visibility="collapsed", key="06_section") or choices[0]
    if view == 'Launch queue':
        st.session_state.pop("flight_timer",None)
        render_queue(missions)
    elif view == 'Mission controls':
        render_selected(control, missions, commit)
        history(st.session_state.get("launch_selected_mission"))


if __name__ == "__main__":
    st.set_page_config(page_title="OrbitOps — Launch Control", layout="wide")
    try:
        manager = FileManager()
        control = load_control(manager)
    except (ValueError, OSError, TypeError, KeyError) as exc:
        st.error(f"Could not load operational state: {exc}")
        st.info("Existing records have not been overwritten.")
        st.stop()
    render_launch_control(control, lambda operation: commit_change(manager, operation))
