"""initial schema (hand-written; must match app/db/models.py)

Revision ID: 0001
Revises:
Create Date: 2026-11-18
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "organisations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False, unique=True),
        sa.Column("created_at", TS, nullable=False),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("org_id", sa.Uuid(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("display_name", sa.String(200), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("roles", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("last_login_at", TS, nullable=True),
    )
    op.create_index("ix_users_org_id", "users", ["org_id"])

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("family_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("expires_at", TS, nullable=False),
        sa.Column("revoked_at", TS, nullable=True),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])
    op.create_index("ix_refresh_tokens_expires_at", "refresh_tokens", ["expires_at"])

    op.create_table(
        "simulations",
        sa.Column("id", sa.String(100), primary_key=True),
        sa.Column("org_id", sa.Uuid(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("anatomical_region", sa.String(100), nullable=True),
        sa.Column("procedure_category", sa.String(100), nullable=True),
        sa.Column("level", sa.String(50), nullable=True),
        sa.Column("hardware", sa.JSON(), nullable=False),
        sa.Column("interaction_modes", sa.JSON(), nullable=False),
        sa.Column("limitations", sa.JSON(), nullable=False),
        sa.Column("created_at", TS, nullable=False),
    )
    for col in ("org_id", "anatomical_region", "procedure_category", "level"):
        op.create_index(f"ix_simulations_{col}", "simulations", [col])

    op.create_table(
        "simulation_versions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("simulation_id", sa.String(100), sa.ForeignKey("simulations.id"), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("manifest", sa.Text(), nullable=True),
        sa.Column("manifest_sig", sa.Text(), nullable=True),
        sa.Column("manifest_sha256", sa.String(64), nullable=True),
        sa.Column("min_runtime", sa.String(32), nullable=True),
        sa.Column("validation_status", sa.String(32), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("published_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("published_at", TS, nullable=True),
        sa.UniqueConstraint("simulation_id", "version"),
    )
    op.create_index("ix_simulation_versions_simulation_id", "simulation_versions", ["simulation_id"])

    op.create_table(
        "package_objects",
        sa.Column("version_id", sa.Uuid(), sa.ForeignKey("simulation_versions.id", ondelete="CASCADE"),
                  primary_key=True),
        sa.Column("path", sa.String(500), primary_key=True),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
    )
    op.create_index("ix_package_objects_sha256", "package_objects", ["sha256"])

    op.create_table(
        "training_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("org_id", sa.Uuid(), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("simulation_id", sa.String(100), sa.ForeignKey("simulations.id"), nullable=False),
        sa.Column("simulation_version", sa.String(32), nullable=False),
        sa.Column("version_id", sa.Uuid(), sa.ForeignKey("simulation_versions.id"), nullable=False),
        sa.Column("device", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("resumed_from_id", sa.Uuid(), sa.ForeignKey("training_sessions.id"), nullable=True),
        sa.Column("created_at", TS, nullable=False),
        sa.Column("started_at", TS, nullable=True),
        sa.Column("ended_at", TS, nullable=True),
        sa.Column("duration_ms", sa.BigInteger(), nullable=True),
        sa.Column("summary", sa.JSON(), nullable=True),
        sa.CheckConstraint(
            "status IN ('created','in_progress','completed','interrupted','aborted')", name="ck_session_status"
        ),
    )
    for col in ("org_id", "user_id", "status", "created_at"):
        op.create_index(f"ix_training_sessions_{col}", "training_sessions", [col])

    op.create_table(
        "session_events",
        sa.Column("session_id", sa.Uuid(), sa.ForeignKey("training_sessions.id", ondelete="CASCADE"),
                  primary_key=True),
        sa.Column("seq", sa.BigInteger(), primary_key=True),
        sa.Column("t_ms", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("received_at", TS, nullable=False),
    )

    op.create_table(
        "audit_log",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("at", TS, nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=True),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("target_type", sa.String(64), nullable=True),
        sa.Column("target_id", sa.String(200), nullable=True),
        sa.Column("ip", sa.String(64), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
    )
    for col in ("at", "org_id", "action"):
        op.create_index(f"ix_audit_log_{col}", "audit_log", [col])

    op.create_table(
        "usage_daily",
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("org_id", sa.Uuid(), primary_key=True),
        sa.Column("simulation_id", sa.String(100), primary_key=True),
        sa.Column("simulation_version", sa.String(32), primary_key=True),
        sa.Column("sessions_total", sa.Integer(), nullable=False),
        sa.Column("sessions_completed", sa.Integer(), nullable=False),
        sa.Column("sessions_aborted", sa.Integer(), nullable=False),
        sa.Column("sessions_interrupted", sa.Integer(), nullable=False),
        sa.Column("total_duration_ms", sa.BigInteger(), nullable=False),
    )


def downgrade() -> None:
    for t in ("usage_daily", "audit_log", "session_events", "training_sessions", "package_objects",
              "simulation_versions", "simulations", "refresh_tokens", "users", "organisations"):
        op.drop_table(t)
