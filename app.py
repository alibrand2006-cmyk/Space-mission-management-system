"""OrbitOps — one Streamlit app, shared JSON registry, no external web service."""
from pathlib import Path
from base64 import b64encode
import importlib.util
import sys
import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from services.file_manager import FileManager
from services.mission_control import MissionControl
from services.registry import apply_change, get_control

st.set_page_config(page_title="OrbitOps | Mission Control", layout="wide", initial_sidebar_state="expanded")

HEADER_IMAGES = {
    "": "earth.jpg",
    "missions": "mars.jpg",
    "launch": "launch.jpg",
    "space-view": "stars.jpg",
    "spacecraft": "ship.jpg",
    "satellites": "sat.jpg",
    "astronauts": "crew.jpg",
    "analytics": "moon.jpg",
}


@st.cache_resource(show_spinner=False, max_entries=8)
def page_styles(image_name, image_mtime, css_mtime):
    # Include only the active image, independent of the host's static URL prefix.
    css = (ROOT / "assets" / "style.css").read_text(encoding="utf-8")
    image = (ROOT / "static" / image_name).read_bytes()
    url = "data:image/jpeg;base64," + b64encode(image).decode("ascii")
    return css + ".oo-console-header[class] { --scene: url(" + url + ") }"


def page_module(filename):
    path = ROOT / "pages" / filename
    # A hot reload can replace the backend class while cached views still
    # reference the old one. Reload those views without relaxing validation.
    return load_view(path, path.stat().st_mtime_ns, id(MissionControl))


@st.cache_resource(show_spinner=False, max_entries=16)
def load_view(path, modified_ns, control_class_id):
    spec = importlib.util.spec_from_file_location("orbitops_" + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def commit(operation):
    return apply_change(FileManager(), operation)

def render(filename, fn, writes=False, **kwargs):
    try:
        control = get_control(FileManager())
    except (OSError, ValueError, KeyError, TypeError) as exc:
        st.error(f"Operational state cannot be loaded: {exc}")
        st.info("Existing data has not been overwritten.")
        if (ROOT / "data" / "orbitops.previous.json").is_file():
            st.info("Stop Streamlit and inspect the previous snapshot with "
                    "`python -m services.recovery`. See README for restore steps.")
        st.stop()
    renderer = getattr(page_module(filename), fn)
    if writes:
        renderer(control, commit)
    else:
        renderer(control, **kwargs)

def dashboard(): render("01_dashboard.py", "render_dashboard", include_history=False, space_module=page_module("07_space_view.py"))
def spacecraft(): render("02_spacecraft.py", "render_spacecraft", True)
def astronauts(): render("03_astronauts.py", "render_astronauts", True)
def satellites(): render("04_satellites.py", "render_satellites", True)
def missions(): render("05_missions.py", "render_missions", True)
def launch(): render("06_launch_control.py", "render_launch_control", True)
def space(): render("07_space_view.py", "render_space_view")
def analytics(): page_module("08_analytics.py").render_analytics()

pages = {
    "Mission control": [
        st.Page(dashboard, title="Overview", icon=":material/dashboard:", default=True),
        st.Page(missions, title="Missions", icon=":material/assignment:", url_path="missions"),
        st.Page(launch, title="Launch control", icon=":material/rocket_launch:", url_path="launch"),
        st.Page(space, title="3D space view", icon=":material/public:", url_path="space-view"),
    ],
    "Fleet & crew": [
        st.Page(spacecraft, title="Spacecraft", icon=":material/rocket:", url_path="spacecraft"),
        st.Page(satellites, title="Satellites", icon=":material/satellite_alt:", url_path="satellites"),
        st.Page(astronauts, title="Astronauts", icon=":material/group:", url_path="astronauts"),
    ],
    "Reference data": [
        st.Page(analytics, title="Historical analytics", icon=":material/monitoring:", url_path="analytics"),
    ],
}
active_page = st.navigation(pages, position="hidden")
image_name = HEADER_IMAGES[active_page.url_path]
image_path = ROOT / "static" / image_name
style_path = ROOT / "assets" / "style.css"
if style_path.is_file():
    if image_path.is_file():
        css = page_styles(image_name, image_path.stat().st_mtime_ns, style_path.stat().st_mtime_ns)
    else:
        css = style_path.read_text(encoding="utf-8")
    st.html("<style>" + css + "</style>")

with st.sidebar:
    st.html("""<div class="oo-brand"><div class="oo-brand-mark" aria-hidden="true"></div>
    <div><div class="oo-brand-name">OrbitOps</div><div class="oo-brand-caption">MISSION CONTROL</div></div></div>""")
    for section, routes in pages.items():
        st.html(f'<div class="oo-nav-label">{section}</div>')
        for route in routes:
            st.page_link(route, use_container_width=True)
    st.html("""<div class="oo-side-foot"><div><span class="oo-live-dot"></span><b>Local workspace</b></div>
    Registry-based operations<br>Educational orbital simulation</div>""")
active_page.run()
