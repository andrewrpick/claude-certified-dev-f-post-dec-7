"""Streamlit entrypoint for the CCDV-F Exam Prep App (Post-Dec 7, 2026 Blueprint)."""

from __future__ import annotations

import streamlit as st

from ccdvf_prep.ui.pages.analytics import render_analytics_page
from ccdvf_prep.ui.pages.bank import render_bank_page
from ccdvf_prep.ui.pages.drill import render_drill_page
from ccdvf_prep.ui.pages.home import render_home_page
from ccdvf_prep.ui.pages.review import render_review_page
from ccdvf_prep.ui.pages.simulator import render_simulator_page


def main() -> None:
    st.set_page_config(
        page_title="CCDV-F Exam Prep (Post-Dec 7, 2026)",
        layout="wide",
    )

    pages = [
        st.Page(render_home_page, title="Overview", url_path="overview", default=True),
        st.Page(render_drill_page, title="Domain & Skill Drill", url_path="drill"),
        st.Page(render_simulator_page, title="Full Exam Simulator", url_path="simulator"),
        st.Page(render_review_page, title="Weak-Spot Review", url_path="review"),
        st.Page(render_analytics_page, title="Analytics Dashboard", url_path="analytics"),
        st.Page(render_bank_page, title="Question Bank", url_path="bank"),
    ]
    nav = st.navigation(pages)
    nav.run()


if __name__ == "__main__":
    main()
