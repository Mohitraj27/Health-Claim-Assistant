from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Literal

import streamlit as st
import streamlit.components.v1 as components
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from backend.catalog import open_catalog
from backend.main import ANSWER_POLICY, INDIA, Evaluation, Question, evaluate, respond


class ComponentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=100)
    path: Literal["instructions", "checklist", "chat"]
    payload: dict | None = None


def handle_request(request: ComponentRequest) -> dict:
    if request.path == "instructions":
        return {"id": request.id, "status": 200, "data": ANSWER_POLICY}
    try:
        payload = (Evaluation if request.path == "checklist" else Question).model_validate(request.payload)
    except ValidationError:
        return {"id": request.id, "status": 422, "data": None}
    today = datetime.now(INDIA).date()
    with closing(open_catalog()) as db:
        if isinstance(payload, Question):
            data = respond(db, payload, today)
        else:
            data = evaluate(db, payload, today)
    return {"id": request.id, "status": 200, "data": data.model_dump(mode="json")}


def main():
    st.set_page_config(page_title="Health Claim Checklist Assistant", layout="wide")
    st.warning(
        "Public assignment demo: do not enter real names, personal identifiers, account numbers, "
        "medical details, or other sensitive information. Sample rules do not guarantee claim approval."
    )
    component = components.declare_component(
        "claim_assistant", path=str(Path(__file__).parent / "frontend" / "streamlit_build")
    )
    response = st.session_state.get("component_response")
    value = component(response=response, key="claim_assistant", default=None)
    if value is not None:
        try:
            request = ComponentRequest.model_validate(value)
        except ValidationError:
            st.error("Invalid request from the assistant. Reload the page and try again.")
        else:
            if response is None or request.id != response["id"]:
                st.session_state.component_response = handle_request(request)
                st.rerun()


if __name__ == "__main__":
    main()
