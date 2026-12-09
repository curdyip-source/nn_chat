"""user push preferences

Revision ID: 20261209_000055
Revises: 20261209_000054
Create Date: 2026-12-09 00:00:55

Какие пуши присылать пользователю. NULL = все включены, как до этой настройки.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "20261209_000055"
down_revision = "20261209_000054"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    if inspector.has_table("users"):
        cols = {c["name"] for c in inspector.get_columns("users")}
        if "user_push_preferences" not in cols:
            op.add_column("users", sa.Column("user_push_preferences", sa.JSON(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    if inspector.has_table("users"):
        cols = {c["name"] for c in inspector.get_columns("users")}
        if "user_push_preferences" in cols:
            op.drop_column("users", "user_push_preferences")
