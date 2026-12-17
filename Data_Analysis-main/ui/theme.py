"""
ui/theme.py
-----------
DataOrbit GlassDash-Inspired Liquid Glass Design System:
Deep emerald-charcoal frosted glass (Dark mode) & warm natural glass (Light mode),
with glowing KPI icon badges, pill trend tags, activity feed cards, and responsive layout.
"""

from __future__ import annotations

import streamlit as st

from core.validation import escape_html

LIGHT_TOKENS = {
    "bg": "#F3F0E8",
    "bg_secondary": "#FAF9F5",
    "card": "rgba(255, 255, 255, 0.84)",
    "card_solid": "#FFFFFF",
    "muted_surface": "#EAE7DE",
    "text": "#252820",
    "text_muted": "#777C70",
    "forest": "#4F9D7A",
    "sage": "#89977B",
    "gold": "#B6A58A",
    "terracotta": "#C77F62",
    "teal": "#5BB5AF",
    "border": "rgba(52, 56, 43, 0.12)",
    "glass": "rgba(255, 255, 255, 0.76)",
    "nav_active_bg": "rgba(79, 157, 122, 0.14)",
    "nav_active_border": "rgba(79, 157, 122, 0.45)",
    "nav_hover_bg": "rgba(137, 151, 123, 0.10)",
    "shadow": "0 12px 32px -14px rgba(37, 40, 32, 0.10)",
    "shadow_hover": "0 18px 38px -12px rgba(37, 40, 32, 0.16)",
    "success": "#3F8C6A",
    "warning": "#B77D32",
    "error": "#C2594B",
    "orb_core": (
        "radial-gradient(circle at 30% 26%, rgba(255,255,255,0.95), "
        "rgba(182,165,138,0.52) 36%, rgba(79,157,122,0.72) 72%, rgba(199,127,98,0.55) 100%)"
    ),
    "orb_halo": "radial-gradient(circle, rgba(79,157,122,0.26) 0%, rgba(199,127,98,0.12) 55%, transparent 74%)",
    "bg_mesh": (
        "radial-gradient(880px 520px at 28% 8%, rgba(79,157,122,0.12), transparent 60%), "
        "radial-gradient(760px 480px at 78% 72%, rgba(199,127,98,0.12), transparent 58%)"
    ),
}

DARK_TOKENS = {
    "bg": "#0E1713",
    "bg_secondary": "rgba(17, 29, 24, 0.86)",
    "card": "rgba(24, 38, 32, 0.68)",
    "card_solid": "#16231D",
    "muted_surface": "rgba(31, 48, 40, 0.72)",
    "text": "#F1F5F2",
    "text_muted": "#9AA8A0",
    "forest": "#4F9D7A",
    "sage": "#58B388",
    "gold": "#D6A85A",
    "terracotta": "#DF8B78",
    "teal": "#66C4BE",
    "border": "rgba(255, 255, 255, 0.09)",
    "glass": "rgba(24, 38, 32, 0.68)",
    "nav_active_bg": "rgba(255, 255, 255, 0.09)",
    "nav_active_border": "rgba(255, 255, 255, 0.16)",
    "nav_hover_bg": "rgba(255, 255, 255, 0.05)",
    "shadow": "0 16px 38px -14px rgba(0, 0, 0, 0.52)",
    "shadow_hover": "0 22px 44px -12px rgba(0, 0, 0, 0.68)",
    "success": "#58B388",
    "warning": "#D6A85A",
    "error": "#DF8B78",
    "orb_core": (
        "radial-gradient(circle at 28% 24%, rgba(241,245,242,0.52), "
        "rgba(88,179,136,0.55) 38%, rgba(102,196,190,0.45) 70%, rgba(223,139,120,0.48) 100%)"
    ),
    "orb_halo": "radial-gradient(circle, rgba(88,179,136,0.28) 0%, rgba(223,139,120,0.14) 55%, transparent 74%)",
    "bg_mesh": (
        "radial-gradient(780px 540px at 26% 18%, rgba(45, 118, 86, 0.28), transparent 62%), "
        "radial-gradient(640px 480px at 66% 74%, rgba(186, 98, 68, 0.16), transparent 60%), "
        "radial-gradient(520px 420px at 90% 18%, rgba(56, 138, 126, 0.16), transparent 58%)"
    ),
}


def get_theme_mode() -> str:
    """Return active theme mode ('dark' or 'light')."""
    mode = st.session_state.get("theme_mode", "dark")
    return "light" if mode == "light" else "dark"


