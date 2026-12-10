"""Какие экраны и разделы СРМ пользователь оставил себе в меню.

Нет ключа или NULL в колонке = включено. Выключено только явным false.
Права (user_sections) это не заменяют: пункт без доступа клиент даже не показывает.
"""

SCREEN_PREFERENCE_KEYS = (
    "price",
    "chat",
    "crm",
    "todo",
    "app_orders",
    "app_finance",
    "app_products",
    "app_shipments",
)


def user_wants_screen(stored, key: str) -> bool:
    if not isinstance(stored, dict):
        return True
    value = stored.get(key)
    if value is None:
        return True
    return bool(value)


def resolved_screen_preferences(stored) -> dict[str, bool]:
    raw = stored if isinstance(stored, dict) else {}
    return {key: user_wants_screen(raw, key) for key in SCREEN_PREFERENCE_KEYS}
