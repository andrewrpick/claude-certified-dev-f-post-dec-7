"""Anthropic-inspired editorial design system for Streamlit and Plotly (Light & Dark modes).

Light palette:
- Warm alabaster canvas (#FAF9F5), warm sand sidebar (#F0EEE6), paper cards (#FFFFFF)
- Deep charcoal ink (#141413), secondary stone (#4E4D49), terracotta accent (#C6613F)

Dark palette:
- Claude warm charcoal canvas (#1F1E1D), obsidian sidebar (#191817), elevated cards (#262624)
- Warm parchment ink (#FAF9F5), soft stone (#C5C2B8), terracotta accent (#D97757)
"""

from __future__ import annotations

import html
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import plotly.graph_objects as go
import streamlit as st

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
LOGO_LIGHT_PATH = ASSETS_DIR / "logo.svg"
LOGO_DARK_PATH = ASSETS_DIR / "logo_dark.svg"
DARK_MODE_KEY = "an_dark_mode"

ThemeMode = Literal["light", "dark"]
CalloutTone = Literal["neutral", "success", "warning", "error"]

LIGHT_COLORS: dict[str, str] = {
    "canvas": "#FAF9F5",
    "header_bg": "rgba(250, 249, 245, 0.92)",
    "subtle": "#F0EEE6",
    "surface": "#FFFFFF",
    "surface_hover": "#F4F2EA",
    "input_bg": "#FFFFFF",
    "code_bg": "#F3F1E8",
    "code_ink": "#262522",
    "ink_primary": "#141413",
    "ink_secondary": "#4E4D49",
    "ink_muted": "#6E6D68",
    "nav_link": "#3B3A37",
    "nav_hover": "rgba(20, 20, 19, 0.06)",
    "footer_bg": "rgba(255, 255, 255, 0.65)",
    "border": "#E5E2D8",
    "border_strong": "#CFCBC0",
    "row_divider": "#EFECE3",
    "clay": "#C6613F",
    "clay_hover": "#B05232",
    "clay_text": "#FFFFFF",
    "success": "#246445",
    "success_bg": "#EEF6F1",
    "success_border": "#C5E0D2",
    "success_ink": "#1A4731",
    "warning": "#945212",
    "warning_bg": "#FCF5EA",
    "warning_border": "#EBD4B4",
    "warning_ink": "#6B3D0D",
    "error": "#A8352F",
    "error_bg": "#FBEFEE",
    "error_border": "#EBC9C7",
    "error_ink": "#7D2622",
    "slate": "#4B5E73",
    "shadow": "rgba(20, 20, 19, 0.04)",
}

DARK_COLORS: dict[str, str] = {
    "canvas": "#1F1E1D",
    "header_bg": "rgba(31, 30, 29, 0.92)",
    "subtle": "#191817",
    "surface": "#262624",
    "surface_hover": "#302F2C",
    "input_bg": "#2B2A27",
    "code_bg": "#2C2B28",
    "code_ink": "#EFECE3",
    "ink_primary": "#FAF9F5",
    "ink_secondary": "#C9C6BC",
    "ink_muted": "#9B988E",
    "nav_link": "#D5D2C8",
    "nav_hover": "rgba(250, 249, 245, 0.07)",
    "footer_bg": "rgba(38, 38, 36, 0.85)",
    "border": "#3A3935",
    "border_strong": "#525049",
    "row_divider": "#32312E",
    "clay": "#D97757",
    "clay_hover": "#E3886A",
    "clay_text": "#191817",
    "success": "#5EC290",
    "success_bg": "#1C2F26",
    "success_border": "#2F5442",
    "success_ink": "#BEEAD3",
    "warning": "#E3A35D",
    "warning_bg": "#33271B",
    "warning_border": "#59432B",
    "warning_ink": "#F4D6B2",
    "error": "#E3726B",
    "error_bg": "#352020",
    "error_border": "#5C3533",
    "error_ink": "#F6C8C5",
    "slate": "#7C97B2",
    "shadow": "rgba(0, 0, 0, 0.25)",
}

