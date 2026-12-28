"""persistent cache of water-quality analysis results

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "analysis_results",
        sa.Column("key", sa.String(128), primary_key=True),
        sa.Column("value", sa.LargeBinary(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_analysis_results_expires_at", "analysis_results", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_analysis_results_expires_at", table_name="analysis_results")
    op.drop_table("analysis_results")
