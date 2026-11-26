"""SQLite database initialization and lightweight repository helpers."""

from ccdvf_prep.db.connection import SCHEMA_PATH, get_connection, init_db
from ccdvf_prep.db.repository import (
    complete_session,
    count_questions_by_domain,
    create_session,
    delete_question,
    get_question,
    get_review_state,
    get_session,
    list_attempts,
    list_questions,
    list_review_states,
    list_sessions,
    record_attempt,
    upsert_questions,
    upsert_review_state,
)

__all__ = [
    "SCHEMA_PATH",
    "complete_session",
    "count_questions_by_domain",
    "create_session",
    "delete_question",
    "get_connection",
    "get_question",
    "get_review_state",
    "get_session",
    "init_db",
    "list_attempts",
    "list_questions",
    "list_review_states",
    "list_sessions",
    "record_attempt",
    "upsert_questions",
    "upsert_review_state",
]
