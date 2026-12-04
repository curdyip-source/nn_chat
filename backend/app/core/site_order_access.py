"""Какие запросы принимает ключ заказа с сайта.

Ключ не является сессией сотрудника: им нельзя читать и менять заказы.
Создание заказа требует справочники и сопоставление с прайсом CL.
Два сигнала того же сервиса прайса — пуш об обновлении и новый прайс поставщика.
"""

SITE_ORDER_PATHS = {
    ("GET", "/api/v1/order-methods"),
    ("GET", "/api/v1/currencies"),
    ("GET", "/api/v1/statuses"),
    ("POST", "/api/v1/products/match"),
    ("POST", "/api/v1/orders"),
    ("POST", "/api/v1/notifications/system"),
    ("POST", "/api/v1/price/suppliers/changed"),
}


def site_order_key_allowed(method: str, path: str) -> bool:
    return (method.upper(), path.split("?", 1)[0]) in SITE_ORDER_PATHS