COLORS = LIGHT_COLORS


@dataclass(frozen=True)
class KpiItem:
    label: str
    value: str
    subtext: str = ""
    tone: CalloutTone = "neutral"


def get_theme_mode() -> ThemeMode:
    """Return active UI mode ('light' or 'dark') from Streamlit session state."""
    return "dark" if bool(st.session_state.get(DARK_MODE_KEY, False)) else "light"


def get_colors() -> dict[str, str]:
    """Return the active Anthropic color token map for the current mode."""
    return DARK_COLORS if get_theme_mode() == "dark" else LIGHT_COLORS


def compact_html(markup: str) -> str:
    """Strip per-line indentation so Markdown never turns HTML into an indented code block."""
    return "".join(line.strip() for line in markup.splitlines() if line.strip())


def _build_theme_css(mode: ThemeMode) -> str:
    c = DARK_COLORS if mode == "dark" else LIGHT_COLORS
    color_scheme = "dark" if mode == "dark" else "light"
    # Invert Glide Data Grid canvas gently in dark mode so st.dataframe harmonizes cleanly
    df_dark_rule = (
        """
        div[data-testid="stDataFrame"] {
            filter: invert(0.88) hue-rotate(180deg);
            border-radius: 10px;
            overflow: hidden;
            border: 1px solid #C5C2B8;
        }
        """
        if mode == "dark"
        else ""
    )

    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;1,6..72,400&display=swap');

:root {{
    color-scheme: {color_scheme};
    --an-canvas: {c["canvas"]};
    --an-header-bg: {c["header_bg"]};
    --an-subtle: {c["subtle"]};
    --an-surface: {c["surface"]};
    --an-surface-hover: {c["surface_hover"]};
    --an-input-bg: {c["input_bg"]};
    --an-code-bg: {c["code_bg"]};
    --an-code-ink: {c["code_ink"]};
    --an-ink: {c["ink_primary"]};
    --an-ink-2: {c["ink_secondary"]};
    --an-ink-3: {c["ink_muted"]};
    --an-nav-link: {c["nav_link"]};
    --an-nav-hover: {c["nav_hover"]};
    --an-footer-bg: {c["footer_bg"]};
    --an-border: {c["border"]};
    --an-border-strong: {c["border_strong"]};
    --an-row-divider: {c["row_divider"]};
    --an-clay: {c["clay"]};
    --an-clay-hover: {c["clay_hover"]};
    --an-clay-text: {c["clay_text"]};
    --an-success: {c["success"]};
    --an-success-bg: {c["success_bg"]};
    --an-success-border: {c["success_border"]};
    --an-success-ink: {c["success_ink"]};
    --an-warn: {c["warning"]};
    --an-warn-bg: {c["warning_bg"]};
    --an-warn-border: {c["warning_border"]};
    --an-warn-ink: {c["warning_ink"]};
    --an-error: {c["error"]};
    --an-error-bg: {c["error_bg"]};
    --an-error-border: {c["error_border"]};
    --an-error-ink: {c["error_ink"]};
    --an-shadow: {c["shadow"]};
    --an-font-serif: 'Newsreader', Georgia, 'Times New Roman', serif;
    --an-font-sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    --an-font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace;
}}

html, body, [class*="stAppViewContainer"] {{
    font-family: var(--an-font-sans) !important;
    color: var(--an-ink) !important;
    -webkit-font-smoothing: antialiased;
}}

.stApp {{
    background-color: var(--an-canvas) !important;
    color: var(--an-ink) !important;
}}

.block-container {{
    max-width: 1120px;
    padding-top: 3.75rem !important;
    padding-bottom: 4rem !important;
    padding-left: 2.5rem !important;
    padding-right: 2.5rem !important;
}}

