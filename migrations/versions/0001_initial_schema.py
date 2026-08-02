"""Initial CashAndo physical schema.

Revision ID: 0001_initial_schema
Revises: None
"""
from alembic import op

from cashando.db.base import Base
import cashando.models  # noqa: F401

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind(), checkfirst=True)
