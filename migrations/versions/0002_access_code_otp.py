"""Access code schema adjustments for OTP request flow (Historia 1.1A).

Revision ID: 0002_access_code_otp
Revises: 0001_initial_schema
"""

from alembic import op
import sqlalchemy as sa

revision = "0002_access_code_otp"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None

# native_enum=False → status se persiste como texto 'ACTIVE' (no tipo ENUM nativo).
_ACTIVE_PARTIAL_WHERE = "status = 'ACTIVE'"
_INDEX_NAME = "uq_access_codes_one_active_per_email_purpose"


def upgrade() -> None:
    op.alter_column(
        "access_codes",
        "sent_at",
        existing_type=sa.DateTime(timezone=True),
        nullable=True,
    )
    op.create_index(
        _INDEX_NAME,
        "access_codes",
        ["user_email_id", "purpose"],
        unique=True,
        postgresql_where=sa.text(_ACTIVE_PARTIAL_WHERE),
    )


def downgrade() -> None:
    op.drop_index(_INDEX_NAME, table_name="access_codes")
    # Sin datos de producción: rellenar NULL antes de restaurar NOT NULL.
    op.execute(
        sa.text(
            "UPDATE access_codes SET sent_at = created_at WHERE sent_at IS NULL"
        )
    )
    op.alter_column(
        "access_codes",
        "sent_at",
        existing_type=sa.DateTime(timezone=True),
        nullable=False,
    )
