"""add api key scopes expiry usage

Revision ID: d1a2b3c4d5e6
Revises: c8f4d2a1b3e5
Create Date: 2026-12-30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d1a2b3c4d5e6"
down_revision: Union[str, Sequence[str], None] = "c8f4d2a1b3e5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "api_keys",
        sa.Column(
            "scopes",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[\"predict\"]'"),
        ),
    )
    op.add_column(
        "api_keys",
        sa.Column("expires_at", sa.DateTime(), nullable=True),
    )
    op.add_column(
        "api_keys",
        sa.Column(
            "usage_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )


def downgrade() -> None:
    op.drop_column("api_keys", "usage_count")
    op.drop_column("api_keys", "expires_at")
    op.drop_column("api_keys", "scopes")
