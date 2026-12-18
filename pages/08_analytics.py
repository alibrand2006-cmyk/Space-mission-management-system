"""Standalone and integrated historical analytics route."""
from pathlib import Path
import importlib.util
import streamlit as st

@st.cache_resource(show_spinner=False)
def dashboard_module():
    path = Path(__file__).with_name("01_dashboard.py")
    spec = importlib.util.spec_from_file_location("orbitops_analytics_source", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def render_analytics(control=None):
    dashboard_module().render_analytics()

if __name__ == "__main__":
    st.set_page_config(page_title="OrbitOps — Analytics", layout="wide")
    render_analytics()
