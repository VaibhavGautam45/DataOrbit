"""
core/reporting.py
-----------------
Professional Report Generator supporting:
- Structured Markdown reports (all 11 required sections)
- Professional PDF reports via ReportLab (with embedded chart images & tables)
- CSV exports for tabular statistical summaries and query results
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from core.data_quality import DataQualityReport
from core.insights import InsightsBundle
from core.profiling import DatasetProfile


@dataclass
class ReportPayload:
    """Complete data structure for generating Markdown and PDF reports."""

    title: str
    question: str
    dataset_name: str
    generated_at: str
    model_name: str
    executive_summary: str
    profile: Optional[DatasetProfile]
    quality: Optional[DataQualityReport]
    statistics: Dict[str, Any]
    charts: List[Dict[str, str]]
    insights_text: str
    insights_bundle: Optional[InsightsBundle] = None
    methodology_notes: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)
    conclusion: str = ""


def format_statistics_markdown(stats: Dict[str, Any]) -> str:
    """Render deterministic statistics dictionary into clean Markdown tables."""
    lines = ["| Metric | Value |", "|---|---|"]
    lines.append(f"| Rows | {stats.get('row_count', '-'):,} |" if isinstance(stats.get("row_count"), int) else f"| Rows | {stats.get('row_count', '-')} |")
    lines.append(f"| Columns | {stats.get('column_count', '-')} |")

    missing = stats.get("missing_values") or {}
    missing_str = ", ".join(f"{k}: {v}" for k, v in list(missing.items())[:10]) if missing else "None"
    lines.append(f"| Missing values | {missing_str} |")

    md = "\n".join(lines)

    unique_counts = stats.get("categorical_unique_counts") or {}
    if unique_counts:
        md += "\n\n**Distinct Value Counts (Exact)**\n\n"
        md += "| Column | Unique Values |\n|---|---|\n"
        for col, count in list(unique_counts.items())[:20]:
            md += f"| {col} | {count:,} |\n"

    numeric_summary = stats.get("numeric_summary") or {}
    if numeric_summary:
        md += "\n\n**Numeric Summary**\n\n"
        md += "| Column | Mean | Median | Min | Max |\n|---|---|---|---|---|\n"
        for col, s in list(numeric_summary.items())[:20]:
            md += f"| {col} | {s['mean']} | {s['median']} | {s['min']} | {s['max']} |\n"

    grouped = stats.get("grouped_summary")
    if grouped and grouped.get("data"):
        md += f"\n\n**Grouped Summary: {grouped['metric_column']} by {grouped['groupby_column']}**\n\n"
        md += "| Group | Sum | Mean | Count |\n|---|---|---|---|\n"
        for group_name, row in list(grouped["data"].items())[:15]:
            md += f"| {group_name} | {row['sum']} | {row['mean']} | {row['count']} |\n"

    return md


def build_report_payload(
    *,
    question: str,
    dataset_name: str,
    executive_summary: str,
    statistics: Dict[str, Any],
    charts: List[Dict[str, str]],
    insights_text: str,
    profile: Optional[DatasetProfile] = None,
    quality: Optional[DataQualityReport] = None,
    insights_bundle: Optional[InsightsBundle] = None,
    model_name: str = "Groq LLM",
) -> ReportPayload:
    """Assemble a complete ReportPayload with sensible deterministic defaults."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    methodology = [
        "Multi-format schema validation and deterministic dataset profiling (Pandas).",
        "Non-destructive Data Quality assessment across completeness, uniqueness, consistency, and validity.",
        "Zero-eval constrained analytical execution and exact Pandas aggregation.",
        "Evidence-grounded insight synthesis separating observed facts from hypotheses.",
    ]

    recs: List[str] = []
    if insights_bundle and insights_bundle.recommendations:
        recs.extend(insights_bundle.recommendations)
    if quality and quality.recommendations:
        for r in quality.recommendations:
            if r not in recs:
                recs.append(r)
    if not recs:
        recs.append("Monitor key metrics periodically and validate anomalies before operational decisions.")

    lims: List[str] = []
    if insights_bundle and insights_bundle.limitations:
        lims.extend(insights_bundle.limitations)
    else:
        lims.append("Findings reflect the active snapshot of the dataset; correlation does not imply causation.")

    rows = statistics.get("row_count", profile.total_rows if profile else "-")
    cols = statistics.get("column_count", profile.total_columns if profile else "-")
    q_score = f"{quality.quality_score}/100 ({quality.grade})" if quality else "Not evaluated"

    conclusion = (
        f"This analysis examined {rows:,} record(s) across {cols} column(s) in '{dataset_name}' "
        f"(Data Quality: {q_score}) to address \"{question}\". "
        "All numerical figures were computed directly from the active dataset via deterministic Pandas operations."
    ) if isinstance(rows, int) else (
        f"This analysis examined '{dataset_name}' to address \"{question}\" using deterministic calculations."
    )

    return ReportPayload(
        title="DataOrbit Analytical Report",
        question=question,
        dataset_name=dataset_name or "Active Dataset",
        generated_at=now,
        model_name=model_name,
        executive_summary=executive_summary,
        profile=profile,
        quality=quality,
        statistics=statistics,
        charts=charts or [],
        insights_text=insights_text or "No insights generated.",
        insights_bundle=insights_bundle,
        methodology_notes=methodology,
        recommendations=recs[:6],
        limitations=lims[:5],
        conclusion=conclusion,
    )


