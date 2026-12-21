"""Streamlit Community Cloud entrypoint using the published aggregate data."""
from pathlib import Path
from runpy import run_path

run_path(str(Path(__file__).with_name("app.py")), init_globals={"USE_SNAPSHOT": True})
