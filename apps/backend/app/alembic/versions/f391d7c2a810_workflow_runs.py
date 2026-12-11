"""Add workflow execution records.

Revision ID: f391d7c2a810
Revises: bc1c9e2107f7
Create Date: 2026-12-10
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f391d7c2a810"
down_revision: Union[str, None] = "bc1c9e2107f7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "scans", sa.Column("workflow_run_attempt", sa.Integer(), nullable=True)
    )
    op.create_table(
        "workflow_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("repo_id", sa.Integer(), nullable=False),
        sa.Column("workflow_run_id", sa.String(length=64), nullable=False),
        sa.Column("run_attempt", sa.Integer(), nullable=False),
        sa.Column("workflow_name", sa.String(length=255), nullable=False),
        sa.Column("event_name", sa.String(length=64), nullable=False),
        sa.Column("branch", sa.String(length=255), nullable=True),
        sa.Column("commit_sha", sa.String(length=64), nullable=True),
        sa.Column("run_url", sa.Text(), nullable=False),
        sa.Column("job_results", sa.JSON(), nullable=False),
        sa.Column("conclusion", sa.String(length=16), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["repo_id"], ["repositories.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "repo_id", "workflow_run_id", "run_attempt", name="uq_workflow_run_attempt"
        ),
    )
    op.create_index(
        "ix_workflow_runs_repo_started",
        "workflow_runs",
        ["repo_id", "started_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_workflow_runs_repo_started", table_name="workflow_runs")
    op.drop_table("workflow_runs")
    op.drop_column("scans", "workflow_run_attempt")
