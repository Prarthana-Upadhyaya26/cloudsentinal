"""Mark quarantined test cases in ingested JUnit reports.

Revision ID: d4a9b07c3f21
Revises: a6e4b7f91c20
Create Date: 2026-12-28
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d4a9b07c3f21"
down_revision: Union[str, None] = "a6e4b7f91c20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "test_case_results",
        sa.Column("quarantined", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("test_case_results", "quarantined")
