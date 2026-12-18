"""Overview-only map and read-only flight playback."""
from pathlib import Path
import streamlit as st
from streamlit.components.v1 import declare_component

tracker = declare_component("fleet",path=str(Path(__file__).parent/"assets"/"fleet"))

def sync_focus():
    selected=st.session_state.get("earth_fleet")
    if isinstance(selected,dict): selected=selected.get("id")
    if selected in st.session_state.get("map_ids",[]):
        st.session_state.dashboard_focus=selected

def map_view(sm,objects,selected):
    st.session_state.map_ids=[o["id"] for o in objects]
    tracker(objects=objects,focus=selected,texture=sm.texture_for("earth")[0],
            key="earth_fleet",default=None,on_change=sync_focus)

def playback(sm,mission):
    flight = declare_component("overview_replay", path=str(Path(__file__).parent/"assets"/"overview_replay"))
    body=sm.destination_body(mission.destination).lower()
    mid=mission.mission_id
    if st.button("Replay journey",key="again_"+mid):
        st.session_state.replay_no=st.session_state.get("replay_no",0)+1
    token=f"{mid}_{st.session_state.get('replay_no',0)}"
    result=flight(token=token,target=mission.destination,body=body,vehicle=mission.vehicle_id,
        mid=mid,earth=sm.texture_for("earth")[0],
        planet=sm.texture_for(body)[0] if body in ("moon","mars") else "",
        satellite=mission.mission_type=="Satellite Deployment",auto=False,completed=True,
        key="archive_"+token,default=None)
    if result==token:
        st.caption("Replay finished · No changes to the mission registry.")
