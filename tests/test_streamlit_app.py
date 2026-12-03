from pathlib import Path

from streamlit.testing.v1 import AppTest


APP = Path(__file__).resolve().parents[1] / "streamlit_app.py"


def test_streamlit_calculator_component_renders():
    app = AppTest.from_file(str(APP)).run()
    assert not app.exception
    assert "calculator inputs stay in your browser" in app.caption[0].value
    assert len(app.get("component_instance")) == 1
