"""Anthropic-inspired editorial design system for Streamlit and Plotly.

Palette & typographic direction:
- Warm alabaster canvas (#FAF9F5) and warm sand sidebar (#F0EEE6)
- Deep warm charcoal ink (#141413) with muted stone secondary copy (#5E5D59)
- Anthropic terracotta / clay primary accent (#C6613F / #D97757)
- Editorial serif display headings (Newsreader / Georgia) paired with crisp Inter UI
  and JetBrains Mono code/tabular telemetry
"""

from __future__ import annotations

import html
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import plotly.graph_objects as go
import streamlit as st

COLORS = {
    "canvas": "#FAF9F5",
    "subtle": "#F0EEE6",
    "surface": "#FFFFFF",
    "code_bg": "#F3F1E8",
    "ink_primary": "#141413",
    "ink_secondary": "#5E5D59",
    "ink_muted": "#87867F",
    "border": "#E5E2D8",
    "border_strong": "#CFCBC0",
    "clay": "#C6613F",
    "clay_hover": "#B05232",
    "clay_bright": "#D97757",
    "clay_soft": "#F8EDE8",
    "success": "#2A6F4E",
    "success_bg": "#EEF6F1",
    "success_border": "#C5E0D2",
    "warning": "#A15C18",
    "warning_bg": "#FCF5EA",
    "warning_border": "#EBD4B4",
    "error": "#B53D37",
    "error_bg": "#FBEFEE",
    "error_border": "#EBC9C7",
    "slate": "#52657A",
}

CalloutTone = Literal["neutral", "success", "warning", "error"]


@dataclass(frozen=True)
class KpiItem:
    label: str
    value: str
    subtext: str = ""
    tone: CalloutTone = "neutral"


_ANTHROPIC_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;1,6..72,400&display=swap');

:root {
    --an-canvas: #FAF9F5;
    --an-subtle: #F0EEE6;
    --an-surface: #FFFFFF;
    --an-code-bg: #F3F1E8;
    --an-ink: #141413;
    --an-ink-2: #5E5D59;
    --an-ink-3: #87867F;
    --an-border: #E5E2D8;
    --an-border-strong: #CFCBC0;
    --an-clay: #C6613F;
    --an-clay-hover: #B05232;
    --an-clay-soft: #F8EDE8;
    --an-success: #2A6F4E;
    --an-success-bg: #EEF6F1;
    --an-success-border: #C5E0D2;
    --an-warn: #A15C18;
    --an-warn-bg: #FCF5EA;
    --an-warn-border: #EBD4B4;
    --an-error: #B53D37;
    --an-error-bg: #FBEFEE;
    --an-error-border: #EBC9C7;
    --an-font-serif: 'Newsreader', Georgia, 'Times New Roman', serif;
    --an-font-sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    --an-font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace;
}

/* Base typography & calm reading canvas */
html, body, [class*="stAppViewContainer"] {
    font-family: var(--an-font-sans) !important;
    color: var(--an-ink);
    -webkit-font-smoothing: antialiased;
}

.stApp {
    background-color: var(--an-canvas);
}

/* Comfortable editorial content container */
.block-container {
    max-width: 1120px;
    padding-top: 2.25rem !important;
    padding-bottom: 4rem !important;
    padding-left: 2.5rem !important;
    padding-right: 2.5rem !important;
}

/* Hide noisy Streamlit chrome */
#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
header[data-testid="stHeader"] {
    background: rgba(250, 249, 245, 0.86);
    backdrop-filter: blur(8px);
}

/* Editorial serif headings with refined tracking */
h1, h2, h3, .an-serif {
    font-family: var(--an-font-serif) !important;
    color: var(--an-ink);
    letter-spacing: -0.02em;
}

h1 {
    font-size: 2.2rem !important;
    font-weight: 500 !important;
    line-height: 1.18 !important;
    margin-bottom: 0.35rem !important;
}

h2 {
    font-size: 1.55rem !important;
    font-weight: 500 !important;
    line-height: 1.25 !important;
    margin-top: 1.5rem !important;
    margin-bottom: 0.5rem !important;
}

h3 {
    font-size: 1.2rem !important;
    font-weight: 500 !important;
    line-height: 1.3 !important;
}

/* Body & Markdown prose legibility */
.stMarkdown p, .stMarkdown li {
    font-size: 0.965rem;
    line-height: 1.66;
    color: var(--an-ink);
}