def generate_markdown_report(payload: ReportPayload) -> str:
    """Generate a full 11-section Markdown analytical report."""
    p = payload.profile
    q = payload.quality

    # 2. Dataset Information
    if p:
        dataset_info_md = (
            f"- **Dataset:** {payload.dataset_name}\n"
            f"- **Rows:** {p.total_rows:,} | **Columns:** {p.total_columns:,}\n"
            f"- **Column Breakdown:** {len(p.numeric_columns)} numeric, {len(p.categorical_columns)} categorical, "
            f"{len(p.datetime_columns)} datetime, {len(p.boolean_columns)} boolean\n"
            f"- **Missing Cells:** {p.missing_cells:,} ({p.missing_percentage:.2f}%) | "
            f"**Duplicate Rows:** {p.duplicate_rows:,} ({p.duplicate_percentage:.2f}%)\n"
            f"- **Memory Usage:** {p.memory_usage_display}"
        )
    else:
        dataset_info_md = (
            f"- **Dataset:** {payload.dataset_name}\n"
            f"- **Rows:** {payload.statistics.get('row_count', '-')} | "
            f"**Columns:** {payload.statistics.get('column_count', '-')}"
        )

    # 3. Data Quality Assessment
    if q:
        quality_lines = [
            f"**Overall Quality Score:** {q.quality_score}/100 ({q.grade})",
            "",
            "| Dimension | Score |",
            "|---|---|",
        ]
        for dim, sc in q.dimension_scores.items():
            quality_lines.append(f"| {dim} | {sc}/100 |")
        if q.confirmed_issues:
            quality_lines.append("\n**Confirmed Issues:**")
            for issue in q.confirmed_issues:
                quality_lines.append(
                    f"- [{issue.severity.upper()}] **{issue.title}** ({issue.affected_records:,} records): {issue.description}"
                )
        if q.potential_issues:
            quality_lines.append("\n**Potential Issues:**")
            for issue in q.potential_issues:
                quality_lines.append(
                    f"- [{issue.severity.upper()}] **{issue.title}** ({issue.affected_records:,} records): {issue.description}"
                )
        quality_md = "\n".join(quality_lines)
    else:
        quality_md = "Data quality diagnostics were not attached to this run."

    # 4. Methodology
    methodology_md = "\n".join(f"- {m}" for m in payload.methodology_notes)

    # 6. Visualizations
    charts_md = (
        "\n".join(f"- **{c.get('title', 'Chart')}** (`{Path(c['path']).name if c.get('path') else ''}`)" for c in payload.charts)
        if payload.charts
        else "No charts were generated for this request."
    )

    # 7. Key Findings
    if payload.insights_bundle and payload.insights_bundle.structured_insights:
        findings_md = "\n".join(
            f"- **{ins.headline}**: {ins.fact_statement}"
            for ins in payload.insights_bundle.structured_insights
        )
    else:
        findings_md = payload.insights_text

    # 9. Recommendations
    recs_md = "\n".join(f"- {r}" for r in payload.recommendations)

    # 10. Limitations
    lims_md = "\n".join(f"- {l}" for l in payload.limitations)

    return f"""# {payload.title}

**Question:** {payload.question}  
**Dataset:** {payload.dataset_name}  
**Generated:** {payload.generated_at}  
**Analytical Engine:** DataOrbit ({payload.model_name})

---

## 1. Executive Summary
{payload.executive_summary}

## 2. Dataset Information
{dataset_info_md}

## 3. Data Quality Assessment
{quality_md}

## 4. Methodology
{methodology_md}

## 5. Statistical Analysis
{format_statistics_markdown(payload.statistics)}

## 6. Visualizations
{charts_md}

## 7. Key Findings
{findings_md}

## 8. Business Insights
{payload.insights_text}

## 9. Recommendations
{recs_md}

## 10. Limitations
{lims_md}

## 11. Conclusion
{payload.conclusion}
"""


