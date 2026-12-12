"""Add habit kinds; existing habits become day habits.

Revision ID: 0003
Revises: 0002
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("habits") as batch_op:
        batch_op.add_column(
            sa.Column("kind", sa.String(length=16), server_default="day", nullable=False)
        )
        batch_op.create_check_constraint("kind_valid", "kind IN ('day', 'evening')")


def downgrade() -> None:
    with op.batch_alter_table("habits") as batch_op:
        batch_op.drop_constraint("kind_valid", type_="check")
        batch_op.drop_column("kind")
