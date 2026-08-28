"""remove token usage normalize_model column

Revision ID: 202608281234
Revises: 202608271242
Create Date: 2026-08-28 12:34:00
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

from token_tide.token_usage.normalization import normalize_model_name

revision: str = "202608281234"
down_revision: str | None = "202608271242"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("token_usage_event", "normalize_model")


def downgrade() -> None:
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
