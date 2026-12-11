"""Add JUnit test-result ingestion tables.

Revision ID: a6e4b7f91c20
Revises: f391d7c2a810
Create Date: 2026-12-10
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a6e4b7f91c20"
down_revision: Union[str, None] = "f391d7c2a810"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "test_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("repo_id", sa.Integer(), nullable=False),
        sa.Column("run_id", sa.String(length=128), nullable=False),
        sa.Column("run_attempt", sa.Integer(), nullable=False),
        sa.Column("report_format", sa.String(length=16), nullable=False),
        sa.Column("commit_sha", sa.String(length=64), nullable=True),
        sa.Column("branch", sa.String(length=255), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("test_count", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["repo_id"], ["repositories.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "repo_id", "run_id", "run_attempt", name="uq_test_run_attempt"
        ),
    )
    op.create_index(
        "ix_test_runs_repo_completed",
        "test_runs",
        ["repo_id", "completed_at"],
        unique=False,
    )
    op.create_table(
        "test_case_results",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("test_run_id", sa.Integer(), nullable=False),
        sa.Column("suite_name", sa.Text(), nullable=False),
        sa.Column("classname", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("test_identity", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("duration_seconds", sa.Float(), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("failure_type", sa.Text(), nullable=True),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column("failure_details", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["test_run_id"], ["test_runs.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "test_run_id", "test_identity", name="uq_test_case_identity"
        ),
    )
    op.create_index(
        "ix_test_case_results_run_status",
        "test_case_results",
        ["test_run_id", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_test_case_results_run_status", table_name="test_case_results")
    op.drop_table("test_case_results")
    op.drop_index("ix_test_runs_repo_completed", table_name="test_runs")
    op.drop_table("test_runs")
