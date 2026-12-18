"""OrbitOps — offline interactive WebGL planetary simulation.

Only active operational missions supply operational values. Moon/Mars demo
scenarios are explicitly illustrative and never write to the registry.
"""
from pathlib import Path
import base64
import hashlib
import html
import io
import json
import math
import sys

import streamlit as st
from PIL import Image, ImageDraw, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from models.satellite import Satellite
from models.spacecraft import Spacecraft
from services.file_manager import FileManager
from services.mission_control import MissionControl

ASSETS = ROOT / "assets"
EARTH_RADIUS = 6371.0
MU = 398600.0
COLORS = ("#79D9E1", "#F3CA89", "#8DAAF7", "#C0A9ED", "#8DCCAD", "#F39898")

def load_control():
    manager = FileManager()
    return manager.load_state("orbitops.json") if manager.file_exists("orbitops.json") else MissionControl()

def destination_body(destination):
    text = str(destination).casefold()
    if "moon" in text or "lunar" in text:
        return "Moon"
    if "mars" in text or "martian" in text:
        return "Mars"
    if "earth" in text or "leo" in text or "iss" in text or text.strip() in ("orbit", "low orbit"):
        return "Earth"
    return "Other"

def get_active_objects(control):
    objects = []
    for mission in sorted(control.missions.values(), key=lambda m: m.mission_id):
        vehicle = control.vehicles.get(mission.vehicle_id)
        if mission.status != "Active" or vehicle is None or vehicle.status != "Active":
            continue
        if not isinstance(vehicle, (Satellite, Spacecraft)):
            continue
        satellite = isinstance(vehicle, Satellite)
        altitude = float(vehicle.orbit_altitude) if satellite else 400.0
        if altitude > 1_000_000:
            # Backend accepts any positive altitude; the educational viewer has a finite display range.
            continue
        seed = hashlib.sha256(vehicle.vehicle_id.encode()).digest()
        radius = EARTH_RADIUS + altitude
        objects.append({
            "id": vehicle.vehicle_id, "name": vehicle.name,
            "mission_id": mission.mission_id, "mission": mission.name,
            "destination": mission.destination, "body": destination_body(mission.destination),
            "type": "Satellite" if satellite else "Spacecraft",
            "altitude": altitude, "radius": radius/EARTH_RADIUS,
            "period": 2*math.pi*math.sqrt(radius**3/MU)/60,
            "inclination": 25+seed[0]%65, "node": seed[1]/255*360,
            "phase": seed[2]/255*2*math.pi,
            "fuel": float(vehicle.fuel_level),
            "signal": float(vehicle.signal_strength) if satellite else None,
            "crew": len(mission.crew_members),
            "assumed_altitude": not satellite,
            "color": COLORS[len(objects)%len(COLORS)],
        })
    return objects

def schematic_texture(width=360, height=180):
    """Original simplified continents, used only if the optional map is absent."""
    im = Image.new("RGB", (width, height), "#164A76")
    draw = ImageDraw.Draw(im)
    def pts(poly):
        return [((lon + 180) / 360 * (width - 1), (90 - lat) / 180 * (height - 1)) for lon, lat in poly]
    continents = [
        [(-168,65),(-145,72),(-110,70),(-85,75),(-57,52),(-75,43),(-81,25),(-97,18),(-104,25),(-118,32),(-130,50),(-153,59)],
        [(-80,12),(-61,10),(-48,-3),(-35,-8),(-43,-24),(-60,-41),(-69,-55),(-75,-33)],
        [(-54,60),(-44,83),(-22,75),(-24,64),(-46,57)],
        [(-10,36),(-12,53),(5,60),(24,70),(50,68),(70,74),(116,74),(170,64),(178,49),(143,43),(122,23),(106,5),(98,9),(82,22),(69,25),(55,13),(42,28),(30,34),(17,43),(2,43)],
        [(-17,34),(9,37),(34,32),(51,12),(43,-11),(32,-32),(17,-35),(5,-22),(-3,5),(-15,14)],
        [(112,-12),(131,-10),(151,-22),(153,-36),(132,-39),(115,-30)],
        [(47,-13),(51,-17),(47,-26),(44,-22)],
        [(137,34),(143,44),(146,42),(141,33)],
        [(95,5),(104,-7),(120,-8),(126,0),(116,4)],
        [(166,-34),(178,-38),(170,-47),(165,-42)]
    ]
    land_colors = ["#63977D","#77A37E","#D6E1DF","#729B81","#A5A16F","#A69571","#84A47B","#78A48A","#659781","#8CAE91"]
    for poly, color in zip(continents, land_colors):
        draw.polygon(pts(poly), fill=color)
    draw.polygon(pts([(-180,-69),(-140,-65),(-90,-75),(-40,-68),(20,-73),(90,-65),(150,-69),(180,-68),(180,-90),(-180,-90)]), fill="#D7E6E8")
    return im


