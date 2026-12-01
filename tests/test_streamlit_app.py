from datetime import date
from pathlib import Path

from streamlit.testing.v1 import AppTest


APP = Path(__file__).resolve().parents[1] / "streamlit_app.py"


def test_checklist_chat_and_reset():
    app = AppTest.from_file(str(APP)).run()
    assert not app.exception
    assert app.info

    app.selectbox[0].set_value("individual")
    app.selectbox[1].set_value("self")
    app.selectbox[2].set_value("cashless")
    app.selectbox[3].set_value("planned")
    app.radio[0].set_value("Select situations")
    app.number_input[0].set_value(30000)
    app.run()
    assert not app.exception
    assert any("Select a situation" in entry.value for entry in app.info)
    assert any("W02" in entry.value for entry in app.markdown)

    app.radio[0].set_value("None").run()
    for checkbox in app.checkbox:
        if "Required" in checkbox.label:
            checkbox.check()
    app.run()
    assert app.success

    app.chat_input[0].set_value("What's missing?").run()
    assert any("0 required document(s) currently missing" in entry.value for entry in app.markdown)

    app.button[0].click().run()
    assert app.selectbox[0].value is None
    assert not app.chat_message
    assert not app.exception


def test_reimbursement_requires_date_and_shows_deadline():
    app = AppTest.from_file(str(APP)).run()
    app.selectbox[2].set_value("reimb").run()
    assert app.date_input
    assert any("R27" in checkbox.label for checkbox in app.checkbox)

    app.date_input[0].set_value(date(2020, 1, 1)).run()
    assert not app.exception
    assert any("Submission window may have passed" in entry.value for entry in app.markdown)

    app.chat_input[0].set_value("R27").run()
    assert any("Cancelled cheque" in entry.value for entry in app.markdown)
