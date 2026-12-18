"""Offline installation and Streamlit smoke checks using no saved user records."""
from importlib.metadata import version
from pathlib import Path
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def main():
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, expected = line.strip().split("==")
        actual = version(name)
        if actual != expected:
            raise SystemExit(f"{name}: expected {expected}, found {actual}")

    from streamlit.testing.v1 import AppTest

    for path in ("app.py", "assets/style.css", "static/earth.jpg", "static/400.woff2"):
        if not (ROOT / path).is_file():
            raise SystemExit(f"Missing {path}")
    for page in (ROOT / "pages").glob("*.py"):
        compile(page.read_bytes(), str(page), "exec")

    # Run the actual registry renderer against two in-memory missions.
    script = """
import importlib.util
from models.mission import Mission
spec = importlib.util.spec_from_file_location("missions_check", "pages/05_missions.py")
page = importlib.util.module_from_spec(spec)
spec.loader.exec_module(page)
page.render_registry([
    Mission("M1", "Survey", "Mars orbit", "Mapping", "2026-12-17", "Crewed"),
    Mission("M2", "Relay", "Earth orbit", "Relay", "2026-12-17", "Crewed"),
])
"""
    os.chdir(ROOT)
    app = AppTest.from_string(script, default_timeout=20).run()
    if app.exception or len(app.dataframe[0].value) != 2:
        raise SystemExit("Initial registry render failed")
    app.text_input(key="mission_search").set_value("mars").run()
    if (app.exception or list(app.dataframe[0].value["Mission ID"]) != ["M1"]
            or len(app.get("download_button")) != 1):
        raise SystemExit("Filtered report check failed")
    app.text_input(key="mission_search").set_value("no matches").run()
    if app.exception or app.get("download_button"):
        raise SystemExit("Empty report check failed")
    subprocess.run([sys.executable, "verify_phase4.py"], check=True)
    print("PASS: dependency versions, core assets, page syntax and registry filters")


if __name__ == "__main__":
    main()
