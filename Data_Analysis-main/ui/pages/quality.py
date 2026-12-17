"""
ui/pages/quality.py
-------------------
Data Quality Intelligence page.
Displays transparent Quality Score, dimension breakdown, Confirmed Issues,
Potential Issues, and Recommendations without ever mutating the dataset.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.data_quality import QualityIssue
from core.validation import escape_html
from ui.state import get_active_quality
from ui.theme import section_title


def _render_issue_card(issue: QualityIssue) -> None:
    sev = issue.severity.lower()
    badge_cls = f"do-badge do-badge-{sev if sev in ('high', 'medium', 'low') else 'low'}"
    with st.container(border=True):
        st.markdown(
            f'<span class="{badge_cls}">{escape_html(issue.severity)}</span> &nbsp; '
            f'<strong>{escape_html(issue.title)}</strong> '
            f'<span style="color:#94A3B8;font-size:0.82rem;">({escape_html(issue.category)})</span>',
            unsafe_allow_html=True,
        )
        st.write(issue.description)
        cols_str = ", ".join(issue.affected_columns[:8]) + ("..." if len(issue.affected_columns) > 8 else "")
        st.caption(
            f"Affected records: **{issue.affected_records:,}** · Affected columns: `{cols_str}`"
        )
        st.info(f"**Recommended solution:** {issue.recommendation}", icon=":material/build:")


def render_quality_page() -> None:
    df: pd.DataFrame | None = st.session_state.get("df")
    if df is None:
        st.info("Load a dataset in **Data Upload** or **Dashboard** first.")
        return

    qual = get_active_quality()
    section_title(
        "Data Quality Assessment",
        "Read-only automated audit. No data is modified automatically.",
    )

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Overall Quality Score", f"{qual.quality_score}/100")
    m2.metric("Grade", qual.grade.split(" ")[0])
    m3.metric("Confirmed Issues", f"{len(qual.confirmed_issues)}")
    m4.metric("Potential Issues", f"{len(qual.potential_issues)}")
    m5.metric("Recommendations", f"{len(qual.recommendations)}")

    with st.container(border=True):
        section_title("Transparent Score Breakdown")
        dcols = st.columns(4)
        for col_ui, (dim, sc) in zip(dcols, qual.dimension_scores.items()):
            col_ui.metric(dim, f"{sc}/100")

        if qual.penalty_breakdown:
            st.markdown("**Score Deductions**")
            pen_df = pd.DataFrame(
                [
                    {
                        "Dimension": p.dimension,
                        "Reason": p.reason,
                        "Points Deducted": p.points_deducted,
                    }
                    for p in qual.penalty_breakdown
                ]
            )
            st.dataframe(pen_df, width="stretch", hide_index=True)
        else:
            st.success("No quality deductions detected across completeness, uniqueness, consistency, or validity.")

    t_conf, t_pot, t_rec = st.tabs(
        [
            f":material/error: Confirmed Issues ({len(qual.confirmed_issues)})",
            f":material/warning: Potential Issues ({len(qual.potential_issues)})",
            f":material/lightbulb: Recommendations ({len(qual.recommendations)})",
        ]
    )

    with t_conf:
        if not qual.confirmed_issues:
            st.success("No confirmed data quality issues detected.", icon=":material/check_circle:")
        else:
            for issue in qual.confirmed_issues:
                _render_issue_card(issue)

    with t_pot:
        if not qual.potential_issues:
            st.success("No potential heuristic issues flagged.", icon=":material/check_circle:")
        else:
            for issue in qual.potential_issues:
                _render_issue_card(issue)

    with t_rec:
        for idx, rec in enumerate(qual.recommendations, start=1):
            st.markdown(f"{idx}. {rec}")
        if st.button("Open Data Cleaning Workspace", type="primary", icon=":material/cleaning_services:"):
            st.session_state["nav_page"] = "Data Cleaning"
            st.rerun()

