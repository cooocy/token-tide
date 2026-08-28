import importlib
from io import StringIO

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine


def test_amount_migration_cleans_data_before_narrowing_columns() -> None:
    revision = importlib.import_module(
        "migrations.versions.202607251610_round_balance_amounts_to_two_decimals"
    )
    output = StringIO()
    context = MigrationContext.configure(
        dialect_name="mysql",
        opts={"as_sql": True, "output_buffer": output},
    )

    with Operations.context(context):
        revision.upgrade()

    sql = output.getvalue()
    update_position = sql.index("UPDATE balance_snapshot")
    alter_position = sql.index("ALTER TABLE balance_snapshot")
    assert update_position < alter_position
    assert "available_amount = ROUND(available_amount, 2)" in sql
    assert "MODIFY available_amount NUMERIC(20, 2) NOT NULL" in sql


def test_prepaid_amount_migration_drops_and_restores_column() -> None:
    revision = importlib.import_module(
        "migrations.versions.202607251710_drop_prepaid_amount"
    )

    upgrade_output = StringIO()
    upgrade_context = MigrationContext.configure(
        dialect_name="mysql",
        opts={"as_sql": True, "output_buffer": upgrade_output},
    )
    with Operations.context(upgrade_context):
        revision.upgrade()

    assert "ALTER TABLE balance_snapshot DROP COLUMN prepaid_amount" in (
        upgrade_output.getvalue()
    )

    downgrade_output = StringIO()
    downgrade_context = MigrationContext.configure(
        dialect_name="mysql",
        opts={"as_sql": True, "output_buffer": downgrade_output},
    )
    with Operations.context(downgrade_context):
        revision.downgrade()

    assert "ALTER TABLE balance_snapshot ADD COLUMN prepaid_amount NUMERIC(20, 2)" in (
        downgrade_output.getvalue()
    )


def test_granted_amount_migration_drops_and_restores_column() -> None:
    revision = importlib.import_module(
        "migrations.versions.202607251800_drop_granted_amount"
    )

    upgrade_output = StringIO()
    upgrade_context = MigrationContext.configure(
        dialect_name="mysql",
        opts={"as_sql": True, "output_buffer": upgrade_output},
    )
    with Operations.context(upgrade_context):
        revision.upgrade()

    assert "ALTER TABLE balance_snapshot DROP COLUMN granted_amount" in (
        upgrade_output.getvalue()
    )

    downgrade_output = StringIO()
    downgrade_context = MigrationContext.configure(
        dialect_name="mysql",
        opts={"as_sql": True, "output_buffer": downgrade_output},
    )
    with Operations.context(downgrade_context):
        revision.downgrade()

    assert "ALTER TABLE balance_snapshot ADD COLUMN granted_amount NUMERIC(20, 2)" in (
        downgrade_output.getvalue()
    )


def test_balance_change_event_migration_creates_latest_snapshot_baselines() -> None:
    revision = importlib.import_module(
        "migrations.versions.202607271231_create_balance_change_event"
    )

    upgrade_output = StringIO()
    upgrade_context = MigrationContext.configure(
        dialect_name="mysql",
        opts={"as_sql": True, "output_buffer": upgrade_output},
    )
    with Operations.context(upgrade_context):
        revision.upgrade()

    sql = upgrade_output.getvalue()
    assert "CREATE TABLE balance_change_event" in sql
    assert "UNIQUE (snapshot_id)" in sql
    assert "INSERT INTO balance_change_event" in sql
    assert "'INITIAL'" in sql
    assert "newer.observed_at > snapshot.observed_at" in sql
    assert "newer.id > snapshot.id" in sql

    downgrade_output = StringIO()
    downgrade_context = MigrationContext.configure(
        dialect_name="mysql",
        opts={"as_sql": True, "output_buffer": downgrade_output},
    )
    with Operations.context(downgrade_context):
        revision.downgrade()

    assert "DROP TABLE balance_change_event" in downgrade_output.getvalue()