def get_tokens() -> dict[str, str]:
    """Return active theme color tokens."""
    return LIGHT_TOKENS if get_theme_mode() == "light" else DARK_TOKENS


def build_theme_css(mode: str) -> str:
    """Generate complete CSS for the active DataOrbit Liquid Glass theme."""
    t = LIGHT_TOKENS if mode == "light" else DARK_TOKENS
    return f"""
<style>
:root {{
    --do-bg: {t["bg"]};
    --do-bg-2: {t["bg_secondary"]};
    --do-card: {t["card"]};
    --do-card-solid: {t["card_solid"]};
    --do-muted-surface: {t["muted_surface"]};
    --do-text: {t["text"]};
    --do-text-muted: {t["text_muted"]};
    --do-forest: {t["forest"]};
    --do-sage: {t["sage"]};
    --do-gold: {t["gold"]};
    --do-terracotta: {t["terracotta"]};
    --do-teal: {t["teal"]};
    --do-border: {t["border"]};
    --do-glass: {t["glass"]};
    --do-nav-active-bg: {t["nav_active_bg"]};
    --do-nav-active-border: {t["nav_active_border"]};
    --do-nav-hover-bg: {t["nav_hover_bg"]};
    --do-shadow: {t["shadow"]};
    --do-shadow-hover: {t["shadow_hover"]};
    --do-success: {t["success"]};
    --do-warning: {t["warning"]};
    --do-error: {t["error"]};
}}

html, body, [data-testid="stAppViewContainer"] {{
    background-color: var(--do-bg) !important;
    background-image: {t["bg_mesh"]} !important;
    background-attachment: fixed !important;
    color: var(--do-text) !important;
    overflow-x: hidden;
}}

[data-testid="stHeader"] {{
    background: transparent !important;
}}

[data-testid="stSidebar"] {{
    background: var(--do-bg-2) !important;
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
    border-right: 1px solid var(--do-border) !important;
}}

[data-testid="stSidebar"] * {{
    color: var(--do-text);
}}

.block-container {{
    padding-top: 1.25rem;
    padding-bottom: 3rem;
    max-width: 1400px;
}}

[data-testid="stAppDeployButton"], footer {{
    display: none !important;
}}

h1, h2, h3, h4, p, li, label, span {{
    color: var(--do-text);
}}

.stCaption, [data-testid="stCaptionContainer"] p {{
    color: var(--do-text-muted) !important;
}}

*:focus-visible {{
    outline: 2px solid var(--do-forest) !important;
    outline-offset: 2px !important;
}}

/* Top Dashboard Header */
.do-topbar-title {{
    font-size: 1.55rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    color: var(--do-text);
    margin: 0;
    line-height: 1.2;
}}
.do-topbar-sub {{
    font-size: 0.84rem;
    color: var(--do-text-muted);
    margin: 0.15rem 0 0 0;
}}

/* Glass KPI Cards (matching GlassDash reference) */
.do-kpi-card {{
    position: relative;
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    background: var(--do-card);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    border: 1px solid var(--do-border);
    border-radius: 18px;
    padding: 1.05rem 1.15rem;
    box-shadow: var(--do-shadow), inset 0 1px 0 rgba(255, 255, 255, 0.08);
    transition: transform 0.18s ease, box-shadow 0.18s ease;
    min-height: 118px;
}}
.do-kpi-card:hover {{
    transform: translateY(-2px);
    box-shadow: var(--do-shadow-hover);
}}
.do-kpi-label {{
    font-size: 0.69rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--do-text-muted);
    margin-bottom: 0.35rem;
}}
.do-kpi-value {{
    font-size: 1.72rem;
    font-weight: 700;
    letter-spacing: -0.02em;
    color: var(--do-text);
    line-height: 1.15;
    margin-bottom: 0.5rem;
}}
.do-kpi-pill {{
    display: inline-block;
    font-size: 0.7rem;
    font-weight: 700;
    padding: 0.16rem 0.52rem;
    border-radius: 999px;
}}
.do-kpi-pill.ok {{
    background: rgba(88, 179, 136, 0.16);
    color: var(--do-success);
}}
.do-kpi-pill.warn {{
    background: rgba(214, 168, 90, 0.16);
    color: var(--do-warning);
}}
.do-kpi-pill.bad {{
    background: rgba(223, 139, 120, 0.16);
    color: var(--do-error);
}}
.do-kpi-icon {{
    width: 38px;
    height: 38px;
    border-radius: 11px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1rem;
    font-weight: 700;
    flex-shrink: 0;
}}
.do-kpi-icon.emerald {{
    background: rgba(79, 157, 122, 0.18);
    color: var(--do-sage);
    box-shadow: 0 0 18px rgba(79, 157, 122, 0.28);
}}
.do-kpi-icon.gold {{
    background: rgba(214, 168, 90, 0.18);
    color: var(--do-gold);
    box-shadow: 0 0 18px rgba(214, 168, 90, 0.24);
}}
.do-kpi-icon.coral {{
    background: rgba(223, 139, 120, 0.18);
    color: var(--do-terracotta);
    box-shadow: 0 0 18px rgba(223, 139, 120, 0.24);
}}
.do-kpi-icon.teal {{
    background: rgba(102, 196, 190, 0.18);
    color: var(--do-teal);
    box-shadow: 0 0 18px rgba(102, 196, 190, 0.24);
}}

/* Activity / Insights Feed Rows */
.do-activity-row {{
    display: flex;
    align-items: center;
    gap: 0.78rem;
    padding: 0.62rem 0.25rem;
    border-bottom: 1px solid var(--do-border);
}}
.do-activity-row:last-child {{
    border-bottom: none;
}}
.do-act-badge {{
    width: 34px;
    height: 34px;
    border-radius: 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 0.75rem;
    font-weight: 700;
    color: #FFFFFF !important;
    flex-shrink: 0;
}}
.do-act-badge.emerald {{ background: linear-gradient(135deg, #4F9D7A, #3A7D5E); }}
.do-act-badge.gold {{ background: linear-gradient(135deg, #D6A85A, #B5863C); }}
.do-act-badge.coral {{ background: linear-gradient(135deg, #DF8B78, #C26854); }}
.do-act-badge.teal {{ background: linear-gradient(135deg, #66C4BE, #469B95); }}
.do-act-title {{
    font-size: 0.85rem;
    font-weight: 600;
    color: var(--do-text);
    line-height: 1.25;
}}
.do-act-sub {{
    font-size: 0.75rem;
    color: var(--do-text-muted);
    margin-top: 0.12rem;
}}

/* 3D Liquid Glass Hero (Empty State / Studio Banner) */
.do-hero {{
    position: relative;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 2rem;
    background: var(--do-card);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    border: 1px solid var(--do-border);
    border-radius: 22px;
    padding: 1.65rem 2rem;
    margin-bottom: 1.25rem;
    box-shadow: var(--do-shadow), inset 0 1px 0 rgba(255, 255, 255, 0.08);
    overflow: hidden;
}}
.do-hero-content {{ position: relative; z-index: 2; max-width: 780px; }}
.do-eyebrow {{
    display: inline-flex;
    align-items: center;
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: var(--do-sage);
    background: var(--do-muted-surface);
    border: 1px solid var(--do-border);
    padding: 0.25rem 0.75rem;
    border-radius: 999px;
    margin-bottom: 0.75rem;
}}
.do-hero-title {{
    font-size: clamp(1.6rem, 2.4vw, 2.15rem);
    font-weight: 700;
    letter-spacing: -0.02em;
    line-height: 1.15;
    margin: 0 0 0.45rem 0;
    color: var(--do-text);
}}
.do-hero-title span {{ color: var(--do-sage); }}
.do-hero-sub {{
    font-size: 0.95rem;
    line-height: 1.55;
    color: var(--do-text-muted);
    margin: 0;
}}
.do-tags {{
    margin-top: 0.95rem;
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
}}
.do-tag {{
    font-size: 0.73rem;
    font-weight: 600;
    color: var(--do-text);
    background: var(--do-muted-surface);
    border: 1px solid var(--do-border);
    border-radius: 10px;
    padding: 0.24rem 0.65rem;
}}

/* CSS 3D Organic Liquid Orb */
.do-orb-stage {{
    position: relative;
    width: 156px;
    height: 156px;
    flex-shrink: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    perspective: 720px;
}}
.do-orb-halo {{
    position: absolute;
    inset: -16px;
    background: {t["orb_halo"]};
    border-radius: 50%;
    filter: blur(8px);
}}
.do-orb-liquid {{
    position: relative;
    width: 128px;
    height: 128px;
    background: {t["orb_core"]};
    border: 1px solid rgba(255, 255, 255, 0.28);
    border-radius: 58% 42% 48% 52% / 44% 56% 44% 56%;
    box-shadow:
        inset -16px -18px 30px rgba(0, 0, 0, 0.25),
        inset 14px 14px 26px rgba(255, 255, 255, 0.34),
        0 18px 32px -14px rgba(0, 0, 0, 0.38);
    animation: doOrbFloat 8s ease-in-out infinite, doOrbMorph 12s ease-in-out infinite;
}}
.do-orb-liquid::after {{
    content: "";
    position: absolute;
    top: 16%;
    left: 20%;
    width: 34%;
    height: 20%;
    border-radius: 50%;
    background: radial-gradient(ellipse at center, rgba(255,255,255,0.70), transparent 72%);
    transform: rotate(-22deg);
}}
.do-orb-ring {{
    position: absolute;
    width: 150px;
    height: 52px;
    border-radius: 50%;
    border: 1px solid var(--do-border);
    transform: rotateX(68deg) rotateZ(-18deg);
    pointer-events: none;
}}

@keyframes doOrbFloat {{
    0%, 100% {{ transform: translateY(0px) rotateZ(0deg); }}
    50% {{ transform: translateY(-6px) rotateZ(3deg); }}
}}
@keyframes doOrbMorph {{
    0%, 100% {{ border-radius: 58% 42% 48% 52% / 44% 56% 44% 56%; }}
    50% {{ border-radius: 44% 56% 54% 46% / 56% 42% 58% 44%; }}
}}
@media (prefers-reduced-motion: reduce) {{
    .do-orb-liquid {{ animation: none !important; }}
    * {{ transition-duration: 0.01ms !important; }}
}}

/* Section headings */
.do-section-title {{
    font-size: 1.12rem;
    font-weight: 600;
    color: var(--do-text);
    margin: 0.1rem 0 0.08rem 0;
    letter-spacing: -0.01em;
}}
.do-section-sub {{
    font-size: 0.83rem;
    color: var(--do-text-muted);
    margin-bottom: 0.75rem;
}}

/* Frosted Glass Containers & Metrics */
[data-testid="stVerticalBlockBorderWrapper"] {{
    background: var(--do-card) !important;
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid var(--do-border) !important;
    border-radius: 18px !important;
    box-shadow: var(--do-shadow), inset 0 1px 0 rgba(255, 255, 255, 0.06);
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}}

[data-testid="stMetric"] {{
    background: var(--do-card) !important;
    backdrop-filter: blur(14px);
    border: 1px solid var(--do-border) !important;
    border-radius: 16px !important;
    padding: 0.9rem 1.05rem !important;
    box-shadow: var(--do-shadow);
}}

[data-testid="stMetricLabel"] p {{
    font-size: 0.7rem !important;
    font-weight: 700 !important;
    color: var(--do-text-muted) !important;
    text-transform: uppercase;
    letter-spacing: 0.06em;
}}
[data-testid="stMetricValue"] {{
    font-size: 1.48rem !important;
    font-weight: 700 !important;
    color: var(--do-text) !important;
}}

.do-card {{
    background: var(--do-card);
    backdrop-filter: blur(16px);
    border: 1px solid var(--do-border);
    border-radius: 18px;
    padding: 1.15rem 1.25rem;
    height: 100%;
    box-shadow: var(--do-shadow);
}}
.do-card-step {{
    font-size: 0.7rem;
    font-weight: 700;
    color: var(--do-sage);
    letter-spacing: 0.08em;
    text-transform: uppercase;
}}
.do-card-title {{
    font-size: 1.02rem;
    font-weight: 600;
    color: var(--do-text);
    margin: 0.28rem 0 0.25rem 0;
}}
.do-card-text {{
    font-size: 0.86rem;
    color: var(--do-text-muted);
    margin: 0;
    line-height: 1.5;
}}

/* Sidebar Navigation Buttons (GlassDash style, NO radio circles) */
[data-testid="stSidebar"] .do-nav-wrap .stButton > button {{
    justify-content: flex-start !important;
    text-align: left !important;
    padding: 0.48rem 0.8rem !important;
    border-radius: 12px !important;
    font-size: 0.86rem !important;
    margin-bottom: 0.14rem !important;
    box-shadow: none !important;
}}
[data-testid="stSidebar"] .do-nav-wrap .stButton > button[kind="secondary"] {{
    background: transparent !important;
    border: 1px solid transparent !important;
    color: var(--do-text-muted) !important;
    font-weight: 500 !important;
}}
[data-testid="stSidebar"] .do-nav-wrap .stButton > button[kind="secondary"]:hover {{
    background: var(--do-nav-hover-bg) !important;
    color: var(--do-text) !important;
    transform: none !important;
}}
[data-testid="stSidebar"] .do-nav-wrap .stButton > button[kind="primary"] {{
    background: var(--do-nav-active-bg) !important;
    border: 1px solid var(--do-nav-active-border) !important;
    border-left: 3px solid var(--do-sage) !important;
    color: var(--do-text) !important;
    font-weight: 600 !important;
}}
[data-testid="stSidebar"] .do-nav-wrap .stButton > button[kind="primary"] p,
[data-testid="stSidebar"] .do-nav-wrap .stButton > button[kind="primary"] span {{
    color: var(--do-text) !important;
}}

/* Buttons, Inputs, Uploader, Tabs */
.stButton > button, .stDownloadButton > button {{
    border-radius: 12px !important;
    border: 1px solid var(--do-border) !important;
    font-weight: 600 !important;
    transition: transform 0.15s ease, box-shadow 0.15s ease !important;
}}
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] {{
    background: linear-gradient(135deg, var(--do-forest), #3B7E60) !important;
    color: #FFFFFF !important;
    border-color: transparent !important;
}}
.stButton > button[kind="primary"] p, .stDownloadButton > button[kind="primary"] p {{
    color: #FFFFFF !important;
}}
.stButton > button[kind="secondary"], .stDownloadButton > button[kind="secondary"] {{
    background: var(--do-card) !important;
    color: var(--do-text) !important;
}}
.stButton > button:hover, .stDownloadButton > button:hover {{
    transform: translateY(-1px);
    box-shadow: var(--do-shadow);
}}

[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div {{
    background-color: var(--do-card-solid) !important;
    border-color: var(--do-border) !important;
    border-radius: 12px !important;
    color: var(--do-text) !important;
}}
input, textarea {{ color: var(--do-text) !important; }}

[data-testid="stFileUploaderDropzone"] {{
    background: var(--do-card) !important;
    border: 1.5px dashed var(--do-sage) !important;
    border-radius: 18px !important;
    padding: 1.25rem !important;
}}

.stTabs [data-baseweb="tab-list"] {{
    gap: 0.35rem;
    border-bottom: 1px solid var(--do-border);
}}
.stTabs [data-baseweb="tab"] {{
    border-radius: 12px 12px 0 0;
    color: var(--do-text-muted);
    font-weight: 600;
}}
.stTabs [aria-selected="true"] {{
    color: var(--do-text) !important;
    border-bottom: 2px solid var(--do-sage) !important;
}}

/* Pipeline diagram */
.do-pipeline {{
    display: flex;
    align-items: center;
    gap: 0.45rem;
    flex-wrap: wrap;
    margin: 0.35rem 0 0.65rem 0;
}}
.do-pipe-col {{ display: flex; flex-direction: column; gap: 0.35rem; }}
.do-pipe-node {{
    display: flex;
    align-items: center;
    gap: 0.45rem;
    background: var(--do-muted-surface);
    border: 1px solid var(--do-border);
    border-radius: 12px;
    padding: 0.42rem 0.75rem;
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--do-text-muted);
}}
.do-pipe-node .dot {{ width: 8px; height: 8px; border-radius: 50%; background: var(--do-gold); flex-shrink: 0; }}
.do-pipe-node.done {{ border-color: var(--do-sage); background: var(--do-nav-active-bg); color: var(--do-text); }}
.do-pipe-node.done .dot {{ background: var(--do-success); box-shadow: 0 0 0 3px rgba(88, 179, 136, 0.25); }}
.do-pipe-arrow {{ color: var(--do-text-muted); font-size: 1rem; }}

/* Sidebar Brand & Engine Cards */
.do-brand {{ display: flex; align-items: center; gap: 0.72rem; margin: 0.1rem 0 0.85rem 0; }}
.do-brand-logo {{
    width: 38px; height: 38px; border-radius: 12px;
    background: linear-gradient(135deg, #4F9D7A, #66C4BE);
    display: flex; align-items: center; justify-content: center;
    font-weight: 800; font-size: 0.92rem; color: #FFFFFF !important;
    box-shadow: 0 0 20px rgba(79, 157, 122, 0.40);
}}
.do-brand-name {{ font-weight: 700; font-size: 1.05rem; color: var(--do-text); line-height: 1.2; }}
.do-brand-tag {{ font-size: 0.72rem; color: var(--do-text-muted); }}
.do-side-label {{
    font-size: 0.66rem; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase;
    color: var(--do-text-muted); margin: 0.75rem 0 0.35rem 0;
}}
.do-pill {{
    display: flex; align-items: flex-start; gap: 0.5rem;
    background: var(--do-card); border: 1px solid var(--do-border); border-radius: 12px;
    padding: 0.46rem 0.68rem; font-size: 0.78rem; margin-bottom: 0.36rem; color: var(--do-text);
}}
.do-pill .led {{ width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; margin-top: 4px; }}
.led.ok {{ background: var(--do-success); }}
.led.warn {{ background: var(--do-warning); }}
.led.bad {{ background: var(--do-error); }}
.do-pill .k {{ color: var(--do-text-muted); white-space: nowrap; }}
.do-pill .v {{ margin-left: auto; text-align: right; font-weight: 600; word-break: break-word; overflow-wrap: anywhere; }}

.do-badge {{
    display: inline-block; font-size: 0.7rem; font-weight: 700;
    padding: 0.18rem 0.55rem; border-radius: 999px; text-transform: uppercase; letter-spacing: 0.04em;
}}
.do-badge-high {{ background: rgba(223, 139, 120, 0.18); color: var(--do-error); border: 1px solid rgba(223, 139, 120, 0.35); }}
.do-badge-medium {{ background: rgba(214, 168, 90, 0.18); color: var(--do-warning); border: 1px solid rgba(214, 168, 90, 0.35); }}
.do-badge-low {{ background: rgba(88, 179, 136, 0.18); color: var(--do-success); border: 1px solid rgba(88, 179, 136, 0.35); }}

@media (max-width: 768px) {{
    .do-hero {{ flex-direction: column; align-items: flex-start; padding: 1.25rem; }}
    .do-orb-stage {{ width: 104px; height: 104px; align-self: center; }}
    .do-orb-liquid {{ width: 88px; height: 88px; }}
    .do-orb-ring {{ width: 104px; height: 36px; }}
}}
</style>
"""


