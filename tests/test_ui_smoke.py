"""Headless Streamlit AppTest smoke verification against an isolated temp database."""

from __future__ import annotations

import html
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from ccdvf_prep.db import get_connection, init_db
from tests.conftest import populate_mock_capable_db

APP_PATH = Path(__file__).resolve().parents[1] / "src" / "ccdvf_prep" / "app.py"


def _has_rendered_text(at: AppTest, expected: str) -> bool:
    return any(expected in html.unescape(el.value) for el in at.title) or any(
        expected in html.unescape(el.value) for el in at.markdown
    )


def test_streamlit_app_boots_cleanly(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "ui_smoke.db"
    monkeypatch.setenv("CCDVF_DB_PATH", str(db_file))

    at = AppTest.from_file(str(APP_PATH), default_timeout=15)
    at.run()
    assert not at.exception
    assert _has_rendered_text(at, "Claude Certified Developer")

    # Toggle Dark mode on and verify clean re-render
    assert len(at.toggle) == 1
    at.toggle[0].set_value(True).run()
    assert not at.exception
    assert _has_rendered_text(at, "Claude Certified Developer")


@pytest.mark.parametrize(
    ("page_func_path", "expected_heading"),
    [
        ("ccdvf_prep.ui.pages.home:render_home_page", "Claude Certified Developer"),
        ("ccdvf_prep.ui.pages.notes:render_notes_page", "Study Guide & Notes"),
        ("ccdvf_prep.ui.pages.drill:render_drill_page", "Domain & Skill Drill"),
        ("ccdvf_prep.ui.pages.simulator:render_simulator_page", "Full Exam Simulator"),
        ("ccdvf_prep.ui.pages.review:render_review_page", "Weak-Spot Review Queue"),
        ("ccdvf_prep.ui.pages.analytics:render_analytics_page", "Analytics Dashboard"),
        ("ccdvf_prep.ui.pages.bank:render_bank_page", "Question Bank Management"),
    ],
)
def test_all_streamlit_pages_render_without_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    page_func_path: str,
    expected_heading: str,
) -> None:
    db_file = tmp_path / "pages_smoke.db"
    conn = get_connection(db_file)
    init_db(conn)
    populate_mock_capable_db(conn, extra_per_domain=2)
    conn.close()

    monkeypatch.setenv("CCDVF_DB_PATH", str(db_file))
    module_name, func_name = page_func_path.split(":")
    script = (
        "from ccdvf_prep.ui.theme import inject_anthropic_theme\n"
        f"from {module_name} import {func_name}\n"
        "inject_anthropic_theme()\n"
        f"{func_name}()\n"
    )
    at = AppTest.from_string(script, default_timeout=15)
    at.run()
    assert not at.exception
    assert _has_rendered_text(at, expected_heading)
