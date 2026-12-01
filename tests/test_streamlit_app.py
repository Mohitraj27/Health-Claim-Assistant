from pathlib import Path

from streamlit.testing.v1 import AppTest

from streamlit_app import ComponentRequest, handle_request


APP = Path(__file__).resolve().parents[1] / "streamlit_app.py"


def test_streamlit_component_renders():
    app = AppTest.from_file(str(APP)).run()
    assert not app.exception
    assert app.warning


def test_component_requests_use_existing_rules():
    claim = {"route": "reimb"}
    checklist = handle_request(ComponentRequest(id="1", path="checklist", payload={"claim": claim}))
    items = {item["id"]: item for item in checklist["data"]["items"]}
    assert checklist["status"] == 200
    assert items["R27"]["applies"]
    assert items["R27"]["level"] == "required"

    answer = handle_request(ComponentRequest(
        id="2", path="chat", payload={"claim": claim, "message": "R27"},
    ))
    assert answer["data"]["citations"][0]["id"] == "R27"
    assert handle_request(ComponentRequest(id="3", path="chat", payload={"message": " "}))["status"] == 422
