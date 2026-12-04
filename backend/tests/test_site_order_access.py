"""Ключ заказа с сайта не открывает чтение и правку заказов."""
from app.core.site_order_access import site_order_key_allowed


def test_creating_an_order_is_allowed():
    assert site_order_key_allowed("POST", "/api/v1/orders") is True
    assert site_order_key_allowed("GET", "/api/v1/statuses") is True
    assert site_order_key_allowed("POST", "/api/v1/products/match") is True
    assert site_order_key_allowed("POST", "/api/v1/notifications/system") is True


def test_reading_and_editing_orders_is_closed():
    assert site_order_key_allowed("GET", "/api/v1/orders") is False
    assert site_order_key_allowed("PUT", "/api/v1/orders") is False
    assert site_order_key_allowed("GET", "/api/v1/orders/15") is False
    assert site_order_key_allowed("DELETE", "/api/v1/orders/15") is False
    assert site_order_key_allowed("GET", "/api/v1/users") is False
