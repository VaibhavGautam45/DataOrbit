"""
ui/theme.py
-----------
Professional dark analytics dashboard styling and safe HTML helpers for DataOrbit.
"""

from __future__ import annotations

import streamlit as st

from core.validation import escape_html

DARK_THEME_CSS = """
<style>
.block-container {
    padding-top: 1.5rem;
    padding-bottom: 3rem;
    max-width: 1360px;
}
[data-testid="stAppDeployButton"], footer { display: none; }

/* Hero banner */
.do-hero {
    background: linear-gradient(135deg, #1E1B4B 0%, #0F172A 55%, #111827 100%);
    border: 1px solid #312E81;
    border-radius: 16px;
    padding: 1.65rem 2rem;
    color: #F8FAFC;
    margin-bottom: 1.25rem;
    box-shadow: 0 12px 32px -14px rgba(79, 70, 229, 0.45);
}
.do-eyebrow {
    display: inline-block;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #A5B4FC;
    background: rgba(99, 102, 241, 0.16);
    border: 1px solid rgba(165, 180, 252, 0.30);
    padding: 0.22rem 0.7rem;
    border-radius: 999px;
    margin-bottom: 0.75rem;
}
.do-hero-title {
    font-size: 1.9rem;
    font-weight: 700;
    line-height: 1.15;
    margin: 0 0 0.4rem 0;
    color: #F8FAFC;
}
.do-hero-title span { color: #818CF8; }
.do-hero-sub {
    font-size: 0.96rem;
    color: #CBD5E1;
    max-width: 820px;
    margin: 0;
}
.do-tags {
    margin-top: 0.95rem;
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
}
.do-tag {
    font-size: 0.76rem;
    font-weight: 500;
    color: #E2E8F0;
    background: rgba(30, 41, 59, 0.85);
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 0.2rem 0.6rem;
}

/* Section headings */
.do-section-title {
    font-size: 1.18rem;
    font-weight: 600;
    color: #F8FAFC;
    margin: 0.2rem 0 0.1rem 0;
}
.do-section-sub {
    font-size: 0.86rem;
    color: #94A3B8;
    margin-bottom: 0.85rem;
}

/* Metric cards */
[data-testid="stMetric"] {
    background: #111827;
    border: 1px solid #1E293B;
    border-radius: 12px;
    padding: 0.85rem 1rem;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.25);
}
[data-testid="stMetricLabel"] p {
    font-size: 0.74rem;
    font-weight: 600;
    color: #94A3B8;
    text-transform: uppercase;
    letter-spacing: 0.05em;
}
[data-testid="stMetricValue"] {
    font-size: 1.48rem;
    font-weight: 700;
    color: #F8FAFC;
}

/* Feature & info cards */
.do-card {
    background: #111827;
    border: 1px solid #1E293B;
    border-radius: 12px;
    padding: 1.05rem 1.2rem;
    height: 100%;
}
.do-card-step {
    font-size: 0.7rem;
    font-weight: 700;
    color: #818CF8;
    letter-spacing: 0.08em;
    text-transform: uppercase;
}
.do-card-title {
    font-size: 1rem;
    font-weight: 600;
    color: #F8FAFC;
    margin: 0.3rem 0 0.25rem 0;
}
.do-card-text {
    font-size: 0.86rem;
    color: #94A3B8;
    margin: 0;
}

/* Pipeline diagram */
.do-pipeline {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    flex-wrap: wrap;
    margin: 0.35rem 0 0.65rem 0;
}
.do-pipe-col {
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
}
.do-pipe-node {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    background: #0F172A;
    border: 1px solid #334155;
    border-radius: 9px;
    padding: 0.42rem 0.72rem;
    font-size: 0.8rem;
    font-weight: 600;
    color: #CBD5E1;
}
.do-pipe-node .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #475569;
    flex-shrink: 0;
}
.do-pipe-node.done {
    border-color: #6366F1;
    background: rgba(99, 102, 241, 0.16);
    color: #E0E7FF;
}
.do-pipe-node.done .dot {
    background: #22C55E;
    box-shadow: 0 0 0 3px rgba(34, 197, 94, 0.22);
}
.do-pipe-arrow {
    color: #64748B;
    font-size: 1rem;
}

/* Sidebar */
.do-brand {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    margin: 0.15rem 0 1rem 0;
}
.do-brand-logo {
    width: 38px;
    height: 38px;
    border-radius: 10px;
    background: linear-gradient(135deg, #6366F1, #22D3EE);
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 800;
    font-size: 0.95rem;
    color: #0F172A !important;
}
.do-brand-name { font-weight: 700; font-size: 1.02rem; color: #F8FAFC; line-height: 1.2; }
.do-brand-tag { font-size: 0.74rem; color: #94A3B8; }
.do-side-label {
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #64748B;
    margin: 0.75rem 0 0.35rem 0;
}
.do-pill {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    background: #0F172A;
    border: 1px solid #1E293B;
    border-radius: 8px;
    padding: 0.45rem 0.68rem;
    font-size: 0.81rem;
    margin-bottom: 0.4rem;
    color: #E2E8F0;
}
.do-pill .led { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.led.ok { background: #22C55E; box-shadow: 0 0 0 3px rgba(34, 197, 94, 0.2); }
.led.bad { background: #F59E0B; box-shadow: 0 0 0 3px rgba(245, 158, 11, 0.2); }
.do-pill .k { color: #94A3B8; margin-right: auto; }

/* Severity & status badges */
.do-badge {
    display: inline-block;
    font-size: 0.7rem;
    font-weight: 700;
    padding: 0.15rem 0.5rem;
    border-radius: 999px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
}
.do-badge-high { background: rgba(239, 68, 68, 0.18); color: #FCA5A5; border: 1px solid rgba(239, 68, 68, 0.4); }
.do-badge-medium { background: rgba(245, 158, 11, 0.18); color: #FCD34D; border: 1px solid rgba(245, 158, 11, 0.4); }
.do-badge-low { background: rgba(34, 211, 238, 0.15); color: #67E8F9; border: 1px solid rgba(34, 211, 238, 0.35); }
</style>
"""


def inject_theme() -> None:
    """Inject DataOrbit dark analytics theme CSS."""
    st.markdown(DARK_THEME_CSS, unsafe_allow_html=True)


def section_title(title: str, subtitle: str | None = None) -> None:
    """Render an HTML-escaped section heading."""
    safe_title = escape_html(title)
    html = f'<div class="do-section-title">{safe_title}</div>'
    if subtitle:
        html += f'<div class="do-section-sub">{escape_html(subtitle)}</div>'
    st.markdown(html, unsafe_allow_html=True)


def render_hero() -> None:
    """Render the DataOrbit platform header banner."""
    st.markdown(
        """
        <div class="do-hero">
            <div class="do-eyebrow">DataOrbit · AI-Powered Analytics Platform</div>
            <div class="do-hero-title">Data<span>Orbit</span> Intelligence Studio</div>
            <p class="do-hero-sub">
                Ingest multi-format datasets, profile distributions, audit data quality, clean safely
                with undo/reset, query in plain English without unsafe code execution, and export
                executive Markdown &amp; PDF reports.
            </p>
            <div class="do-tags">
                <span class="do-tag">CSV · TSV · XLSX · XLS · JSON</span>
                <span class="do-tag">9-Agent LangGraph Pipeline</span>
                <span class="do-tag">Zero-Eval Query Engine</span>
                <span class="do-tag">10 Chart Types</span>
                <span class="do-tag">Markdown &amp; PDF Reports</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