#MainMenu {{ visibility: hidden; }}
footer {{ visibility: hidden; }}
header[data-testid="stHeader"] {{
    background: var(--an-header-bg) !important;
    backdrop-filter: blur(8px);
    color: var(--an-ink) !important;
}}

header[data-testid="stHeader"] button,
header[data-testid="stHeader"] svg {{
    color: var(--an-ink-2) !important;
    fill: currentColor;
}}

/* Editorial serif headings */
h1, h2, h3, .an-serif {{
    font-family: var(--an-font-serif) !important;
    color: var(--an-ink) !important;
    letter-spacing: -0.02em;
}}

h1 {{
    font-size: 2.2rem !important;
    font-weight: 500 !important;
    line-height: 1.18 !important;
    margin-bottom: 0.35rem !important;
}}

h2 {{
    font-size: 1.55rem !important;
    font-weight: 500 !important;
    line-height: 1.25 !important;
    margin-top: 1.5rem !important;
    margin-bottom: 0.5rem !important;
}}

h3 {{
    font-size: 1.2rem !important;
    font-weight: 500 !important;
    line-height: 1.3 !important;
}}

.stMarkdown p, .stMarkdown li, .stMarkdown span, .stMarkdown strong {{
    color: var(--an-ink);
}}

.stMarkdown p, .stMarkdown li {{
    font-size: 0.965rem;
    line-height: 1.66;
}}

.stMarkdown a {{
    color: var(--an-clay) !important;
}}

[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{
    color: var(--an-ink-2) !important;
    font-size: 0.85rem !important;
}}

label, [data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] p {{
    color: var(--an-ink) !important;
}}

.stMarkdown code {{
    font-family: var(--an-font-mono) !important;
    font-size: 0.86em !important;
    background-color: var(--an-code-bg) !important;
    color: var(--an-code-ink) !important;
    padding: 0.14rem 0.38rem !important;
    border-radius: 5px !important;
    border: 1px solid var(--an-border);
}}

.stMarkdown pre {{
    background-color: var(--an-code-bg) !important;
    border: 1px solid var(--an-border) !important;
    border-radius: 10px !important;
    padding: 1rem 1.15rem !important;
}}

.stMarkdown pre code {{
    background: transparent !important;
    border: none !important;
    padding: 0 !important;
    color: var(--an-code-ink) !important;
    font-size: 0.86rem !important;
    line-height: 1.55 !important;
}}

.stMarkdown blockquote {{
    border-left: 3px solid var(--an-clay) !important;
    background: var(--an-subtle);
    padding: 0.65rem 1rem !important;
    border-radius: 0 8px 8px 0;
    color: var(--an-ink-2);
}}

.stMarkdown table {{
    width: 100%;
    border-collapse: collapse;
    margin: 1rem 0;
    font-size: 0.92rem;
    background: var(--an-surface);
    border: 1px solid var(--an-border);
    border-radius: 10px;
    overflow: hidden;
}}

.stMarkdown th {{
    background: var(--an-subtle);
    color: var(--an-ink-2);
    font-weight: 600;
    text-align: left;
    padding: 0.65rem 0.9rem;
    border-bottom: 1px solid var(--an-border);
}}

.stMarkdown td {{
    padding: 0.65rem 0.9rem;
    border-bottom: 1px solid var(--an-row-divider);
    color: var(--an-ink);
    vertical-align: top;
}}

/* Sidebar */
section[data-testid="stSidebar"] {{
    background-color: var(--an-subtle) !important;
    border-right: 1px solid var(--an-border) !important;
    color: var(--an-ink) !important;
}}

section[data-testid="stSidebar"] [data-testid="stSidebarNavSeparator"] {{
    border-color: var(--an-border) !important;
}}

section[data-testid="stSidebar"] [data-testid="stNavSectionHeader"],
section[data-testid="stSidebar"] [data-testid="stNavSectionHeader"] span {{
    font-size: 0.72rem !important;
    font-weight: 600 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.08em !important;
    color: var(--an-ink-3) !important;
    padding-top: 0.65rem !important;
}}