def image_uri(image):
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, format="JPEG", quality=77)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")

@st.cache_data(show_spinner=False)
def read_texture(path_string, mtime):
    # Keyed by modification time so replacing a map is picked up on rerun.
    del mtime
    with Image.open(path_string) as image:
        if not 1.8 <= image.width / image.height <= 2.2:
            raise ValueError("Planet map must be equirectangular (approximately 2:1).")
        image = image.convert("RGB")
        image.thumbnail((1024, 512), Image.Resampling.LANCZOS)
        return image_uri(image)

def texture_for(name):
    for extension in ("png","jpg","jpeg","webp"):
        path = ASSETS / f"{name}_texture.{extension}"
        if path.is_file():
            try:
                return read_texture(str(path), path.stat().st_mtime_ns), path.name
            except (OSError, ValueError):
                continue
    if name == "earth":
        return image_uri(schematic_texture(720,360)), "Schematic fallback"
    return None, "Procedural illustrative surface"

@st.cache_data(show_spinner=False)
def read_atlas(path_string, mtime):
    del mtime
    return "data:image/webp;base64,"+base64.b64encode(Path(path_string).read_bytes()).decode("ascii")

def local_atlas(kind):
    path=ASSETS/f"{kind}_atlas.webp"
    try:
        return read_atlas(str(path),path.stat().st_mtime_ns)
    except (OSError,ValueError):
        return None

@st.cache_data(show_spinner=False)
def read_viewer(path_string,mtime):
    del mtime
    return Path(path_string).read_text(encoding="utf-8")

def render_viewer(candidates, selected, mode="Earth orbit", only=False, compact=False):
    """Embed the same offline renderer in the command center and Space View."""
    body = "Moon" if mode == "Moon transfer" else "Mars" if mode == "Mars transfer" else "Earth"
    selected_object = next((o for o in candidates if o["id"] == selected), None)
    display = [selected_object] if selected_object and (only or "transfer" in mode or mode == "Launch replay") else candidates
    earth, earth_source = texture_for("earth")
    moon, moon_source = texture_for("moon") if body == "Moon" else (None, None)
    mars, mars_source = texture_for("mars") if body == "Mars" else (None, None)
    space, space_source = texture_for("space")
    atlases = {kind: local_atlas(kind) for kind in ("spacecraft", "satellite")}
    html_path = ASSETS / "space_viewer.html"
    if not html_path.is_file():
        st.error("Missing assets/space_viewer.html. Install all files from the update ZIP.")
        return {}
    payload = json.dumps({"objects":display,"selected":selected,"mode":mode,
        "demo":("transfer" in mode and not candidates),"focus_only":only,
        "textures":{"earth":earth,"moon":moon,"mars":mars,"space":space},"atlases":atlases},
        ensure_ascii=True, allow_nan=False)
    payload = payload.replace("<", chr(92)+"u003c").replace(">", chr(92)+"u003e").replace("&", chr(92)+"u0026")
    viewer = read_viewer(str(html_path),html_path.stat().st_mtime_ns).replace("__ORBITOPS_PAYLOAD__", payload)
    if compact:
        viewer = viewer.replace("</head><body>", '</head><body class="compact">', 1)
    st.iframe(viewer, height=615 if compact else 795)
    return {"earth":earth_source, "destination":moon_source or mars_source, "space":space_source, "atlases":atlases}