def inject_theme() -> None:
    """Inject the active Dark or Light DataOrbit Liquid Glass CSS."""
    st.markdown(build_theme_css(get_theme_mode()), unsafe_allow_html=True)


def section_title(title: str, subtitle: str | None = None) -> None:
    """Render an HTML-escaped section heading."""
    safe_title = escape_html(title)
    html = f'<div class="do-section-title">{safe_title}</div>'
    if subtitle:
        html += f'<div class="do-section-sub">{escape_html(subtitle)}</div>'
    st.markdown(html, unsafe_allow_html=True)


def render_kpi_card(
    label: str,
    value: str,
    badge_text: str,
    *,
    badge_tone: str = "ok",
    icon_glyph: str = "◈",
    icon_tone: str = "emerald",
) -> None:
    """Render a GlassDash-inspired glass KPI card with glowing icon badge."""
    st.markdown(
        f"""
        <div class="do-kpi-card">
            <div>
                <div class="do-kpi-label">{escape_html(label)}</div>
                <div class="do-kpi-value">{escape_html(value)}</div>
                <span class="do-kpi-pill {escape_html(badge_tone)}">{escape_html(badge_text)}</span>
            </div>
            <div class="do-kpi-icon {escape_html(icon_tone)}" aria-hidden="true">{escape_html(icon_glyph)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_hero() -> None:
    """Render the DataOrbit 3D liquid-glass hero header."""
    st.markdown(
        """
        <div class="do-hero" role="banner" aria-label="DataOrbit Workspace Header">
            <div class="do-hero-content">
                <div class="do-eyebrow">DataOrbit v1.0 · Intelligent Data Analytics Workspace</div>
                <div class="do-hero-title">Data<span>Orbit</span> Glass Studio</div>
                <p class="do-hero-sub">
                    Ingest multi-format datasets, inspect quality scores, clean non-destructively,
                    query in plain English without unsafe code execution, and export Markdown &amp; PDF reports.
                </p>
                <div class="do-tags">
                    <span class="do-tag">CSV · TSV · XLSX · XLS · JSON</span>
                    <span class="do-tag">9-Agent LangGraph</span>
                    <span class="do-tag">Zero-Eval Query Engine</span>
                    <span class="do-tag">10 Chart Types</span>
                </div>
            </div>
            <div class="do-orb-stage" aria-hidden="true">
                <div class="do-orb-halo"></div>
                <div class="do-orb-ring"></div>
                <div class="do-orb-liquid"></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