def test_token_usage_migration_creates_event_and_checkpoint_tables() -> None:
    revision = importlib.import_module(
        "migrations.versions.202607301226_create_token_usage_tables"
    )
    upgrade_output = StringIO()
    context = MigrationContext.configure(
        dialect_name="mysql",
        opts={"as_sql": True, "output_buffer": upgrade_output},
    )

    with Operations.context(context):
        revision.upgrade()

    sql = upgrade_output.getvalue()
    assert "CREATE TABLE token_usage_event" in sql
    assert "CREATE TABLE token_usage_checkpoint" in sql
    assert "UNIQUE (tool, source_event_id)" in sql

    downgrade_output = StringIO()
    downgrade_context = MigrationContext.configure(
        dialect_name="mysql",
        opts={"as_sql": True, "output_buffer": downgrade_output},
    )
    with Operations.context(downgrade_context):
        revision.downgrade()

    downgrade_sql = downgrade_output.getvalue()
    assert "DROP TABLE token_usage_checkpoint" in downgrade_sql
    assert "DROP TABLE token_usage_event" in downgrade_sql


def test_token_usage_summary_migration_adds_occurred_time_index() -> None:
    revision = importlib.import_module(
        "migrations.versions.202607301546_index_token_usage_occurred_at"
    )
    upgrade_output = StringIO()
    context = MigrationContext.configure(
        dialect_name="mysql",
        opts={"as_sql": True, "output_buffer": upgrade_output},
    )

    with Operations.context(context):
        revision.upgrade()

    assert (
        "CREATE INDEX idx_token_usage_event_occurred "
        "ON token_usage_event (occurred_at)"
    ) in upgrade_output.getvalue()

    downgrade_output = StringIO()
    downgrade_context = MigrationContext.configure(
        dialect_name="mysql",
        opts={"as_sql": True, "output_buffer": downgrade_output},
    )
    with Operations.context(downgrade_context):
        revision.downgrade()

    assert "DROP INDEX idx_token_usage_event_occurred" in (
        downgrade_output.getvalue()
    )


def test_normalize_model_migration_adds_column_offline() -> None:
    revision = importlib.import_module(
        "migrations.versions.202608271242_add_token_usage_normalize_model"
    )
    upgrade_output = StringIO()
    context = MigrationContext.configure(
        dialect_name="mysql",
        opts={"as_sql": True, "output_buffer": upgrade_output},
    )

    with Operations.context(context):
        revision.upgrade()

    sql = upgrade_output.getvalue()
    assert "ADD COLUMN normalize_model" in sql
    assert "NOT NULL" in sql

    downgrade_output = StringIO()
    downgrade_context = MigrationContext.configure(
        dialect_name="mysql",
        opts={"as_sql": True, "output_buffer": downgrade_output},
    )
    with Operations.context(downgrade_context):
        revision.downgrade()

    assert "DROP COLUMN normalize_model" in downgrade_output.getvalue()