section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"],
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"] span,
section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"] p {{
    color: var(--an-nav-link) !important;
    font-size: 0.92rem !important;
    font-weight: 500 !important;
}}

section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"] {{
    border-radius: 8px !important;
    padding: 0.45rem 0.75rem !important;
    margin: 0.1rem 0 !important;
    transition: background-color 140ms ease, color 140ms ease;
}}

section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"]:hover {{
    background-color: var(--an-nav-hover) !important;
}}

section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"]:hover span {{
    color: var(--an-ink) !important;
}}

section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"][aria-current="page"] {{
    background-color: var(--an-surface) !important;
    box-shadow: 0 1px 2px var(--an-shadow);
    border: 1px solid var(--an-border);
}}

section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"][aria-current="page"] span {{
    color: var(--an-ink) !important;
    font-weight: 600 !important;
}}

.an-sidebar-footer {{
    margin-top: 0.85rem;
    padding: 0.85rem 0.9rem;
    border: 1px solid var(--an-border);
    border-radius: 10px;
    background: var(--an-footer-bg);
    font-size: 0.78rem;
    color: var(--an-ink-2);
    line-height: 1.65;
}}

.an-sidebar-footer strong {{
    color: var(--an-ink);
    font-weight: 600;
}}

.an-sidebar-footer code {{
    font-family: var(--an-font-mono);
    font-size: 0.74rem;
    color: var(--an-ink);
    background: var(--an-subtle);
    border: 1px solid var(--an-border);
    padding: 0.08rem 0.32rem;
    border-radius: 4px;
}}

/* Editorial page header */
.an-page-header {{
    padding-bottom: 1.1rem;
    margin-bottom: 1.5rem;
    border-bottom: 1px solid var(--an-border);
}}

.an-eyebrow {{
    font-size: 0.74rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.09em;
    color: var(--an-clay);
    margin-bottom: 0.4rem;
}}

.an-page-title {{
    font-family: var(--an-font-serif);
    font-size: 2.25rem;
    font-weight: 500;
    color: var(--an-ink);
    line-height: 1.18;
    letter-spacing: -0.025em;
    margin: 0;
}}

.an-page-subtitle {{
    font-size: 0.98rem;
    color: var(--an-ink-2);
    line-height: 1.55;
    margin-top: 0.45rem;
    max-width: 68ch;
}}

/* Editorial KPI strip */
.an-kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.9rem;
    margin: 0.25rem 0 1.5rem 0;
}}

@media (max-width: 900px) {{
    .an-kpi-grid {{
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
    }}
}}

.an-kpi-card {{
    background: var(--an-surface);
    border: 1px solid var(--an-border);
    border-radius: 12px;
    padding: 1.05rem 1.2rem;
    box-shadow: 0 1px 2px var(--an-shadow);
    transition: border-color 150ms ease;
}}

.an-kpi-card:hover {{
    border-color: var(--an-border-strong);
}}

.an-kpi-label {{
    font-size: 0.73rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: var(--an-ink-3);
    margin-bottom: 0.45rem;
}}

.an-kpi-value {{
    font-family: var(--an-font-serif);
    font-size: 1.85rem;
    font-weight: 500;
    color: var(--an-ink);
    line-height: 1.15;
    font-variant-numeric: tabular-nums;
}}

.an-kpi-sub {{
    font-size: 0.81rem;
    margin-top: 0.4rem;
    color: var(--an-ink-2);
}}

.an-kpi-sub.tone-success {{ color: var(--an-success); font-weight: 500; }}
.an-kpi-sub.tone-warning {{ color: var(--an-warn); font-weight: 500; }}
.an-kpi-sub.tone-error {{ color: var(--an-error); font-weight: 500; }}

/* Calm semantic callouts */
.an-callout {{
    border-radius: 10px;
    padding: 0.9rem 1.1rem;
    margin: 0.75rem 0 1rem 0;
    border: 1px solid var(--an-border);
    background: var(--an-subtle);
    color: var(--an-ink);
    font-size: 0.93rem;
    line-height: 1.55;
}}