def _pdf_escape(text: Any) -> str:
    """Escape XML special characters for ReportLab Paragraph markup."""
    s = str(text or "")
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def generate_pdf_report(payload: ReportPayload) -> bytes:
    """
    Render a formatted multi-section PDF report (with embedded chart images
    and statistical tables) using ReportLab and return raw PDF bytes.
    """
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        Image as RLImage,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=payload.title,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DO_Title", parent=styles["Title"], fontSize=18, textColor=colors.HexColor("#1E1B4B"), spaceAfter=6
    )
    meta_style = ParagraphStyle(
        "DO_Meta", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569"), spaceAfter=12
    )
    h2_style = ParagraphStyle(
        "DO_H2", parent=styles["Heading2"], fontSize=12.5, textColor=colors.HexColor("#312E81"), spaceBefore=10, spaceAfter=5
    )
    body_style = ParagraphStyle(
        "DO_Body", parent=styles["Normal"], fontSize=9.5, leading=13.5, textColor=colors.HexColor("#0F172A"), spaceAfter=6
    )

    def make_table(data: List[List[str]], col_widths: Optional[List[float]] = None) -> Table:
        tbl = Table(data, colWidths=col_widths, hAlign="LEFT")
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#312E81")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        return tbl

    story: List[Any] = [
        Paragraph(_pdf_escape(payload.title), title_style),
        Paragraph(
            f"<b>Question:</b> {_pdf_escape(payload.question)}<br/>"
            f"<b>Dataset:</b> {_pdf_escape(payload.dataset_name)} &nbsp;|&nbsp; "
            f"<b>Generated:</b> {_pdf_escape(payload.generated_at)} &nbsp;|&nbsp; "
            f"<b>Model:</b> {_pdf_escape(payload.model_name)}",
            meta_style,
        ),
    ]

    # 1. Executive Summary
    story.append(Paragraph("1. Executive Summary", h2_style))
    story.append(Paragraph(_pdf_escape(payload.executive_summary), body_style))

    # 2. Dataset Information
    story.append(Paragraph("2. Dataset Information", h2_style))
    if payload.profile:
        p = payload.profile
        ds_rows = [
            ["Metric", "Value"],
            ["Filename", payload.dataset_name],
            ["Rows / Columns", f"{p.total_rows:,} / {p.total_columns:,}"],
            ["Numeric / Categorical / Datetime", f"{len(p.numeric_columns)} / {len(p.categorical_columns)} / {len(p.datetime_columns)}"],
            ["Missing Cells", f"{p.missing_cells:,} ({p.missing_percentage:.2f}%)"],
            ["Duplicate Rows", f"{p.duplicate_rows:,} ({p.duplicate_percentage:.2f}%)"],
            ["Memory Usage", p.memory_usage_display],
        ]
    else:
        ds_rows = [
            ["Metric", "Value"],
            ["Filename", payload.dataset_name],
            ["Rows", str(payload.statistics.get("row_count", "-"))],
            ["Columns", str(payload.statistics.get("column_count", "-"))],
        ]
    story.append(make_table(ds_rows, col_widths=[2.3 * inch, 4.7 * inch]))
    story.append(Spacer(1, 8))

    # 3. Data Quality Assessment
    story.append(Paragraph("3. Data Quality Assessment", h2_style))
    if payload.quality:
        q = payload.quality
        story.append(Paragraph(f"<b>Score:</b> {q.quality_score}/100 ({_pdf_escape(q.grade)})", body_style))
        q_rows = [["Dimension", "Score"]] + [[dim, f"{sc}/100"] for dim, sc in q.dimension_scores.items()]
        story.append(make_table(q_rows, col_widths=[2.3 * inch, 1.5 * inch]))
        for issue in (q.confirmed_issues + q.potential_issues)[:6]:
            story.append(
                Paragraph(
                    f"&bull; [{issue.status.upper()} - {issue.severity.upper()}] <b>{_pdf_escape(issue.title)}</b>: {_pdf_escape(issue.description)}",
                    body_style,
                )
            )
    else:
        story.append(Paragraph("Data quality metrics not attached.", body_style))

    # 4. Methodology
    story.append(Paragraph("4. Methodology", h2_style))
    for m in payload.methodology_notes:
        story.append(Paragraph(f"&bull; {_pdf_escape(m)}", body_style))

    # 5. Statistical Analysis
    story.append(Paragraph("5. Statistical Analysis", h2_style))
    num_summary = payload.statistics.get("numeric_summary") or {}
    if num_summary:
        num_rows = [["Column", "Mean", "Median", "Min", "Max"]]
        for col, s in list(num_summary.items())[:12]:
            num_rows.append([str(col)[:24], str(s["mean"]), str(s["median"]), str(s["min"]), str(s["max"])])
        story.append(make_table(num_rows, col_widths=[2.2 * inch, 1.2 * inch, 1.2 * inch, 1.2 * inch, 1.2 * inch]))
        story.append(Spacer(1, 8))
    grouped = payload.statistics.get("grouped_summary")
    if grouped and grouped.get("data"):
        g_rows = [[str(grouped["groupby_column"])[:24], "Sum", "Mean", "Count"]]
        for k, v in list(grouped["data"].items())[:10]:
            g_rows.append([str(k)[:24], str(v["sum"]), str(v["mean"]), str(v["count"])])
        story.append(make_table(g_rows, col_widths=[2.5 * inch, 1.5 * inch, 1.5 * inch, 1.5 * inch]))
        story.append(Spacer(1, 8))

    # 6. Visualizations (embed PNGs where files exist)
    story.append(Paragraph("6. Visualizations", h2_style))
    embedded_count = 0
    for chart in payload.charts:
        c_path = chart.get("path")
        c_title = chart.get("title", "Chart")
        if c_path and Path(c_path).exists():
            story.append(Paragraph(f"<b>{_pdf_escape(c_title)}</b>", body_style))
            try:
                img = RLImage(c_path, width=6.2 * inch, height=3.6 * inch, kind="proportional")
                story.append(img)
                story.append(Spacer(1, 6))
                embedded_count += 1
            except Exception:  # noqa: BLE001
                story.append(Paragraph(f"(Chart file could not be embedded: {_pdf_escape(c_title)})", body_style))
    if embedded_count == 0:
        story.append(Paragraph("No chart images available for embedding.", body_style))

    # 7. Key Findings
    story.append(Paragraph("7. Key Findings", h2_style))
    if payload.insights_bundle and payload.insights_bundle.structured_insights:
        for ins in payload.insights_bundle.structured_insights:
            story.append(Paragraph(f"&bull; <b>{_pdf_escape(ins.headline)}:</b> {_pdf_escape(ins.fact_statement)}", body_style))
    else:
        for line in payload.insights_text.splitlines():
            if line.strip():
                story.append(Paragraph(_pdf_escape(line.strip()), body_style))

    # 8. Business Insights
    story.append(Paragraph("8. Business Insights", h2_style))
    for line in payload.insights_text.splitlines():
        if line.strip():
            story.append(Paragraph(_pdf_escape(line.strip()), body_style))

    # 9. Recommendations
    story.append(Paragraph("9. Recommendations", h2_style))
    for r in payload.recommendations:
        story.append(Paragraph(f"&bull; {_pdf_escape(r)}", body_style))

    # 10. Limitations
    story.append(Paragraph("10. Limitations", h2_style))
    for l in payload.limitations:
        story.append(Paragraph(f"&bull; {_pdf_escape(l)}", body_style))

    # 11. Conclusion
    story.append(Paragraph("11. Conclusion", h2_style))
    story.append(Paragraph(_pdf_escape(payload.conclusion), body_style))

    doc.build(story)
    return buffer.getvalue()


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Export any DataFrame to UTF-8 CSV bytes."""
    return df.to_csv(index=False).encode("utf-8")


def statistics_to_csv_bytes(statistics: Dict[str, Any]) -> bytes:
    """Flatten numeric and grouped statistics into a downloadable CSV."""
    frames: List[pd.DataFrame] = []
    num_summary = statistics.get("numeric_summary") or {}
    if num_summary:
        num_df = pd.DataFrame(num_summary).T.reset_index().rename(columns={"index": "column"})
        num_df.insert(0, "section", "numeric_summary")
        frames.append(num_df)
    grouped = statistics.get("grouped_summary")
    if grouped and grouped.get("data"):
        grp_df = pd.DataFrame(grouped["data"]).T.reset_index().rename(columns={"index": grouped["groupby_column"]})
        grp_df.insert(0, "section", f"grouped_{grouped['metric_column']}_by_{grouped['groupby_column']}")
        frames.append(grp_df)
    if not frames:
        summary_df = pd.DataFrame(
            [{"row_count": statistics.get("row_count", 0), "column_count": statistics.get("column_count", 0)}]
        )
        return summary_df.to_csv(index=False).encode("utf-8")
    combined = pd.concat(frames, ignore_index=True, sort=False)
    return combined.to_csv(index=False).encode("utf-8")

