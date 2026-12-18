from pathlib import Path
from streamlit.components.v1 import declare_component

flight = declare_component("journey",path=str(Path(__file__).resolve().parent/"assets"/"flight"))
