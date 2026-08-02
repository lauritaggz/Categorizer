"""Schema checks for migration 0002 (Historia 1.1A). Requires live PostgreSQL."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from cashando.config import get_settings


@pytest.fixture(scope="module")
def engine():
    settings = get_settings()
    eng = create_engine(settings.database_url)
    with eng.connect() as conn:
        conn.execute(text("SELECT 1"))
    yield eng
    eng.dispose()


def test_sent_at_is_nullable(engine) -> None:
    with engine.connect() as conn:
        nullable = conn.execute(
            text(
                """
                SELECT is_nullable
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = 'access_codes'
                  AND column_name = 'sent_at'
                """
            )
        ).scalar_one()
    assert nullable == "YES"


def test_partial_unique_index_exists(engine) -> None:
    with engine.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT indexname, indexdef
                FROM pg_indexes
                WHERE schemaname = 'public'
                  AND tablename = 'access_codes'
                  AND indexname = 'uq_access_codes_one_active_per_email_purpose'
                """
            )
        ).one()
    assert row.indexname == "uq_access_codes_one_active_per_email_purpose"
    assert "UNIQUE" in row.indexdef.upper()
    assert "user_email_id" in row.indexdef
    assert "purpose" in row.indexdef
    assert "ACTIVE" in row.indexdef