def test_normalize_model_migration_backfills_existing_rows() -> None:
    revision = importlib.import_module(
        "migrations.versions.202608271242_add_token_usage_normalize_model"
    )
    engine = create_engine("sqlite://", future=True)
    with engine.connect() as conn:
        conn.execute(
            sa.text(
                """
                CREATE TABLE token_usage_event (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tool VARCHAR(16) NOT NULL,
                    source_event_id VARCHAR(64) NOT NULL,
                    occurred_at DATETIME NOT NULL,
                    reported_at DATETIME NOT NULL,
                    model VARCHAR(255) NOT NULL,
                    provider VARCHAR(128) NOT NULL,
                    input_tokens BIGINT NOT NULL,
                    output_tokens BIGINT NOT NULL,
                    cache_creation_tokens BIGINT NOT NULL,
                    cache_read_tokens BIGINT NOT NULL,
                    reasoning_tokens BIGINT NOT NULL,
                    total_tokens BIGINT NOT NULL
                )
                """
            )
        )
        conn.execute(
            sa.text(
                "INSERT INTO token_usage_event "
                "(tool, source_event_id, occurred_at, reported_at, model, provider, "
                "input_tokens, output_tokens, cache_creation_tokens, "
                "cache_read_tokens, reasoning_tokens, total_tokens) "
                "VALUES ('codex', 'a', '2026-01-01 00:00:00', "
                "'2026-01-01 00:00:00', 'anthropic/Claude-Sonnet-4-20250514', '', "
                "10, 5, 0, 0, 0, 15)"
            )
        )
        conn.execute(
            sa.text(
                "INSERT INTO token_usage_event "
                "(tool, source_event_id, occurred_at, reported_at, model, provider, "
                "input_tokens, output_tokens, cache_creation_tokens, "
                "cache_read_tokens, reasoning_tokens, total_tokens) "
                "VALUES ('codex', 'b', '2026-01-01 00:00:00', "
                "'2026-01-01 00:00:00', 'GPT-5', '', 20, 10, 0, 0, 0, 30)"
            )
        )
        conn.commit()

        migration_context = MigrationContext.configure(conn)
        with Operations.context(migration_context):
            revision.upgrade()
        conn.commit()

        rows = conn.execute(
            sa.text(
                "SELECT model, normalize_model FROM token_usage_event ORDER BY id"
            )
        ).all()

    assert rows[0].model == "anthropic/Claude-Sonnet-4-20250514"
    assert rows[0].normalize_model == "claude-sonnet-4"
    assert rows[1].model == "GPT-5"
    assert rows[1].normalize_model == "gpt-5"


def test_remove_normalize_model_migration_drops_and_restores_column_offline() -> None:
    revision = importlib.import_module(
        "migrations.versions.202608281234_remove_token_usage_normalize_model"
    )
    upgrade_output = StringIO()
    context = MigrationContext.configure(
        dialect_name="mysql",
        opts={"as_sql": True, "output_buffer": upgrade_output},
    )

    with Operations.context(context):
        revision.upgrade()

    assert "DROP COLUMN normalize_model" in upgrade_output.getvalue()

    downgrade_output = StringIO()
    downgrade_context = MigrationContext.configure(
        dialect_name="mysql",
        opts={"as_sql": True, "output_buffer": downgrade_output},
    )
    with Operations.context(downgrade_context):
        revision.downgrade()

    sql = downgrade_output.getvalue()
    assert "ADD COLUMN normalize_model" in sql
    assert "NOT NULL" in sql


def test_remove_normalize_model_migration_preserves_raw_model() -> None:
    revision = importlib.import_module(
        "migrations.versions.202608281234_remove_token_usage_normalize_model"
    )
    engine = create_engine("sqlite://", future=True)
    with engine.connect() as conn:
        conn.execute(
            sa.text(
                "CREATE TABLE token_usage_event ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "model VARCHAR(255) NOT NULL, "
                "normalize_model VARCHAR(255) NOT NULL)"
            )
        )
        conn.execute(
            sa.text(
                "INSERT INTO token_usage_event (model, normalize_model) "
                "VALUES ('anthropic/Claude-Sonnet-4-20250514', 'claude-sonnet-4')"
            )
        )
        conn.commit()

        migration_context = MigrationContext.configure(conn)
        with Operations.context(migration_context):
            revision.upgrade()
        conn.commit()

        columns = {
            column["name"]
            for column in sa.inspect(conn).get_columns("token_usage_event")
        }
        stored_model = conn.execute(
            sa.text("SELECT model FROM token_usage_event")
        ).scalar_one()

        assert columns == {"id", "model"}
        assert stored_model == "anthropic/Claude-Sonnet-4-20250514"

        with Operations.context(migration_context):
            revision.downgrade()
        conn.commit()
        restored = conn.execute(
            sa.text("SELECT model, normalize_model FROM token_usage_event")
        ).one()

    assert restored.model == "anthropic/Claude-Sonnet-4-20250514"
    assert restored.normalize_model == "claude-sonnet-4"