.stMarkdown code {
    font-family: var(--an-font-mono) !important;
    font-size: 0.86em !important;
    background-color: var(--an-code-bg) !important;
    color: #2A2926 !important;
    padding: 0.14rem 0.38rem !important;
    border-radius: 5px !important;
    border: 1px solid #E8E4D8;
}

.stMarkdown pre {
    background-color: var(--an-code-bg) !important;
    border: 1px solid var(--an-border) !important;
    border-radius: 10px !important;
    padding: 1rem 1.15rem !important;
}

.stMarkdown pre code {
    background: transparent !important;
    border: none !important;
    padding: 0 !important;
    font-size: 0.86rem !important;
    line-height: 1.55 !important;
}

.stMarkdown blockquote {
    border-left: 3px solid var(--an-clay) !important;
    background: var(--an-subtle);
    padding: 0.65rem 1rem !important;
    border-radius: 0 8px 8px 0;
    color: var(--an-ink-2);
}

.stMarkdown table {
    width: 100%;
    border-collapse: collapse;
    margin: 1rem 0;
    font-size: 0.92rem;
    background: var(--an-surface);
    border: 1px solid var(--an-border);
    border-radius: 10px;
    overflow: hidden;
}

.stMarkdown th {
    background: var(--an-subtle);
    color: var(--an-ink-2);
    font-weight: 600;
    text-align: left;
    padding: 0.65rem 0.9rem;
    border-bottom: 1px solid var(--an-border);
}

.stMarkdown td {
    padding: 0.65rem 0.9rem;
    border-bottom: 1px solid #EFECE3;
    vertical-align: top;
}

/* Sidebar styling — warm Anthropic sand */
section[data-testid="stSidebar"] {
    background-color: var(--an-subtle) !important;
    border-right: 1px solid var(--an-border) !important;
}

section[data-testid="stSidebar"] [data-testid="stSidebarNavSeparator"] {
    border-color: var(--an-border) !important;
}

section[data-testid="stSidebar"] [data-testid="stNavSectionHeader"] {
    font-size: 0.72rem !important;
    font-weight: 600 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.08em !important;
    color: var(--an-ink-3) !important;
    padding-top: 0.75rem !important;
}

section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"] {
    border-radius: 8px !important;
    padding: 0.45rem 0.7rem !important;
    margin: 0.1rem 0 !important;
    transition: background-color 140ms ease, color 140ms ease;
}

section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"]:hover {
    background-color: rgba(20, 20, 19, 0.05) !important;
}

section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"][aria-current="page"] {
    background-color: var(--an-surface) !important;
    box-shadow: 0 1px 2px rgba(20, 20, 19, 0.06);
    border: 1px solid var(--an-border);
    font-weight: 600 !important;
}

/* Sidebar brand header */
.an-brand {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    padding: 0.35rem 0.25rem 0.9rem 0.25rem;
    margin-bottom: 0.5rem;
    border-bottom: 1px solid var(--an-border);
}

.an-brand-title {
    font-family: var(--an-font-serif);
    font-size: 1.25rem;
    font-weight: 500;
    color: var(--an-ink);
    line-height: 1.15;
    letter-spacing: -0.02em;
}

.an-brand-sub {
    font-size: 0.75rem;
    color: var(--an-ink-2);
    margin-top: 0.15rem;
}

.an-sidebar-footer {
    margin-top: 1.5rem;
    padding-top: 0.85rem;
    border-top: 1px solid var(--an-border);
    font-size: 0.76rem;
    color: var(--an-ink-2);
    line-height: 1.55;
}

.an-sidebar-footer code {
    font-family: var(--an-font-mono);
    font-size: 0.72rem;
    background: rgba(20, 20, 19, 0.05);
    padding: 0.1rem 0.3rem;
    border-radius: 4px;
}

/* Editorial page header */
.an-page-header {
    padding-bottom: 1.1rem;
    margin-bottom: 1.5rem;
    border-bottom: 1px solid var(--an-border);
}

.an-eyebrow {
    font-size: 0.74rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.09em;
    color: var(--an-clay);
    margin-bottom: 0.35rem;
}

