"""Backfill token_usage_event.normalize_model from model.

Idempotent maintenance script. Re-run whenever normalize_model_name changes to
refresh historical rows without a new migration.

Run from the backend virtual environment, e.g.:
    backend/.venv/bin/python scripts/backfill_normalize_model.py
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy import create_engine

from token_tide.bootstrap import bootstrap_settings
from token_tide.token_usage.normalization import normalize_model_name


def main() -> None:
    settings = bootstrap_settings()
    engine = create_engine(settings.database.url, pool_pre_ping=True)
    try:
        with engine.begin() as bind:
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
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
