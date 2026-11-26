"""Shared Streamlit session, DB connection, and display formatting helpers."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import streamlit as st

from ccdvf_prep.blueprint import DEFAULT_DB_PATH
from ccdvf_prep.db import get_connection, init_db

OPTION_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def get_db_path() -> Path:
    """Resolve the active SQLite database path (supports CCDVF_DB_PATH override)."""
    override = os.environ.get("CCDVF_DB_PATH")
    return Path(override) if override else DEFAULT_DB_PATH


@st.cache_resource
def _cached_connection(db_path_str: str) -> sqlite3.Connection:
    conn = get_connection(db_path_str)
    init_db(conn)
    return conn


def get_db() -> sqlite3.Connection:
    """Return the initialized SQLite connection for the active app process."""
    return _cached_connection(str(get_db_path()))


def option_letter(index: int) -> str:
    if 0 <= index < len(OPTION_LETTERS):
        return OPTION_LETTERS[index]
    return str(index + 1)


def format_duration_mmss(seconds: float) -> str:
    """Format seconds as HH:MM:SS (if >= 1 hour) or MM:SS."""
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"
