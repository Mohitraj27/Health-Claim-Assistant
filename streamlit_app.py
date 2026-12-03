from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components


def main():
    st.set_page_config(page_title="Loan Repayment Calculator", layout="wide")
    st.html("""
        <style>
        .stMainBlockContainer:has(.st-key-loan_repayment_calculator) {
            height: 100%; max-width: none; padding: 3.75rem 0 0;
        }
        .stMainBlockContainer:has(.st-key-loan_repayment_calculator) > .stVerticalBlock {
            height: 100%; gap: 0;
        }
        .st-key-loan_repayment_calculator { flex: 1 1 0; min-height: 0; }
        .st-key-loan_repayment_calculator > div, .st-key-loan_repayment_calculator iframe {
            display: block; height: 100%;
        }
        .st-key-loan_repayment_calculator + .stElementContainer {
            overflow: clip; padding-inline: 1rem;
        }
        </style>
    """)
    component = components.declare_component(
        "loan_repayment_calculator", path=str(Path(__file__).parent / "frontend" / "streamlit_build")
    )
    component(key="loan_repayment_calculator", default=None)
    st.caption("Illustrative estimates only. Your calculator inputs stay in your browser.")


if __name__ == "__main__":
    main()