.an-callout-title {{
    font-weight: 600;
    margin-bottom: 0.2rem;
}}

.an-callout.tone-success {{
    background: var(--an-success-bg);
    border-color: var(--an-success-border);
    color: var(--an-success-ink);
}}

.an-callout.tone-warning {{
    background: var(--an-warn-bg);
    border-color: var(--an-warn-border);
    color: var(--an-warn-ink);
}}

.an-callout.tone-error {{
    background: var(--an-error-bg);
    border-color: var(--an-error-border);
    color: var(--an-error-ink);
}}

/* Buttons */
.stButton > button, .stDownloadButton > button {{
    border-radius: 8px !important;
    font-family: var(--an-font-sans) !important;
    font-weight: 500 !important;
    font-size: 0.9rem !important;
    padding: 0.48rem 1rem !important;
    transition: background-color 150ms ease, border-color 150ms ease !important;
}}

.stButton > button[kind="primary"] {{
    background-color: var(--an-clay) !important;
    border: 1px solid var(--an-clay) !important;
    color: var(--an-clay-text) !important;
    box-shadow: 0 1px 2px var(--an-shadow);
}}

.stButton > button[kind="primary"] p,
.stButton > button[kind="primary"] span {{
    color: var(--an-clay-text) !important;
}}

.stButton > button[kind="primary"]:hover {{
    background-color: var(--an-clay-hover) !important;
    border-color: var(--an-clay-hover) !important;
}}

.stButton > button[kind="secondary"], .stDownloadButton > button {{
    background-color: var(--an-surface) !important;
    border: 1px solid var(--an-border) !important;
    color: var(--an-ink) !important;
}}

.stButton > button[kind="secondary"] p,
.stButton > button[kind="secondary"] span,
.stDownloadButton > button p,
.stDownloadButton > button span {{
    color: var(--an-ink) !important;
}}

.stButton > button[kind="secondary"]:hover, .stDownloadButton > button:hover {{
    background-color: var(--an-surface-hover) !important;
    border-color: var(--an-border-strong) !important;
}}

/* Form controls (inputs, selectboxes, multiselects, textareas, file uploader) */
div[data-baseweb="select"],
div[data-baseweb="select"] > div,
div[data-baseweb="select"] > div > div,
div[data-baseweb="input"],
div[data-baseweb="input"] > div,
div[data-baseweb="base-input"],
div[data-baseweb="base-input"] > div,
textarea,
input[type="text"] {{
    background-color: var(--an-input-bg) !important;
    color: var(--an-ink) !important;
    border-color: var(--an-border) !important;
}}

input::placeholder,
textarea::placeholder,
div[data-baseweb="select"] [aria-hidden="true"] {{
    color: var(--an-ink-3) !important;
    opacity: 1 !important;
}}

div[data-baseweb="select"] span,
div[data-baseweb="select"] input,
div[data-baseweb="select"] svg {{
    color: var(--an-ink) !important;
    fill: var(--an-ink-2) !important;
}}

div[data-baseweb="popover"] > div,
ul[role="listbox"] {{
    background-color: var(--an-surface) !important;
    color: var(--an-ink) !important;
    border: 1px solid var(--an-border) !important;
}}

ul[role="listbox"] li {{
    color: var(--an-ink) !important;
}}

ul[role="listbox"] li:hover {{
    background-color: var(--an-surface-hover) !important;
}}

section[data-testid="stFileUploaderDropzone"] {{
    background-color: var(--an-input-bg) !important;
    border-color: var(--an-border) !important;
    color: var(--an-ink) !important;
}}

section[data-testid="stFileUploaderDropzone"] span,
section[data-testid="stFileUploaderDropzone"] small {{
    color: var(--an-ink-2) !important;
}}

