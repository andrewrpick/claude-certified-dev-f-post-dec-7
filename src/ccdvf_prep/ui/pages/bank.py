"""Question Bank Management page: JSON/YAML import, inventory, and backup export."""

from __future__ import annotations

from collections import Counter

import streamlit as st

from ccdvf_prep.blueprint import DEFAULT_SEED_BANK_DIR, load_taxonomy
from ccdvf_prep.db import delete_question, list_questions
from ccdvf_prep.io import (
    BankValidationError,
    detect_format,
    export_full_backup_json,
    export_question_bank_json,
    import_bank_directory,
    import_bank_payload,
)
from ccdvf_prep.ui.state import get_db
from ccdvf_prep.ui.theme import KpiItem, render_callout, render_kpi_row, render_page_header


def render_bank_page() -> None:
    render_page_header(
        "Question Bank Management",
        (
            "Import validated JSON/YAML banks against the post-Dec 7 taxonomy, inspect domain "
            "coverage, and download local JSON backups."
        ),
        eyebrow="Library · Content & Backups",
    )

    conn = get_db()

    col_seed, col_upload = st.columns(2, gap="large")
    with col_seed, st.container(border=True):
        st.subheader("Starter Seed Bank")
        if DEFAULT_SEED_BANK_DIR.exists():
            seed_rel = DEFAULT_SEED_BANK_DIR.relative_to(DEFAULT_SEED_BANK_DIR.parents[2])
            st.markdown(
                f"Load all validated post-Dec 7 seed files from `{seed_rel}` "
                "(idempotent upsert by question ID)."
            )
            if st.button("Import Starter Bank", type="primary", use_container_width=True):
                try:
                    summary = import_bank_directory(conn, DEFAULT_SEED_BANK_DIR)
                except (BankValidationError, FileNotFoundError) as exc:
                    st.error(f"Starter bank import failed:\n\n{exc}")
                else:
                    st.success(
                        f"Processed {summary.total} questions "
                        f"({summary.inserted} inserted, {summary.updated} updated)."
                    )
                    st.rerun()
        else:
            render_callout(
                "No bundled seed directory found at data/banks/seed_v1/.",
                tone="neutral",
            )

    with col_upload, st.container(border=True):
        st.subheader("Import Custom JSON / YAML")
        uploaded = st.file_uploader(
            "Upload a .json, .yaml, or .yml question bank",
            type=["json", "yaml", "yml"],
        )
        if uploaded is not None and st.button(
            "Validate & Import File", type="primary", use_container_width=True
        ):
            try:
                fmt = detect_format(uploaded.name)
                summary = import_bank_payload(conn, uploaded.getvalue(), fmt)
            except (BankValidationError, ValueError) as exc:
                st.error("Validation failed — no questions were imported:")
                if isinstance(exc, BankValidationError):
                    for err in exc.errors[:20]:
                        st.markdown(f"- `{err}`")
                    if len(exc.errors) > 20:
                        st.caption(f"...and {len(exc.errors) - 20} more validation errors.")
                else:
                    st.markdown(f"- `{exc}`")
            else:
                st.success(
                    f"Imported {summary.total} valid questions "
                    f"({summary.inserted} inserted, {summary.updated} updated)."
                )
                st.rerun()

    st.divider()

    questions = list_questions(conn)
    st.subheader(f"Current Inventory ({len(questions)} Questions)")

    if questions:
        by_domain = Counter(q.domain for q in questions)
        by_source = Counter(q.source for q in questions)
        unscored_eligible = sum(1 for q in questions if q.is_unscored_eligible)
        multi_select = sum(1 for q in questions if q.select_count > 1)

        render_kpi_row(
            [
                KpiItem(label="Total Questions", value=str(len(questions))),
                KpiItem(label="Unscored-Eligible", value=str(unscored_eligible)),
                KpiItem(label="Multi-Select Items", value=str(multi_select)),
                KpiItem(label="Distinct Sources", value=str(len(by_source))),
            ]
        )

        taxonomy = load_taxonomy()
        st.dataframe(
            [
                {
                    "Domain": d.name,
                    "Weight": f"{int(round(d.weight * 100))}%",
                    "Required / Mock": d.scored_item_count,
                    "In Bank": by_domain.get(d.id, 0),
                    "Skills Covered": len({q.skill for q in questions if q.domain == d.id}),
                    "Total Skills": len(d.skills),
                }
                for d in taxonomy
            ],
            use_container_width=True,
            hide_index=True,
        )

        with st.expander("Sources & Question Removal", expanded=False):
            st.write("Counts by source:", dict(by_source))
            del_id = st.text_input("Delete question by exact ID")
            if st.button("Delete Question") and del_id.strip():
                if delete_question(conn, del_id.strip()):
                    st.success(f"Deleted question `{del_id.strip()}`.")
                    st.rerun()
                else:
                    st.warning(f"No question found with ID `{del_id.strip()}`.")
    else:
        render_callout("No questions in the database yet.", tone="neutral")

    st.divider()

    st.subheader("Backup & Export")
    c_exp1, c_exp2 = st.columns(2)
    with c_exp1:
        st.download_button(
            label="Export Question Bank (JSON)",
            data=export_question_bank_json(conn),
            file_name="ccdvf_question_bank.json",
            mime="application/json",
            use_container_width=True,
        )
    with c_exp2:
        st.download_button(
            label="Export Full Backup (Questions, History & Notes)",
            data=export_full_backup_json(conn),
            file_name="ccdvf_full_backup.json",
            mime="application/json",
            use_container_width=True,
        )
