"""user screen preferences

Revision ID: 20261210_000056
Revises: 20261209_000055
Create Date: 2026-12-10 00:00:56

Какие экраны и разделы СРМ пользователь оставил в своём меню.
NULL = всё включено, как до этой настройки.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "20261210_000056"
down_revision = "20261209_000055"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    if inspector.has_table("users"):
        cols = {c["name"] for c in inspector.get_columns("users")}
        if "user_screen_preferences" not in cols:
            op.add_column("users", sa.Column("user_screen_preferences", sa.JSON(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    if inspector.has_table("users"):
        cols = {c["name"] for c in inspector.get_columns("users")}
        if "user_screen_preferences" in cols:
            op.drop_column("users", "user_screen_preferences")