.an-page-title {
    font-family: var(--an-font-serif);
    font-size: 2.25rem;
    font-weight: 500;
    color: var(--an-ink);
    line-height: 1.16;
    letter-spacing: -0.025em;
    margin: 0;
}

.an-page-subtitle {
    font-size: 0.98rem;
    color: var(--an-ink-2);
    line-height: 1.55;
    margin-top: 0.45rem;
    max-width: 68ch;
}

/* Editorial KPI strip */
.an-kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 0.9rem;
    margin: 0.25rem 0 1.4rem 0;
}

.an-kpi-card {
    background: var(--an-surface);
    border: 1px solid var(--an-border);
    border-radius: 12px;
    padding: 1.05rem 1.2rem;
    box-shadow: 0 1px 2px rgba(20, 20, 19, 0.03);
    transition: border-color 150ms ease;
}

.an-kpi-card:hover {
    border-color: var(--an-border-strong);
}

.an-kpi-label {
    font-size: 0.74rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: var(--an-ink-3);
    margin-bottom: 0.45rem;
}

.an-kpi-value {
    font-family: var(--an-font-serif);
    font-size: 1.8rem;
    font-weight: 500;
    color: var(--an-ink);
    line-height: 1.15;
    font-variant-numeric: tabular-nums;
}

.an-kpi-sub {
    font-size: 0.8rem;
    margin-top: 0.38rem;
    color: var(--an-ink-2);
}

.an-kpi-sub.tone-success { color: var(--an-success); font-weight: 500; }
.an-kpi-sub.tone-warning { color: var(--an-warn); font-weight: 500; }
.an-kpi-sub.tone-error { color: var(--an-error); font-weight: 500; }

/* Calm semantic callouts */
.an-callout {
    border-radius: 10px;
    padding: 0.9rem 1.1rem;
    margin: 0.75rem 0 1rem 0;
    border: 1px solid var(--an-border);
    background: var(--an-subtle);
    color: var(--an-ink);
    font-size: 0.93rem;
    line-height: 1.55;
}

.an-callout-title {
    font-weight: 600;
    margin-bottom: 0.2rem;
}

.an-callout.tone-success {
    background: var(--an-success-bg);
    border-color: var(--an-success-border);
    color: #1A4731;
}

.an-callout.tone-warning {
    background: var(--an-warn-bg);
    border-color: var(--an-warn-border);
    color: #6B3D0D;
}

.an-callout.tone-error {
    background: var(--an-error-bg);
    border-color: var(--an-error-border);
    color: #7D2622;
}

/* Buttons — tactile Anthropic terracotta primary & crisp paper secondary */
.stButton > button, .stDownloadButton > button {
    border-radius: 8px !important;
    font-family: var(--an-font-sans) !important;
    font-weight: 500 !important;
    font-size: 0.9rem !important;
    padding: 0.48rem 1rem !important;
    transition: background-color 150ms ease, border-color 150ms ease !important;
}

.stButton > button[kind="primary"] {
    background-color: var(--an-clay) !important;
    border: 1px solid var(--an-clay) !important;
    color: #FFFFFF !important;
    box-shadow: 0 1px 2px rgba(198, 97, 63, 0.22);
}

.stButton > button[kind="primary"]:hover {
    background-color: var(--an-clay-hover) !important;
    border-color: var(--an-clay-hover) !important;
}

.stButton > button[kind="secondary"], .stDownloadButton > button {
    background-color: var(--an-surface) !important;
    border: 1px solid var(--an-border) !important;
    color: var(--an-ink) !important;
}

.stButton > button[kind="secondary"]:hover, .stDownloadButton > button:hover {
    background-color: var(--an-subtle) !important;
    border-color: var(--an-border-strong) !important;
}

/* Native Streamlit metrics refined to match paper cards */
div[data-testid="stMetric"] {
    background-color: var(--an-surface);
    border: 1px solid var(--an-border);
    border-radius: 12px;
    padding: 0.9rem 1.1rem;
    box-shadow: 0 1px 2px rgba(20, 20, 19, 0.03);
}

div[data-testid="stMetric"] label[data-testid="stMetricLabel"] {
    font-size: 0.75rem !important;
    font-weight: 600 !important;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--an-ink-3) !important;
}

div[data-testid="stMetric"] div[data-testid="stMetricValue"] {
    font-family: var(--an-font-serif) !important;
    font-weight: 500 !important;
    font-variant-numeric: tabular-nums;
    color: var(--an-ink) !important;
}

