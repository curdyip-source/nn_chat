import pytest
from fastapi import HTTPException

from app.schemas.auth import RegisterPayload
from app.schemas.users import UserCreatePayload, UserProfileUpdatePayload
from app.services.users import UserService


def test_bootstrap_first_user_creates_admin(db_session):
    service = UserService(db_session)

    result = service.bootstrap_first_user(
        UserCreatePayload(
            user_login="first_admin",
            user_password="StrongPass123",
            user_admin=False,
            user_first_name="First",
            user_second_name="Admin",
            user_age=30,
            user_address="Bootstrap Street",
        )
    )

    assert result["user"]["user_admin"] is True
    assert result["user"]["user_active"] is True
    assert result["user"]["user_created_at"]
    assert result["token"]
    assert result["refresh_token"]


def test_create_user_allows_setting_inactive_flag(db_session, existing_admin):
    service = UserService(db_session)

    result = service.create_user(
        UserCreatePayload(
            user_login="inactive_user",
            user_password="StrongPass123",
            user_admin=False,
            user_active=False,
            user_first_name="Inactive",
            user_second_name="User",
            user_age=20,
            user_address="Inactive Street",
        ),
        {"user_id": existing_admin.user_id, "user_admin": True},
    )

    assert result["user_active"] is False
    assert result["user_created_at"]


def test_register_user_creates_inactive_non_admin_user(db_session):
    service = UserService(db_session)

    result = service.register_user(
        RegisterPayload(
            user_login="new_public_user",
            user_password="StrongPass123",
            user_first_name="New",
            user_second_name="User",
        )
    )

    assert result["user"]["user_admin"] is False
    assert result["user"]["user_active"] is False
    assert result["user"]["user_created_at"]


def test_profile_push_preferences_merge_and_default_on(db_session, existing_user):
    service = UserService(db_session)

    turned_off = service.update_profile(
        existing_user.user_id,
        UserProfileUpdatePayload(user_push_preferences={"order": False, "unknown": True}),
    )
    assert turned_off["user_push_preferences"]["order"] is False
    assert turned_off["user_push_preferences"]["order_comment"] is True
    assert "unknown" not in turned_off["user_push_preferences"]

    # Частичное обновление не возвращает уже выключенный тип.
    merged = service.update_profile(
        existing_user.user_id,
        UserProfileUpdatePayload(user_push_preferences={"chat_message": False}),
    )
    assert merged["user_push_preferences"]["order"] is False
    assert merged["user_push_preferences"]["chat_message"] is False
    assert merged["user_push_preferences"]["price_updated"] is True


def test_profile_screen_preferences_merge_and_default_on(db_session, existing_user):
    service = UserService(db_session)

    turned_off = service.update_profile(
        existing_user.user_id,
        UserProfileUpdatePayload(user_screen_preferences={"todo": False, "unknown": True}),
    )
    assert turned_off["user_screen_preferences"]["todo"] is False
    assert turned_off["user_screen_preferences"]["chat"] is True
    assert turned_off["user_screen_preferences"]["app_orders"] is True
    assert "unknown" not in turned_off["user_screen_preferences"]

    merged = service.update_profile(
        existing_user.user_id,
        UserProfileUpdatePayload(user_screen_preferences={"app_finance": False}),
    )
    assert merged["user_screen_preferences"]["todo"] is False
    assert merged["user_screen_preferences"]["app_finance"] is False
    assert merged["user_screen_preferences"]["crm"] is True


def test_profile_update_works_when_user_verified_themselves(db_session, existing_user):
    # Первый админ подтверждает сам себя. Любое сохранение профиля тогда
    # упиралось в цикл User.verified_by и роняло пул соединений.
    existing_user.user_verified_user_id = existing_user.user_id
    db_session.commit()
    # Как в живом запросе: /me уже прочитал verified_by, объект указывает сам на себя.
    db_session.refresh(existing_user)
    assert existing_user.verified_by.user_id == existing_user.user_id

    service = UserService(db_session)
    updated = service.update_profile(
        existing_user.user_id,
        UserProfileUpdatePayload(user_push_preferences={"order": False}, user_address="New Street"),
    )
    assert updated["user_push_preferences"]["order"] is False
    assert updated["user_address"] == "New Street"
    assert updated["user_verified_user_id"] == existing_user.user_id

    # Телефон присылает всю карту экранов, которую получил в профиле, с одним выключенным пунктом.
    # Это тот же commit, что ронял пул на переключении уведомлений.
    screen_snapshot = dict(updated["user_screen_preferences"])
    screen_snapshot["todo"] = False
    screen = service.update_profile(
        existing_user.user_id,
        UserProfileUpdatePayload(user_screen_preferences=screen_snapshot),
    )
    assert screen["user_screen_preferences"]["todo"] is False
    assert screen["user_screen_preferences"]["chat"] is True
    assert screen["user_push_preferences"]["order"] is False
    assert screen["user_verified_user_id"] == existing_user.user_id


def test_create_user_rejects_duplicate_login(db_session, existing_admin):
    service = UserService(db_session)

    with pytest.raises(HTTPException) as error:
        service.create_user(
            UserCreatePayload(
                user_login="admin",
                user_password="StrongPass123",
                user_admin=False,
                user_first_name="Dup",
                user_second_name="User",
                user_age=20,
                user_address="Dup Street",
            ),
            {"user_id": existing_admin.user_id, "user_admin": True},
        )

    assert error.value.status_code == 409


def test_delete_user_rejects_last_admin(db_session, existing_admin):
    service = UserService(db_session)

    with pytest.raises(HTTPException) as error:
        service.delete_user(existing_admin.user_id, {"user_id": 999, "user_admin": True})

    assert error.value.status_code == 400