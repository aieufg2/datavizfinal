from pathlib import Path
import runpy


runpy.run_path(
    str(Path(__file__).resolve().parent / "Data Visualization Final Project" / "app" / "streamlit_app.py"),
    run_name="__main__",
)