@st.cache_data(show_spinner=False)
def _ground_track_image(texture, inclination, node, phase):
    raw = base64.b64decode(texture.split(",",1)[1])
    w,h=720,360
    with Image.open(io.BytesIO(raw)) as image:
        image=image.convert("RGB").resize((w,h),Image.Resampling.LANCZOS)
        image=ImageEnhance.Brightness(image).enhance(.48)
        image=Image.blend(image,Image.new("RGB",(w,h),"#0b1d30"),.22)
    draw=ImageDraw.Draw(image,"RGBA")
    for x in range(0,w,60):draw.line([(x,0),(x,h)],fill=(122,165,191,42))
    for y in range(0,h,60):draw.line([(0,y),(w,y)],fill=(122,165,191,42))
    i=math.radians(inclination);n=math.radians(node)
    def project(a):
        x=math.cos(a);z=math.sin(a)*math.cos(i);y=math.sin(a)*math.sin(i)
        px=x*math.cos(n)-z*math.sin(n);pz=x*math.sin(n)+z*math.cos(n)
        return ((math.atan2(pz,px)/(2*math.pi)+.5)*(w-1),
                math.acos(max(-1,min(1,y)))/math.pi*(h-1))
    prev=None
    for k in range(361):
        current=project(k*math.pi/180)
        if prev is not None and abs(prev[0]-current[0])<w/2:
            draw.line([prev,current],fill=(102,224,236,235),width=2)
        prev=current
    result=io.BytesIO()
    image.save(result,format="JPEG",quality=85)
    return result.getvalue()

def render_ground_track(obj):
    """A fixed-Earth projection of the modeled circle, not a predicted pass."""
    texture,_=texture_for("earth")
    source=obj or {"inclination":51.6,"node":30,"phase":.8}
    jpeg=_ground_track_image(texture,source["inclination"],source["node"],source["phase"])
    encoded=base64.b64encode(jpeg).decode("ascii")
    path=ASSETS/"ground.html"
    track=read_viewer(str(path),path.stat().st_mtime_ns)
    elements=[source["inclination"],source["node"],source["phase"],source.get("period",92.6)]
    st.iframe(track.replace("ELEMENTS",json.dumps(elements,allow_nan=False)).replace("IMAGE_DATA",encoded),height=450)
    st.caption(("Demo orbit" if obj is None else obj["id"])+" · One orbit in 40 seconds · Fixed Earth simulation, not a predicted pass.")


def render_telemetry(obj, destination):
    """Saved telemetry plus explicitly illustrative orbital calculations."""
    esc = lambda value: html.escape(str(value))
    def row(label, value):
        return f'<div class="oo-data-row"><span>{esc(label)}</span><b>{esc(value)}</b></div>'
    def gauge(label, value):
        if value is None:
            return row(label, "Not applicable")
        value = max(0.0, min(100.0, float(value)))
        color = "#e17c83" if value < 20 else "#e4b876" if value < 45 else "#42c9a1"
        return (f'<div class="oo-gauge"><div class="oo-gauge-head"><span>{esc(label)}</span><b>{value:g}%</b></div>'
                f'<div class="oo-gauge-track"><div class="oo-gauge-fill" style="width:{value:.1f}%;background:{color}"></div></div></div>')
    if obj:
        name = esc(obj["name"])
        meta = esc(f'{obj["id"]} · {obj["type"]}')
        actual_rows = row("Mission", obj["mission"]) + row("Destination", obj["destination"]) + row("Crew assigned", obj["crew"])
        earth = obj["body"] == "Earth"
        orbital_rows = (row("Altitude", f'{obj["altitude"]:,.0f} km' + (" (assumed)" if obj["assumed_altitude"] else "")) +
                        row("Circular velocity", f'{math.sqrt(MU/(EARTH_RADIUS+obj["altitude"])):.2f} km/s') +
                        row("Orbital period", f'{obj["period"]:.1f} min') +
                        row("Inclination", f'{obj["inclination"]:.0f}° (illustrative)')) if earth else row("Transfer", "Illustrative flight path")
        fuel = gauge("Saved fuel", obj["fuel"])
        signal = gauge("Saved signal", obj["signal"])
        status = "ACTIVE"
    else:
        name = "No active vehicle"; meta = esc(destination + " · Demonstration")
        actual_rows = row("Mission", "Not assigned") + row("Destination", destination) + row("Crew assigned", "—")
        orbital_rows = row("Altitude", "—") + row("Circular velocity", "—") + row("Orbital period", "—")
        fuel = row("Saved fuel", "—"); signal = row("Saved signal", "—"); status="DEMO"
    st.html(f'<div class="oo-panel"><div class="oo-panel-header"><b>Vehicle telemetry</b><span>{status}</span></div>'
            f'<div class="oo-panel-body"><div class="oo-vehicle-name">{name}</div><div class="oo-vehicle-meta">{meta}</div>{actual_rows}'
            f'<div class="oo-section-bar"><h2 class="oo-section-title">Orbital model</h2></div>{orbital_rows}'
            '<p class="oo-panel-note">Calculated reference geometry · not live tracking</p></div></div>')
    st.html(f'<div class="oo-panel"><div class="oo-panel-header"><b>Resource health</b><span>Registry</span></div>'
            f'<div class="oo-panel-body">{fuel}{signal}<p class="oo-panel-note">Values reflect saved mission state, not a live spacecraft feed.</p></div></div>')


