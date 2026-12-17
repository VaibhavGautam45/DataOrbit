"""
ui/pages/reports.py
-------------------
Professional 11-Section Report Generator & Export Hub (Markdown, PDF, CSV).
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from agent import agents
from core.insights import generate_grounded_ai_insights
from core.reporting import (
    build_report_payload,
    generate_markdown_report,
    generate_pdf_report,
    statistics_to_csv_bytes,
)
from ui.state import get_active_profile, get_active_quality, get_studio_chart_dir, record_session_history
from ui.theme import get_theme_mode, section_title


def render_reports_page() -> None:
    df: pd.DataFrame | None = st.session_state.get("df")
    if df is None:
        st.info("Load a dataset in **Data Upload** or **Dashboard** first.")
        return

    section_title(
        "Executive Report Generator",
        "11-section structured analytical report with Markdown, PDF (embedded charts), and CSV exports.",
    )

    result = st.session_state.get("result")
    prof = get_active_profile()
    qual = get_active_quality()
    dataset_name = st.session_state.get("file_name") or "Active Dataset"

    with st.container(border=True):
        c1, c2 = st.columns([3, 1])
        report_focus = c1.text_input(
            "Report focus / question",
            value=(result.get("user_question") if result else "Comprehensive dataset analysis and business insights."),
        )
        gen_btn = c2.button("Generate / Refresh Report", type="primary", icon=":material/summarize:", width="stretch")

    if gen_btn:
        with st.spinner("Building 11-section analytical report..."):
            plan = agents.fallback_analysis_plan(report_focus, df)
            stats = agents.compute_statistics(df, plan)
            chart_dir = get_studio_chart_dir()
            charts = (st.session_state.get("studio_charts") or []) or agents.create_charts(
                df, plan, chart_dir, profile=prof, theme=get_theme_mode()
            )
            llm_ins = None
            if agents.is_api_key_configured():
                try:
                    llm_ins = agents.get_llm(temperature=0.3)
                except Exception:  # noqa: BLE001
                    llm_ins = None

            bundle = generate_grounded_ai_insights(
                report_focus, df, stats, profile=prof, quality=qual, llm=llm_ins
            )
            insights_text = bundle.ai_narrative or bundle.markdown_summary
            exec_summary = (
                f"This analytical report evaluates '{dataset_name}' ({prof.total_rows:,} rows, "
                f"{prof.total_columns} columns, Data Quality Score {qual.quality_score}/100) "
                f"in response to: \"{report_focus}\"."
            )
            if llm_ins is not None:
                try:
                    md_from_agent = agents.run_report_agent(
                        report_focus,
                        stats,
                        insights_text,
                        charts,
                        dataset_name=dataset_name,
                        profile=prof,
                        quality=qual,
                        insights_bundle=bundle,
                        llm=llm_ins,
                    )
                    payload = build_report_payload(
                        question=report_focus,
                        dataset_name=dataset_name,
                        executive_summary=exec_summary,
                        statistics=stats,
                        charts=charts,
                        insights_text=insights_text,
                        profile=prof,
                        quality=qual,
                        insights_bundle=bundle,
                        model_name=agents.get_active_model_name(),
                    )
                    md_text = md_from_agent
                except Exception:  # noqa: BLE001
                    payload = build_report_payload(
                        question=report_focus,
                        dataset_name=dataset_name,
                        executive_summary=exec_summary,
                        statistics=stats,
                        charts=charts,
                        insights_text=insights_text,
                        profile=prof,
                        quality=qual,
                        insights_bundle=bundle,
                        model_name="Deterministic Fallback",
                    )
                    md_text = generate_markdown_report(payload)
            else:
                payload = build_report_payload(
                    question=report_focus,
                    dataset_name=dataset_name,
                    executive_summary=exec_summary,
                    statistics=stats,
                    charts=charts,
                    insights_text=insights_text,
                    profile=prof,
                    quality=qual,
                    insights_bundle=bundle,
                    model_name="Deterministic Engine",
                )
                md_text = generate_markdown_report(payload)

            st.session_state["result"] = {
                **(result or {}),
                "user_question": report_focus,
                "statistics": stats,
                "charts": charts,
                "insights": insights_text,
                "insights_bundle": bundle,
                "report_payload": payload,
                "report": md_text,
            }
            record_session_history(
                question=report_focus,
                answer=f"Generated 11-section report for {dataset_name}.",
                operation_type="report",
                calculation_method="Full deterministic + grounded report synthesis",
                report_markdown=md_text,
                model_name=payload.model_name,
            )
            st.rerun()

    result = st.session_state.get("result")
    if not result or not result.get("report"):
        st.info("Click **Generate / Refresh Report** above (or run the pipeline in **AI Analyst**) to create a full report.")
        return

    payload = result.get("report_payload")
    md_report = result.get("report", "")
    stats = result.get("statistics") or {}

    if payload is None:
        payload = build_report_payload(
            question=result.get("user_question", "Dataset Analysis"),
            dataset_name=dataset_name,
            executive_summary="Automated analytical summary.",
            statistics=stats,
            charts=result.get("charts") or [],
            insights_text=result.get("insights") or "",
            profile=prof,
            quality=qual,
            insights_bundle=result.get("insights_bundle"),
            model_name=agents.get_active_model_name(),
        )

    c_md, c_pdf, c_csv = st.columns(3)
    c_md.download_button(
        "Download Markdown (.md)",
        data=md_report,
        file_name="dataorbit_report.md",
        mime="text/markdown",
        type="primary",
        icon=":material/download:",
        width="stretch",
    )
    try:
        pdf_bytes = generate_pdf_report(payload)
        c_pdf.download_button(
            "Download PDF (.pdf)",
            data=pdf_bytes,
            file_name="dataorbit_report.pdf",
            mime="application/pdf",
            icon=":material/picture_as_pdf:",
            width="stretch",
        )
    except Exception as exc:  # noqa: BLE001
        c_pdf.error(f"PDF export unavailable: {exc}")

    c_csv.download_button(
        "Download Statistics (.csv)",
        data=statistics_to_csv_bytes(stats),
        file_name="dataorbit_statistics.csv",
        mime="text/csv",
        icon=":material/table_view:",
        width="stretch",
    )

    st.write("")
    with st.container(border=True):
        st.markdown(md_report)