/* Bordered containers as crisp paper/charcoal cards */
div[data-testid="stVerticalBlockBorderWrapper"],
div[data-testid="stVerticalBlockBorderWrapper"] > div {{
    background-color: var(--an-surface);
    border-color: var(--an-border) !important;
    border-radius: 12px !important;
    box-shadow: 0 1px 2px var(--an-shadow);
}}

/* Tabs */
button[data-baseweb="tab"],
button[data-baseweb="tab"] p {{
    font-family: var(--an-font-sans) !important;
    font-weight: 500 !important;
    font-size: 0.92rem !important;
    color: var(--an-ink-2) !important;
}}

button[data-baseweb="tab"] {{
    padding: 0.55rem 0.9rem !important;
}}

button[data-baseweb="tab"][aria-selected="true"],
button[data-baseweb="tab"][aria-selected="true"] p {{
    color: var(--an-ink) !important;
    font-weight: 600 !important;
}}

div[data-baseweb="tab-highlight"] {{
    background-color: var(--an-clay) !important;
    height: 2px !important;
}}

/* Expanders */
details[data-testid="stExpander"] {{
    background-color: var(--an-surface) !important;
    border: 1px solid var(--an-border) !important;
    border-radius: 10px !important;
}}

details[data-testid="stExpander"] summary,
details[data-testid="stExpander"] summary p {{
    font-weight: 500;
    color: var(--an-ink) !important;
}}

/* Question metadata breadcrumb & rationale cards */
.an-meta-strip {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.82rem;
    color: var(--an-ink-2);
    margin-bottom: 0.85rem;
}}

.an-meta-tag {{
    background: var(--an-subtle);
    border: 1px solid var(--an-border);
    border-radius: 6px;
    padding: 0.16rem 0.52rem;
    font-weight: 500;
    color: var(--an-ink);
}}

.an-meta-id {{
    font-family: var(--an-font-mono);
    font-size: 0.76rem;
    color: var(--an-ink-3);
}}

.an-rationale-card {{
    border-radius: 10px;
    padding: 0.95rem 1.15rem;
    margin-bottom: 0.65rem;
    border: 1px solid var(--an-border);
    background: var(--an-surface);
    color: var(--an-ink);
}}

.an-rationale-card.is-correct {{
    background: var(--an-success-bg);
    border-color: var(--an-success-border);
    border-left: 3px solid var(--an-success);
    color: var(--an-success-ink);
}}

.an-rationale-card.is-wrong-choice {{
    background: var(--an-error-bg);
    border-color: var(--an-error-border);
    border-left: 3px solid var(--an-error);
    color: var(--an-error-ink);
}}

.an-rationale-header {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 0.75rem;
    font-weight: 600;
    font-size: 0.95rem;
    color: var(--an-ink);
    margin-bottom: 0.35rem;
}}

.an-rationale-badge {{
    font-size: 0.72rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    white-space: nowrap;
}}

.an-rationale-badge.badge-correct {{ color: var(--an-success); }}
.an-rationale-badge.badge-wrong {{ color: var(--an-error); }}
.an-rationale-badge.badge-neutral {{ color: var(--an-ink-3); }}

/* Simulator live exam bar */
.an-exam-bar {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.85rem;
    margin-bottom: 0.5rem;
}}

.an-exam-pill {{
    background: var(--an-surface);
    border: 1px solid var(--an-border);
    border-radius: 10px;
    padding: 0.75rem 1rem;
}}

.an-exam-pill.tone-warning {{
    background: var(--an-warn-bg);
    border-color: var(--an-warn-border);
}}

.an-exam-pill.tone-error {{
    background: var(--an-error-bg);
    border-color: var(--an-error-border);
}}

.an-exam-pill-label {{
    font-size: 0.72rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: var(--an-ink-3);
}}

.an-exam-pill-value {{
    font-family: var(--an-font-mono);
    font-size: 1.35rem;
    font-weight: 500;
    font-variant-numeric: tabular-nums;
    color: var(--an-ink);
    margin-top: 0.2rem;
}}