def render_space_view(control):
    css = ASSETS / "style.css"
    if css.is_file():
        st.html("<style>" + css.read_text(encoding="utf-8") + "</style>")
    st.html("""<div class="oo-console-header scene-7"><div><h1>Space operations</h1>
    <p>Interactive orbital visualization and planetary transfers</p></div>
    <span class="oo-status-badge">Simulation</span></div>""")
    objects = get_active_objects(control)
    controls = st.columns([1,1.5,.75],gap="small")
    with controls[0]:
        mode=st.selectbox("Scenario", ["Earth orbit","Launch replay","Moon transfer","Mars transfer"],key="space_scenario")
    body="Moon" if mode=="Moon transfer" else "Mars" if mode=="Mars transfer" else "Earth"
    candidates=[o for o in objects if o["body"]==body]
    lookup={o["id"]:o for o in candidates}
    with controls[1]:
        selected=st.selectbox("Focus vehicle", list(lookup), format_func=lambda k:f"{lookup[k]['name']} · {k}",key="space_focus") if lookup else None
        if not lookup: st.caption("No active vehicle in this scenario.")
    with controls[2]:
        only=st.checkbox("Focus only",value=False,disabled=not candidates or "transfer" in mode,key="space_only")
    left,right=st.columns([2.45,1],gap="small")
    with left:
        sources=render_viewer(candidates,selected,mode,only,compact=True)
    with right:
        render_telemetry(lookup.get(selected),body)
    if not candidates:
        st.caption("Demo vehicles are illustrative and never modify the operational registry.")
    if sources:
        st.caption(f"Surface: {sources.get('destination') or sources.get('earth')} · Background: {sources.get('space')}")
    with st.expander("Simulation model and source credits"):
        st.write("Earth orbit uses a circular model; inclination and initial phase are illustrative. Moon/Mars transfers use schematic flight paths and compressed distances. Vehicles use lightweight pre-rendered views of NASA reference models; orientation is approximate. Launch replay is visual only.")
        st.markdown("[NASA Moon kit](https://svs.gsfc.nasa.gov/4720/) · [NASA Mars map](https://science.nasa.gov/3d-resources/mars/) · [NASA star map](https://svs.gsfc.nasa.gov/3895/) · [NASA Orion capsule](https://science.nasa.gov/3d-resources/orion-capsule/) · [NASA Landsat 7](https://science.nasa.gov/3d-resources/landsat-7/)")


if __name__ == "__main__":
    st.set_page_config(page_title="OrbitOps — Space View",layout="wide")
    try:
        control=load_control()
    except (OSError,ValueError,TypeError,KeyError) as exc:
        st.error(f"Could not load operational registry: {exc}")
        st.stop()
    render_space_view(control)