/* Bordered containers as crisp paper cards */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: var(--an-surface);
    border: 1px solid var(--an-border) !important;
    border-radius: 12px !important;
    box-shadow: 0 1px 2px rgba(20, 20, 19, 0.025);
}

/* Tabs — terracotta active underline, calm typography */
button[data-baseweb="tab"] {
    font-family: var(--an-font-sans) !important;
    font-weight: 500 !important;
    font-size: 0.92rem !important;
    color: var(--an-ink-2) !important;
    padding: 0.55rem 0.9rem !important;
}

button[data-baseweb="tab"][aria-selected="true"] {
    color: var(--an-ink) !important;
    font-weight: 600 !important;
}

div[data-baseweb="tab-highlight"] {
    background-color: var(--an-clay) !important;
    height: 2px !important;
}

/* Expanders — subtle warm surfaces */
details[data-testid="stExpander"] {
    background-color: var(--an-surface) !important;
    border: 1px solid var(--an-border) !important;
    border-radius: 10px !important;
}

details[data-testid="stExpander"] summary {
    font-weight: 500;
    color: var(--an-ink);
}

/* Question metadata breadcrumb & rationale cards */
.an-meta-strip {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.8rem;
    color: var(--an-ink-2);
    margin-bottom: 0.85rem;
}

.an-meta-tag {
    background: var(--an-subtle);
    border: 1px solid var(--an-border);
    border-radius: 6px;
    padding: 0.16rem 0.52rem;
    font-weight: 500;
    color: var(--an-ink);
}

.an-meta-id {
    font-family: var(--an-font-mono);
    font-size: 0.76rem;
    color: var(--an-ink-3);
}

.an-rationale-card {
    border-radius: 10px;
    padding: 0.95rem 1.15rem;
    margin-bottom: 0.65rem;
    border: 1px solid var(--an-border);
    background: var(--an-surface);
}

.an-rationale-card.is-correct {
    background: var(--an-success-bg);
    border-color: var(--an-success-border);
    border-left: 3px solid var(--an-success);
}

.an-rationale-card.is-wrong-choice {
    background: var(--an-error-bg);
    border-color: var(--an-error-border);
    border-left: 3px solid var(--an-error);
}

.an-rationale-header {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 0.75rem;
    font-weight: 600;
    font-size: 0.95rem;
    color: var(--an-ink);
    margin-bottom: 0.35rem;
}

.an-rationale-badge {
    font-size: 0.72rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    white-space: nowrap;
}

.an-rationale-badge.badge-correct { color: var(--an-success); }
.an-rationale-badge.badge-wrong { color: var(--an-error); }
.an-rationale-badge.badge-neutral { color: var(--an-ink-3); }

/* Simulator live exam bar */
.an-exam-bar {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.85rem;
    margin-bottom: 0.5rem;
}

.an-exam-pill {
    background: var(--an-surface);
    border: 1px solid var(--an-border);
    border-radius: 10px;
    padding: 0.75rem 1rem;
}

.an-exam-pill.tone-warning {
    background: var(--an-warn-bg);
    border-color: var(--an-warn-border);
}

.an-exam-pill.tone-error {
    background: var(--an-error-bg);
    border-color: var(--an-error-border);
}

.an-exam-pill-label {
    font-size: 0.72rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: var(--an-ink-3);
}

.an-exam-pill-value {
    font-family: var(--an-font-mono);
    font-size: 1.35rem;
    font-weight: 500;
    font-variant-numeric: tabular-nums;
    color: var(--an-ink);
    margin-top: 0.2rem;
}

/* Study guide comfortable reading column */
.an-prose-wrap {
    max-width: 78ch;
}

/* Progress bar terracotta accent */
div[data-testid="stProgress"] > div > div > div > div {
    background-color: var(--an-clay) !important;
}

/* Clean dividers */
hr {
    border-color: var(--an-border) !important;
    margin: 1.5rem 0 !important;
}

