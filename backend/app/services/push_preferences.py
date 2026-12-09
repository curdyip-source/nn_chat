"""Какие пуши присылать. Нет ключа или NULL в колонке = включено, как раньше."""

from sqlalchemy.orm import Session

from app.models.users import User


PUSH_PREFERENCE_KEYS = (
    "order",
    "order_comment",
    "chat_message",
    "order_items",
    "mention",
    "inventory",
    "product_registration",
    "todo_assigned",
    "price_updated",
    "system",
)

_MESSAGE_TYPE_PREFERENCE = {
    "order": "order",
    "inventory": "inventory",
    "product_registration": "product_registration",
}


def preference_key_for_message_type(message_type: str) -> str:
    return _MESSAGE_TYPE_PREFERENCE.get(message_type, "chat_message")


def preference_key_for_system_event(event_type: str) -> str:
    if event_type in PUSH_PREFERENCE_KEYS:
        return event_type
    return "system"


def user_wants_push(stored, key: str) -> bool:
    """Выключено только явным false. Пустая колонка и неизвестный ключ — присылать."""
    if not isinstance(stored, dict):
        return True
    value = stored.get(key)
    if value is None:
        return True
    return bool(value)


def resolved_push_preferences(stored) -> dict[str, bool]:
    raw = stored if isinstance(stored, dict) else {}
    return {key: user_wants_push(raw, key) for key in PUSH_PREFERENCE_KEYS}


def filter_devices_by_preference(db: Session, devices, preference_key: str):
    user_ids = {device.user_device_user_id for device in devices}
    if not user_ids:
        return []
    rows = db.query(User.user_id, User.user_push_preferences).filter(User.user_id.in_(user_ids)).all()
    by_user = {user_id: prefs for user_id, prefs in rows}
    return [device for device in devices if user_wants_push(by_user.get(device.user_device_user_id), preference_key)]
