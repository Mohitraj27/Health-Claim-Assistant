from contextlib import closing
from datetime import datetime

import streamlit as st

from backend.catalog import open_catalog
from backend.main import ANSWER_POLICY, INDIA, Claim, Evaluation, Question, evaluate, respond


st.set_page_config(page_title="Health Claim Checklist Assistant", layout="wide")
st.title("Health claim checklist assistant")
st.caption("Assignment prototype | Indian health insurance | Sample rules")
st.warning(
    "This public demo is not designed for sensitive information. "
    "Do not enter real names, personal identifiers, account numbers, or medical details. "
    "Confirm requirements and deadlines with your insurer."
)

if st.button("Start over"):
    st.session_state.clear()
    st.rerun()

policy_options = {
    "individual": "Individual",
    "floater": "Family floater",
    "group": "Group / employer",
    "senior": "Senior citizen",
}
patient_options = {"self": "Me (the proposer)", "spouse": "Spouse", "child": "Child", "parent": "Parent"}
route_options = {"cashless": "Cashless", "reimb": "Reimbursement"}
admission_options = {"planned": "Planned", "emergency": "Emergency", "daycare": "Day-care procedure"}
flag_options = {
    "surg": "Surgery / implant",
    "acc": "Accident",
    "mat": "Maternity",
    "pre": "Pre/post-hospital bills",
    "multi": "Second policy",
}

with st.sidebar:
    st.header("Claim details")
    policy = st.selectbox("Policy type", policy_options, index=None, format_func=policy_options.get)
    patient = st.selectbox("Who was treated?", patient_options, index=None, format_func=patient_options.get)
    route = st.selectbox("Claim route", route_options, index=None, format_func=route_options.get)
    admission = st.selectbox("Hospitalisation", admission_options, index=None, format_func=admission_options.get)
    flag_choice = st.radio("Do any case-specific situations apply?", ["Not answered", "None", "Select situations"])
    flags = None
    if flag_choice == "None":
        flags = set()
    elif flag_choice == "Select situations":
        selected_flags = st.multiselect("Select all that apply", flag_options, format_func=flag_options.get)
        if selected_flags:
            flags = set(selected_flags)
        else:
            st.info("Select a situation or choose None.")
    amount = st.number_input("Approximate bill amount (INR)", min_value=1, max_value=1_000_000_000, value=None, step=1)
    today = datetime.now(INDIA).date()
    discharge_date = None
    if route == "reimb":
        discharge_date = st.date_input("Discharge date", value=None, max_value=today)

claim = Claim(
    policy=policy,
    patient=patient,
    route=route,
    admission=admission,
    flags=flags,
    amount=amount,
    discharge_date=discharge_date,
)

with closing(open_catalog()) as db:
    received = {key[9:] for key, value in st.session_state.items() if key.startswith("received_") and value}
    result = evaluate(db, Evaluation(claim=claim, received=received), today)
    active = [item for item in result.items if item.applies]

    checklist_column, chat_column = st.columns(2)
    with checklist_column:
        st.header("Your claim file")
        st.progress(result.readiness, text=f"{result.readiness}% of required documents marked received")
        st.write(f"{len(active)} documents | {result.required} required | {result.missing} missing")
        if not result.complete:
            st.info("Complete the claim details to check for additional requirements.")
        elif result.missing == 0:
            st.success(
                "All required documents are marked received. Review warnings and confirm requirements "
                "with your insurer. This does not guarantee claim approval."
            )
        if result.warnings:
            with st.expander(f"Warnings ({len(result.warnings)})", expanded=True):
                for warning in result.warnings:
                    st.write(f"**{warning.title} [{warning.id}]**")
                    st.write(warning.explanation)
        categories = list(dict.fromkeys(item.category for item in active))
        for category in categories:
            with st.expander(category, expanded=True):
                for item in active:
                    if item.category == category:
                        st.checkbox(
                            f"{item.title} [{item.id}] - {item.level.capitalize()}",
                            key=f"received_{item.id}",
                            help=item.explanation,
                        )
        st.caption("Mark documents manually. This demo does not accept file uploads.")

    with chat_column:
        st.header("Ask the assistant")
        with st.expander("How the assistant answers"):
            for instruction in ANSWER_POLICY:
                st.write(f"- {instruction}")
        if "messages" not in st.session_state:
            st.session_state.messages = []
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.write(message["content"])
                if message.get("citations"):
                    with st.expander("Sources"):
                        for citation in message["citations"]:
                            st.write(f"{citation['id']} - {citation['title']} - {citation['source']}")

        if question := st.chat_input("Ask about a document, deadline, or rule ID", max_chars=600):
            if not question.strip():
                st.warning("Enter a question before sending.")
            else:
                st.session_state.messages.append({"role": "user", "content": question})
                with st.chat_message("user"):
                    st.write(question)
                answer = respond(db, Question(claim=claim, received=received, message=question), today)
                citations = [citation.model_dump() for citation in answer.citations]
                st.session_state.messages.append({"role": "assistant", "content": answer.answer, "citations": citations})
                with st.chat_message("assistant"):
                    st.write(answer.answer)
                    if citations:
                        with st.expander("Sources"):
                            for citation in citations:
                                st.write(f"{citation['id']} - {citation['title']} - {citation['source']}")
