"""add order_closed_at (остановка счётчика дней заказа)

Revision ID: 20261209_000054
Revises: 20261104_000053
Create Date: 2026-12-09 00:00:54

Счётчик «(n д)» в карточке заказа идёт от order_created_at и останавливается,
когда заказ становится «Выполнен» или «Отменен». order_closed_at — этот момент.

Уже закрытые заказы поднимаем из аудита: последний вход в один из этих статусов,
без сброса при переходе «Выполнен» ↔ «Отменен». Если следа в аудите нет —
фиксируем «сейчас», чтобы счётчик хотя бы перестал расти.
"""

import json
from datetime import datetime

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "20261209_000054"
down_revision = "20261104_000053"
branch_labels = None
depends_on = None

CLOSED_STATUSES = ("Выполнен", "Отменен")


def _payload(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return None
    return value if isinstance(value, dict) else None


def _transition(payload) -> str | None:
    """enter — заказ вошёл в «Выполнен»/«Отменен», leave — вышел, None — статус не менялся."""
    data = _payload(payload)
    if not data:
        return None
    changed = data.get("changed_fields")
    if isinstance(changed, dict):
        status_change = changed.get("order_status")
        if not isinstance(status_change, dict):
            return None
        target = status_change.get("to")
    else:
        order = data.get("order")
        if not isinstance(order, dict):
            return None
        target = order.get("order_status")
    if target in CLOSED_STATUSES:
        return "enter"
    if target:
        return "leave"
    return None


def _as_datetime(value) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and value:
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return None
    return None


def _backfill_closed_at() -> None:
    connection = op.get_bind()
    closed_rows = connection.execute(
        sa.text(
            """
            SELECT o.order_id
            FROM orders o
            JOIN statuses s ON s.status_id = o.order_status_id
            WHERE s.status_type = 'orders'
              AND s.status_status IN ('Выполнен', 'Отменен')
            """
        )
    ).fetchall()
    closed_ids = [row[0] for row in closed_rows]
    if not closed_ids:
        return

    # None — по журналу заказ сейчас не в финальном статусе (или журнала нет).
    closed_at_by_order: dict[int, datetime | None] = {order_id: None for order_id in closed_ids}
    events = connection.execute(
        sa.text(
            """
            SELECT ae.entity_id, ae.created_at, ae.event_payload
            FROM audit_events ae
            JOIN orders o ON o.order_id = ae.entity_id
            JOIN statuses s ON s.status_id = o.order_status_id
            WHERE ae.entity_type = 'order'
              AND s.status_type = 'orders'
              AND s.status_status IN ('Выполнен', 'Отменен')
            ORDER BY ae.created_at ASC, ae.audit_event_id ASC
            """
        )
    ).fetchall()
    for entity_id, created_at, payload in events:
        kind = _transition(payload)
        moment = _as_datetime(created_at)
        if kind == "enter" and closed_at_by_order.get(entity_id) is None and moment is not None:
            closed_at_by_order[entity_id] = moment
        elif kind == "leave":
            closed_at_by_order[entity_id] = None

    fallback = datetime.utcnow()
    connection.execute(
        sa.text("UPDATE orders SET order_closed_at = :closed_at WHERE order_id = :order_id"),
        [
            {"order_id": order_id, "closed_at": closed_at or fallback}
            for order_id, closed_at in closed_at_by_order.items()
        ],
    )
    # Карточка заказа в ленте — это сообщение. Без сдвига updated_at дельта-синк
    # не пришлёт order_closed_at, и у уже закрытых заказов счётчик продолжит расти.
    if inspect(connection).has_table("messages"):
        connection.execute(
            sa.text(
                """
                UPDATE messages
                SET message_updated_at = :now
                WHERE message_deleted_at IS NULL
                  AND message_order_id IN (
                      SELECT o.order_id
                      FROM orders o
                      JOIN statuses s ON s.status_id = o.order_status_id
                      WHERE s.status_type = 'orders'
                        AND s.status_status IN ('Выполнен', 'Отменен')
                  )
                """
            ),
            {"now": fallback},
        )


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    if not inspector.has_table("orders"):
        return

    columns = {column["name"] for column in inspector.get_columns("orders")}
    if "order_closed_at" not in columns:
        op.add_column("orders", sa.Column("order_closed_at", sa.DateTime(), nullable=True))

    if inspector.has_table("statuses") and inspector.has_table("audit_events"):
        _backfill_closed_at()


def downgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    if not inspector.has_table("orders"):
        return
    columns = {column["name"] for column in inspector.get_columns("orders")}
    if "order_closed_at" in columns:
        op.drop_column("orders", "order_closed_at")
