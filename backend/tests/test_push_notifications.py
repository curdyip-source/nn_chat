from types import SimpleNamespace

from app.services import push_notifications
from app.services.push_notifications import _apns_endpoint_for_device
from app.services.push_preferences import (
    filter_devices_by_preference,
    preference_key_for_message_type,
    preference_key_for_system_event,
    resolved_push_preferences,
    user_wants_push,
)


SANDBOX = "https://api.sandbox.push.apple.com"
PRODUCTION = "https://api.push.apple.com"


def test_endpoint_uses_sandbox_for_sandbox_device():
    device = SimpleNamespace(user_device_environment="sandbox")
    assert _apns_endpoint_for_device(device) == SANDBOX


def test_endpoint_uses_production_for_production_device():
    device = SimpleNamespace(user_device_environment="production")
    assert _apns_endpoint_for_device(device) == PRODUCTION


def test_endpoint_falls_back_to_global_flag_for_legacy_device(monkeypatch):
    device = SimpleNamespace(user_device_environment=None)

    monkeypatch.setattr(push_notifications, "APNS_USE_SANDBOX", True)
    assert _apns_endpoint_for_device(device) == SANDBOX

    monkeypatch.setattr(push_notifications, "APNS_USE_SANDBOX", False)
    assert _apns_endpoint_for_device(device) == PRODUCTION


def test_missing_preference_stays_enabled():
    assert user_wants_push(None, "order") is True
    assert user_wants_push({}, "order_comment") is True
    assert user_wants_push({"order": False}, "order") is False
    assert user_wants_push({"order": False}, "chat_message") is True
    resolved = resolved_push_preferences({"order": False})
    assert resolved["order"] is False
    assert resolved["chat_message"] is True
    assert resolved["price_updated"] is True


def test_preference_keys_split_order_comment_from_items():
    assert preference_key_for_message_type("order") == "order"
    assert preference_key_for_message_type("message") == "chat_message"
    assert preference_key_for_message_type("file") == "chat_message"
    assert preference_key_for_system_event("price_updated") == "price_updated"
    assert preference_key_for_system_event("system") == "system"
    assert preference_key_for_system_event("something_new") == "system"


def test_filter_devices_skips_user_who_turned_push_off(db_session, existing_user, existing_admin):
    existing_user.user_push_preferences = {"order_comment": False, "order_items": True}
    db_session.commit()

    devices = [
        SimpleNamespace(user_device_user_id=existing_user.user_id, user_device_token="off"),
        SimpleNamespace(user_device_user_id=existing_admin.user_id, user_device_token="on"),
    ]
    comment = filter_devices_by_preference(db_session, devices, "order_comment")
    items = filter_devices_by_preference(db_session, devices, "order_items")

    assert [device.user_device_token for device in comment] == ["on"]
    assert [device.user_device_token for device in items] == ["off", "on"]
