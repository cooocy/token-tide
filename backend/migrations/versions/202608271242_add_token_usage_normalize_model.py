"""add token usage normalize_model column

Revision ID: 202608271242
Revises: 202607301546
Create Date: 2026-08-27 12:42:00
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

from token_tide.token_usage.normalization import normalize_model_name

revision: str = "202608271242"
down_revision: str | None = "202607301546"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "token_usage_event",
        sa.Column(
            "normalize_model",
            sa.String(length=255),
            nullable=False,
            server_default="",
        ),
    )
    if not op.get_context().as_sql:
        bind = op.get_bind()
        rows = bind.execute(
            sa.text("SELECT id, model FROM token_usage_event")
        ).all()
        for row in rows:
            bind.execute(
                sa.text(
                    "UPDATE token_usage_event "
                    "SET normalize_model = :normalize_model "
                    "WHERE id = :id"
                ),
                {
                    "normalize_model": normalize_model_name(row.model),
                    "id": row.id,
                },
            )


def downgrade() -> None:
    op.drop_column("token_usage_event", "normalize_model")