/* Progress bar terracotta accent */
div[data-testid="stProgress"] > div > div > div > div {{
    background-color: var(--an-clay) !important;
}}

hr {{
    border-color: var(--an-border) !important;
    margin: 1.5rem 0 !important;
}}

div[role="radiogroup"] label,
div[role="radiogroup"] label p,
div[data-testid="stCheckbox"] label,
div[data-testid="stCheckbox"] label p {{
    padding: 0.16rem 0.05rem;
    line-height: 1.5;
    color: var(--an-ink) !important;
}}

{df_dark_rule}
</style>
"""


def inject_anthropic_theme() -> None:
    """Inject Anthropic editorial typography, surfaces, and high-contrast CSS for active mode."""
    st.html(_build_theme_css(get_theme_mode()))


def render_brand_sidebar() -> None:
    """Place the mode-appropriate SVG wordmark at the very top of the sidebar via st.logo."""
    logo = LOGO_DARK_PATH if get_theme_mode() == "dark" else LOGO_LIGHT_PATH
    if logo.exists():
        st.logo(str(logo), size="large")


def render_sidebar_controls() -> None:
    """Render the Light/Dark mode toggle and Blueprint Baseline card in the sidebar."""
    with st.sidebar:
        st.toggle("Dark mode", key=DARK_MODE_KEY)
        st.markdown(
            compact_html(
                """
                <div class="an-sidebar-footer">
                    <strong>Blueprint Baseline</strong><br/>
                    <code>70 Q</code> (60 scored + 10 unscored)<br/>
                    <code>120 min</code> · <code>≤ 103s/Q</code> pace<br/>
                    <code>720</code> pass · <code>800+</code> target
                </div>
                """
            ),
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
        compact_html(
            f"""
            <div class="an-page-header">
                {eyebrow_html}
                <h1 class="an-page-title">{html.escape(title)}</h1>
                <div class="an-page-subtitle">{html.escape(subtitle)}</div>
            </div>
            """
        ),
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
            f'<div class="an-kpi-card">'
            f'<div class="an-kpi-label">{html.escape(item.label)}</div>'
            f'<div class="an-kpi-value">{html.escape(item.value)}</div>'
            f"{sub_html}"
            f"</div>"
        )
    grid_cols = max(1, min(4, len(items)))
    grid_style = f"grid-template-columns: repeat({grid_cols}, minmax(0, 1fr));"
    st.markdown(
        f'<div class="an-kpi-grid" style="{grid_style}">{"".join(cards)}</div>',
        unsafe_allow_html=True,
    )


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
        compact_html(
            f"""
            <div class="an-callout{tone_cls}">
                {title_html}
                <div>{html.escape(body)}</div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def apply_anthropic_plotly_theme(fig: go.Figure, *, height: int = 360) -> go.Figure:
    """Apply consistent Anthropic editorial styling to Plotly figures for active Light/Dark mode."""
    c = get_colors()
    fig.update_layout(
        paper_bgcolor=c["surface"],
        plot_bgcolor=c["surface"],
        font={
            "family": "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
            "size": 13,
            "color": c["ink_primary"],
        },
        height=height,
        hoverlabel={
            "bgcolor": c["ink_primary"],
            "font_color": c["canvas"],
            "bordercolor": c["ink_primary"],
            "font_family": "Inter, sans-serif",
        },
        xaxis={
            "gridcolor": c["border"],
            "linecolor": c["border_strong"],
            "tickfont": {"color": c["ink_secondary"]},
            "title_font": {"color": c["ink_secondary"], "size": 12},
            "zeroline": False,
        },
        yaxis={
            "gridcolor": c["border"],
            "linecolor": c["border_strong"],
            "tickfont": {"color": c["ink_secondary"]},
            "title_font": {"color": c["ink_secondary"], "size": 12},
            "zeroline": False,
        },
    )
    return fig