/* Radio & checkbox spacing */
div[role="radiogroup"] label, div[data-testid="stCheckbox"] label {
    padding: 0.22rem 0.1rem;
    line-height: 1.5;
}
</style>
"""


def inject_anthropic_theme() -> None:
    """Inject Anthropic editorial typography, warm surfaces, and component styles."""
    st.markdown(_ANTHROPIC_CSS, unsafe_allow_html=True)


def render_brand_sidebar() -> None:
    """Render a minimalist Anthropic-inspired brand header and blueprint footer in the sidebar."""
    with st.sidebar:
        st.markdown(
            """
            <div class="an-brand">
                <svg width="26" height="26" viewBox="0 0 28 28" fill="none" aria-hidden="true">
                    <rect width="28" height="28" rx="7" fill="#C6613F"/>
                    <path d="M14 5.5V22.5M5.5 14H22.5M8 8L20 20M20 8L8 20"
                          stroke="#FAF9F5" stroke-width="2.1" stroke-linecap="round"/>
                </svg>
                <div>
                    <div class="an-brand-title">CCDV-F Prep</div>
                    <div class="an-brand-sub">Version 1.1 · Post-Dec 7</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_sidebar_blueprint_footer() -> None:
    """Render concise exam baseline reference at the bottom of the sidebar."""
    with st.sidebar:
        st.markdown(
            """
            <div class="an-sidebar-footer">
                <strong>Blueprint Baseline</strong><br/>
                <code>70 Q</code> (60 scored + 10 unscored)<br/>
                <code>120 min</code> · <code>≤ 103s/Q</code> pace<br/>
                <code>720</code> pass · <code>800+</code> target
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_page_header(
    title: str,
    subtitle: str,
    *,
    eyebrow: str | None = None,
) -> None:
    """Render an editorial serif page header with optional category eyebrow."""
    eyebrow_html = f'<div class="an-eyebrow">{html.escape(eyebrow)}</div>' if eyebrow else ""
    st.markdown(
        f"""
        <div class="an-page-header">
            {eyebrow_html}
            <h1 class="an-page-title">{html.escape(title)}</h1>
            <div class="an-page-subtitle">{html.escape(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_row(items: Sequence[KpiItem]) -> None:
    """Render a clean row of editorial KPI cards with serif tabular figures."""
    cards: list[str] = []
    for item in items:
        sub_html = ""
        if item.subtext:
            tone_cls = f" tone-{item.tone}" if item.tone != "neutral" else ""
            sub_html = f'<div class="an-kpi-sub{tone_cls}">{html.escape(item.subtext)}</div>'
        cards.append(
            f"""
            <div class="an-kpi-card">
                <div class="an-kpi-label">{html.escape(item.label)}</div>
                <div class="an-kpi-value">{html.escape(item.value)}</div>
                {sub_html}
            </div>
            """
        )
    st.markdown(f'<div class="an-kpi-grid">{"".join(cards)}</div>', unsafe_allow_html=True)


def render_callout(
    body: str,
    *,
    title: str | None = None,
    tone: CalloutTone = "neutral",
) -> None:
    """Render a calm, paper-styled semantic callout."""
    title_html = f'<div class="an-callout-title">{html.escape(title)}</div>' if title else ""
    tone_cls = f" tone-{tone}" if tone != "neutral" else ""
    st.markdown(
        f"""
        <div class="an-callout{tone_cls}">
            {title_html}
            <div>{html.escape(body)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def apply_anthropic_plotly_theme(fig: go.Figure, *, height: int = 360) -> go.Figure:
    """Apply consistent Anthropic editorial styling to Plotly figures."""
    fig.update_layout(
        paper_bgcolor=COLORS["surface"],
        plot_bgcolor=COLORS["surface"],
        font={
            "family": "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
            "size": 13,
            "color": COLORS["ink_primary"],
        },
        height=height,
        hoverlabel={
            "bgcolor": COLORS["ink_primary"],
            "font_color": COLORS["canvas"],
            "bordercolor": COLORS["ink_primary"],
            "font_family": "Inter, sans-serif",
        },
        xaxis={
            "gridcolor": COLORS["subtle"],
            "linecolor": COLORS["border"],
            "tickfont": {"color": COLORS["ink_secondary"]},
            "title_font": {"color": COLORS["ink_secondary"], "size": 12},
            "zeroline": False,
        },
        yaxis={
            "gridcolor": COLORS["subtle"],
            "linecolor": COLORS["border"],
            "tickfont": {"color": COLORS["ink_secondary"]},
            "title_font": {"color": COLORS["ink_secondary"], "size": 12},
            "zeroline": False,
        },
    )
    return fig
