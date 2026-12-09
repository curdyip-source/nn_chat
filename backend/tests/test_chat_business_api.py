from types import SimpleNamespace

import app.services.messages as messages_service
from openpyxl import Workbook
from app.core.audit_types import EVENT_TYPE_CDEK_WAYBILL_CREATE, EVENT_TYPE_ORDER_CREATE, EVENT_TYPE_ORDER_UPDATE
from app.services.orders import _order_history_entries_for_event, _order_update_history_texts
from app.core.security import hash_password
from app.models import User
from app.models.user_establishment_roles import UserEstablishmentRole
from app.models.reference_data import Establishment, Status


API_PREFIX = "/api/v1"


def login(client, login: str, password: str) -> dict:
    response = client.post(
        f"{API_PREFIX}/auth/login",
        json={
            "user_login": login,
            "user_password": password,
        },
    )
    assert response.status_code == 200
    return response.json()


def test_reference_data_products_messages_and_profile_flow(client, integration_db_session, integration_admin, integration_user):
    integration_admin.user_password = hash_password("AdminPass123")
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()

    user_token = login(client, "worker", "WorkerPass123")["token"]
    admin_token = login(client, "admin", "AdminPass123")["token"]

    reference_response = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {user_token}"})
    assert reference_response.status_code == 200
    reference_payload = reference_response.json()
    assert len(reference_payload["establishments"]) >= 3
    assert any(item["order_method_name"] == "Самовывоз" for item in reference_payload["order_methods"])
    avito_method = next(item for item in reference_payload["order_methods"] if item["order_method_name"] == "Авито")
    assert avito_method["order_method_sub_methods"] == ["Авито", "СДЭК", "Яндекс", "5Post", "Почта"]
    assert any(item["status_type"] == "orders" and item["status_status"] == "Новый" for item in reference_payload["statuses"])
    assert any(item["status_type"] == "orders" and item["status_status"] == "Новый" and item["status_color"] == "orange" for item in reference_payload["statuses"])
    assert any(item["status_type"] == "orders" and item["status_status"] == "В обработке" and item["status_color"] == "#3b82f6" for item in reference_payload["statuses"])
    assert any(item["status_type"] == "orders" and item["status_status"] == "На сборку" and item["status_color"] == "#6366f1" for item in reference_payload["statuses"])
    assert any(item["status_type"] == "orders" and item["status_status"] == "Собран" and item["status_color"] == "#0f766e" for item in reference_payload["statuses"])
    assert any(item["status_type"] == "orders" and item["status_status"] == "Выполнен" and item["status_color"] == "#16a34a" for item in reference_payload["statuses"])
    assert any(item["status_type"] == "orders" and item["status_status"] == "Отменен" and item["status_color"] == "red" for item in reference_payload["statuses"])
    assert any(item["status_type"] == "orders" and item["status_status"] == "Возврат" and item["status_color"] == "#9a8b2f" for item in reference_payload["statuses"])
    assert any(item["status_type"] == "order_products" and item["status_status"] == "Не обработан" and item["status_color"] == "gray" for item in reference_payload["statuses"])
    assert any(item["status_type"] == "order_products" and item["status_status"] == "Перемещение" for item in reference_payload["statuses"])
    assert any(item["status_type"] == "order_products" and item["status_status"] == "Заказ поставщику" and item["status_color"] == "orange" for item in reference_payload["statuses"])
    assert any(item["status_type"] == "order_products" and item["status_status"] == "Собрано" and item["status_color"] == "#8b5cf6" for item in reference_payload["statuses"])
    assert any(item["status_type"] == "order_products" and item["status_status"] == "Не будет" and item["status_color"] == "red" for item in reference_payload["statuses"])
    assert any(item["status_type"] == "order_products" and item["status_status"] == "В наличии" for item in reference_payload["statuses"])
    assert any(item["status_type"] == "order_products" and item["status_status"] == "Отгружено" for item in reference_payload["statuses"])
    assert any(item["status_type"] == "order_products" and item["status_status"] == "Отменен" and item["status_color"] == "red" for item in reference_payload["statuses"])
    assert any(item["status_type"] == "order_products" and item["status_status"] == "Возврат" and item["status_color"] == "#9a8b2f" for item in reference_payload["statuses"])
    assert not any(item["status_type"] == "order_products" and item["status_status"] == "Принято на складе" for item in reference_payload["statuses"])
    assert not any(item["status_type"] == "order_products" and item["status_status"] in {"Новый", "Не новый", "В обработке", "Заказ"} for item in reference_payload["statuses"])

    products_response = client.get(f"{API_PREFIX}/products?search=000009", headers={"Authorization": f"Bearer {user_token}"})
    assert products_response.status_code == 200
    assert products_response.json()["pagination"]["total"] >= 1

    create_product_response = client.post(
        f"{API_PREFIX}/products",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "product_article": "TF-TV-40",
            "product_name": "Tom Ford: Tobacco Vanille 40 ml",
            "product_cost_usd": "299.00",
        },
    )
    assert create_product_response.status_code == 201

    fuzzy_products_response = client.get(f"{API_PREFIX}/products?search=to van tob 40", headers={"Authorization": f"Bearer {user_token}"})
    assert fuzzy_products_response.status_code == 200
    assert any(item["product_article"] == "TF-TV-40" for item in fuzzy_products_response.json()["items"])

    create_message_response = client.post(
        f"{API_PREFIX}/messages",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"message_type": "message", "message_text": "hello shared chat"},
    )
    assert create_message_response.status_code == 201
    assert create_message_response.json()["item"]["message_text"] == "hello shared chat"
    message_id = create_message_response.json()["item"]["message_id"]

    update_message_response = client.put(
        f"{API_PREFIX}/messages/{message_id}",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"message_text": "hello edited chat"},
    )
    assert update_message_response.status_code == 200
    assert update_message_response.json()["item"]["message_text"] == "hello edited chat"

    upload_attachment_response = client.post(
        f"{API_PREFIX}/message-attachments",
        headers={"Authorization": f"Bearer {user_token}"},
        data={"attachment_kind": "file"},
        files={"file": ("price-list.pdf", b"%PDF-1.7\nchat attachment\n", "application/pdf")},
    )
    assert upload_attachment_response.status_code == 201
    uploaded_attachment = upload_attachment_response.json()["item"]
    assert uploaded_attachment["attachment_kind"] == "file"

    create_file_message_response = client.post(
        f"{API_PREFIX}/messages",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "message_type": "file",
            "attachments": [
                {
                    "attachment_kind": uploaded_attachment["attachment_kind"],
                    "attachment_original_filename": uploaded_attachment["attachment_original_filename"],
                    "attachment_mime_type": uploaded_attachment["attachment_mime_type"],
                    "attachment_storage_key": uploaded_attachment["attachment_storage_key"],
                    "attachment_size_bytes": uploaded_attachment["attachment_size_bytes"],
                }
            ],
        },
    )
    assert create_file_message_response.status_code == 201
    assert len(create_file_message_response.json()["item"]["attachments"]) == 1
    file_message_id = create_file_message_response.json()["item"]["message_id"]
    attachment_id = create_file_message_response.json()["item"]["attachments"][0]["attachment_id"]

    media_attachment_response = client.get(f"/media/message-attachments/{attachment_id}")
    assert media_attachment_response.status_code == 200
    assert media_attachment_response.headers["content-type"] == "application/pdf"
    assert media_attachment_response.content.startswith(b"%PDF-1.7")

    delete_file_message_response = client.delete(
        f"{API_PREFIX}/messages/{file_message_id}",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert delete_file_message_response.status_code == 204

    list_messages_response = client.get(f"{API_PREFIX}/messages?page=1&page_size=10", headers={"Authorization": f"Bearer {admin_token}"})
    assert list_messages_response.status_code == 200
    assert all(item["message_id"] != file_message_id for item in list_messages_response.json()["items"])
    assert list_messages_response.json()["pagination"]["total"] >= 1

    delete_message_response = client.delete(
        f"{API_PREFIX}/messages/{message_id}",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert delete_message_response.status_code == 204

    messages_after_delete_response = client.get(f"{API_PREFIX}/messages?page=1&page_size=20", headers={"Authorization": f"Bearer {admin_token}"})
    assert messages_after_delete_response.status_code == 200
    assert all(item["message_id"] != message_id for item in messages_after_delete_response.json()["items"])

    profile_update_response = client.put(
        f"{API_PREFIX}/users/me/profile",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "user_first_name": "Updated",
            "user_second_name": "Worker",
            "user_age": 26,
            "user_address": "Updated Street",
            "user_profile_photo": "profiles/worker.jpg",
        },
    )
    assert profile_update_response.status_code == 200
    assert profile_update_response.json()["item"]["user_profile_photo"] == "profiles/worker.jpg"

    upload_profile_photo_response = client.post(
        f"{API_PREFIX}/users/me/profile-photo",
        headers={"Authorization": f"Bearer {user_token}"},
        files={"file": ("avatar.jpg", b"fake-jpeg-payload", "image/jpeg")},
    )
    assert upload_profile_photo_response.status_code == 200
    assert upload_profile_photo_response.json()["item"]["user_profile_photo"] == f"profile-photos/{integration_user.user_id}"

    fetch_profile_photo_response = client.get(f"/media/profile-photos/{integration_user.user_id}")
    assert fetch_profile_photo_response.status_code == 200
    assert fetch_profile_photo_response.content == b"fake-jpeg-payload"
    assert fetch_profile_photo_response.headers["content-type"].startswith("image/jpeg")

    device_response = client.post(
        f"{API_PREFIX}/user-devices",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "user_device_token": "ios-device-token-1",
            "user_device_platform": "ios",
        },
    )
    assert device_response.status_code == 201
    assert device_response.json()["item"]["user_device_is_active"] is True


def test_message_create_succeeds_when_push_dispatch_fails(client, integration_db_session, integration_user, monkeypatch):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()

    user_token = login(client, "worker", "WorkerPass123")["token"]

    def failing_push(*args, **kwargs):
        raise RuntimeError("simulated push failure")

    monkeypatch.setattr(messages_service, "send_push_notification_event", failing_push)

    create_message_response = client.post(
        f"{API_PREFIX}/messages",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"message_type": "message", "message_text": "message survives push error"},
    )

    assert create_message_response.status_code == 201
    assert create_message_response.json()["item"]["message_text"] == "message survives push error"


def test_reference_data_restores_missing_default_statuses(client, integration_db_session, integration_user):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.query(Status).delete()
    integration_db_session.add(
        Status(
            status_type="order_products",
            status_status="Перемещение",
            status_color="blue",
            status_owner_user_id=None,
        )
    )
    integration_db_session.commit()

    user_token = login(client, "worker", "WorkerPass123")["token"]

    reference_response = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {user_token}"})

    assert reference_response.status_code == 200
    statuses = reference_response.json()["statuses"]
    assert any(item["status_type"] == "orders" and item["status_status"] == "Новый" for item in statuses)
    assert any(item["status_type"] == "orders" and item["status_status"] == "Собран" for item in statuses)
    assert any(item["status_type"] == "inventory" and item["status_status"] == "Новый" for item in statuses)
    assert any(item["status_type"] == "product_registration" and item["status_status"] == "Новый" for item in statuses)
    assert any(item["status_type"] == "order_products" and item["status_status"] == "Не обработан" for item in statuses)
    assert any(item["status_type"] == "order_products" and item["status_status"] == "Перемещение" for item in statuses)
    assert any(item["status_type"] == "order_products" and item["status_status"] == "Собрано" for item in statuses)
    assert not any(item["status_type"] == "order_products" and item["status_status"] == "Принято на складе" for item in statuses)
    assert len({(item["status_type"], item["status_status"]) for item in statuses}) == len(statuses)


def test_reference_data_restores_missing_default_establishments(client, integration_db_session, integration_user):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.query(Establishment).delete()
    integration_db_session.add(
        Establishment(
            establishment_name="Белка",
            establishment_address=None,
            establishment_owner_user_id=None,
        )
    )
    integration_db_session.commit()

    user_token = login(client, "worker", "WorkerPass123")["token"]

    reference_response = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {user_token}"})

    assert reference_response.status_code == 200
    establishments = reference_response.json()["establishments"]
    establishment_names = {item["establishment_name"] for item in establishments}
    assert {"Белка", "Окто", "Тула"}.issubset(establishment_names)


def test_order_create_succeeds_when_push_dispatch_fails(client, integration_db_session, integration_user, monkeypatch):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()

    user_token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, user_token)

    def failing_push(*args, **kwargs):
        raise RuntimeError("simulated push failure")

    monkeypatch.setattr("app.services.orders.send_push_notification_event", failing_push)

    reference_payload = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {user_token}"}).json()
    establishment_id = reference_payload["establishments"][0]["establishment_id"]
    order_method_id = reference_payload["order_methods"][0]["order_method_id"]

    create_order_response = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_customer": "Марина",
            "order_info": "Лена",
            "items": [
                {
                    "product_article": "TEST-001",
                    "product_name": "Test Product",
                    "order_item_quantity": 1,
                    "order_item_price": "10.00",
                }
            ],
        },
    )

    assert create_order_response.status_code == 201
    order_payload = create_order_response.json()["item"]
    assert order_payload["order_customer"] == "Марина"

    messages_response = client.get(f"{API_PREFIX}/messages?page=1&page_size=20", headers={"Authorization": f"Bearer {user_token}"})
    assert messages_response.status_code == 200
    assert any(item["message_type"] == "order" and item["message_order_id"] == order_payload["order_id"] for item in messages_response.json()["items"])


def test_order_create_allows_method_with_submethods_without_submethod(client, integration_db_session, integration_user):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    user_token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, user_token)

    reference_payload = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {user_token}"}).json()
    establishment_id = reference_payload["establishments"][0]["establishment_id"]
    avito_method = next(item for item in reference_payload["order_methods"] if item["order_method_name"] == "Авито")
    assert avito_method["order_method_sub_methods"]

    create_order_response = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": avito_method["order_method_id"],
            "order_contact_method": "WA",
            "order_customer": "Марина",
            "order_info": "Лена",
            "items": [
                {
                    "product_article": "TEST-CONTACT-001",
                    "product_name": "Test Product",
                    "order_item_quantity": 1,
                    "order_item_price": "10.00",
                }
            ],
        },
    )

    assert create_order_response.status_code == 201
    order_payload = create_order_response.json()["item"]
    assert order_payload["order_sub_method"] is None
    assert order_payload["order_contact_method"] == "WA"


def test_order_create_rejects_unknown_contact_method(client, integration_db_session, integration_user):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    user_token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, user_token)

    reference_payload = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {user_token}"}).json()
    establishment_id = reference_payload["establishments"][0]["establishment_id"]
    order_method_id = reference_payload["order_methods"][0]["order_method_id"]

    create_order_response = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_contact_method": "ZZ",
            "order_customer": "Марина",
            "order_info": "Лена",
            "items": [
                {
                    "product_article": "TEST-CONTACT-002",
                    "product_name": "Test Product",
                    "order_item_quantity": 1,
                    "order_item_price": "10.00",
                }
            ],
        },
    )

    assert create_order_response.status_code == 400


def test_order_inventory_and_product_registration_create_messages(client, integration_db_session, integration_admin, integration_user):
    integration_admin.user_password = hash_password("AdminPass123")
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()

    user_token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, user_token)

    reference_payload = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {user_token}"}).json()
    establishment_id = reference_payload["establishments"][0]["establishment_id"]
    destination_establishment_id = reference_payload["establishments"][1]["establishment_id"]
    avito_method = next(item for item in reference_payload["order_methods"] if item["order_method_name"] == "Авито")
    order_method_id = avito_method["order_method_id"]

    order_response = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_sub_method": "СДЭК",
            "order_customer": "Марина",
            "order_info": "г. Москва, улица Восьмая 6",
            "items": [
                {
                    "product_article": "NEW-001",
                    "product_name": "New Product",
                    "order_item_quantity": 2,
                    "order_item_price": "19.99",
                }
            ],
        },
    )
    assert order_response.status_code == 201
    order_payload = order_response.json()["item"]
    assert order_payload["order_customer"] == "Марина"
    assert order_payload["order_method_name"] == "Авито"
    assert order_payload["order_sub_method"] == "СДЭК"
    assert order_payload["message_id"]
    order_id = order_payload["order_id"]

    comment_response = client.post(
        f"{API_PREFIX}/orders/{order_id}/comments",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"order_comment_text": "Позвонить перед доставкой"},
    )
    assert comment_response.status_code == 201
    comment_payload = comment_response.json()["item"]
    assert comment_payload["order_comment_text"] == "Позвонить перед доставкой"
    assert comment_payload["order_comment_owner_user_id"] == integration_user.user_id
    assert "order_comment_owner_first_name" in comment_payload
    assert "order_comment_owner_second_name" in comment_payload

    upload_order_comment_attachment_response = client.post(
        f"{API_PREFIX}/message-attachments",
        headers={"Authorization": f"Bearer {user_token}"},
        data={"attachment_kind": "photo"},
        files={"file": ("order-photo.jpg", b"fake-order-photo", "image/jpeg")},
    )
    assert upload_order_comment_attachment_response.status_code == 201
    uploaded_order_comment_attachment = upload_order_comment_attachment_response.json()["item"]

    attachment_comment_response = client.post(
        f"{API_PREFIX}/orders/{order_id}/comments",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "attachments": [
                {
                    "attachment_kind": uploaded_order_comment_attachment["attachment_kind"],
                    "attachment_original_filename": uploaded_order_comment_attachment["attachment_original_filename"],
                    "attachment_mime_type": uploaded_order_comment_attachment["attachment_mime_type"],
                    "attachment_storage_key": uploaded_order_comment_attachment["attachment_storage_key"],
                    "attachment_size_bytes": uploaded_order_comment_attachment["attachment_size_bytes"],
                }
            ]
        },
    )
    assert attachment_comment_response.status_code == 201
    attachment_comment_payload = attachment_comment_response.json()["item"]
    assert attachment_comment_payload["order_comment_text"] == ""
    assert len(attachment_comment_payload["attachments"]) == 1
    order_comment_attachment_id = attachment_comment_payload["attachments"][0]["attachment_id"]

    order_comment_media_response = client.get(f"/media/order-comment-attachments/{order_comment_attachment_id}")
    assert order_comment_media_response.status_code == 200
    assert order_comment_media_response.headers["content-type"].startswith("image/jpeg")
    assert order_comment_media_response.content == b"fake-order-photo"

    order_detail_response = client.get(f"{API_PREFIX}/orders/{order_id}", headers={"Authorization": f"Bearer {user_token}"})
    assert order_detail_response.status_code == 200
    assert len(order_detail_response.json()["item"]["items"]) == 1
    assert len(order_detail_response.json()["item"]["comments"]) == 2
    assert len(order_detail_response.json()["item"]["comments"][1]["attachments"]) == 1
    assert order_detail_response.json()["item"]["items"][0]["order_item_status"] == "Не обработан"
    assert order_detail_response.json()["item"]["items"][0]["order_item_status_color"] == "gray"

    # Редактирование своего текстового комментария — PUT меняет текст.
    text_comment_id = comment_payload["order_comment_id"]
    edit_comment_response = client.put(
        f"{API_PREFIX}/orders/{order_id}/comments/{text_comment_id}",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"order_comment_text": "Позвонить за час до доставки"},
    )
    assert edit_comment_response.status_code == 200
    assert edit_comment_response.json()["item"]["order_comment_text"] == "Позвонить за час до доставки"

    # Комментарий-вложение редактировать нельзя (400).
    edit_attachment_response = client.put(
        f"{API_PREFIX}/orders/{order_id}/comments/{attachment_comment_payload['order_comment_id']}",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"order_comment_text": "нельзя"},
    )
    assert edit_attachment_response.status_code == 400

    # Удаление своего комментария чата заказа (текстового) — DELETE вычищает его из карточки.
    delete_missing_response = client.delete(
        f"{API_PREFIX}/orders/{order_id}/comments/999999",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert delete_missing_response.status_code == 404
    delete_comment_response = client.delete(
        f"{API_PREFIX}/orders/{order_id}/comments/{text_comment_id}",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert delete_comment_response.status_code == 204
    after_delete_response = client.get(f"{API_PREFIX}/orders/{order_id}", headers={"Authorization": f"Bearer {user_token}"})
    remaining_comment_ids = [c["order_comment_id"] for c in after_delete_response.json()["item"]["comments"]]
    assert text_comment_id not in remaining_comment_ids
    assert len(remaining_comment_ids) == 1

    order_status_id = next(item for item in reference_payload["statuses"] if item["status_type"] == "orders" and item["status_status"] == "В обработке")["status_id"]
    order_product_status_id = next(item for item in reference_payload["statuses"] if item["status_type"] == "order_products" and item["status_status"] == "Заказ поставщику")["status_id"]
    updated_order_response = client.put(
        f"{API_PREFIX}/orders/{order_id}",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_sub_method": "Авито",
            "order_customer": "Марина Петрова",
            "order_info": "г. Москва, улица Девятая 7",
            "order_status_id": order_status_id,
            "items": [
                {
                    "product_article": "NEW-001",
                    "product_name": "New Product",
                    "order_item_quantity": 5,
                    "order_item_price": "21.50",
                    "order_item_status_id": order_product_status_id,
                    "order_item_supplier": "ООО Восток",
                },
                {
                    "product_article": "NEW-002",
                    "product_name": "Second Product",
                    "order_item_quantity": 1,
                    "order_item_price": "7.00",
                },
            ],
        },
    )
    assert updated_order_response.status_code == 200
    updated_order_payload = updated_order_response.json()["item"]
    assert updated_order_payload["order_status"] == "В обработке"
    assert updated_order_payload["order_customer"] == "Марина Петрова"
    assert updated_order_payload["order_sub_method"] == "Авито"
    assert len(updated_order_payload["items"]) == 2
    assert updated_order_payload["items"][0]["order_item_status"] == "Заказ поставщику"
    assert updated_order_payload["items"][0]["order_item_supplier"] == "ООО Восток"

    supplier_contacts_response = client.get(
        f"{API_PREFIX}/contacts?contact_type=supplier&search=Восток",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert supplier_contacts_response.status_code == 200
    assert any(item["contact_name"] == "ООО Восток" for item in supplier_contacts_response.json()["items"])

    movement_status_id = next(item for item in reference_payload["statuses"] if item["status_type"] == "order_products" and item["status_status"] == "Перемещение")["status_id"]
    movement_update_response = client.put(
        f"{API_PREFIX}/orders/{order_id}",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_sub_method": "Авито",
            "order_customer": "Марина Петрова",
            "order_info": "г. Москва, улица Девятая 7",
            "order_status_id": order_status_id,
            "items": [
                {
                    "product_article": "NEW-001",
                    "product_name": "New Product",
                    "order_item_quantity": 5,
                    "order_item_price": "21.50",
                    "order_item_status_id": movement_status_id,
                    "order_item_source_establishment_id": establishment_id,
                    "order_item_destination_establishment_id": destination_establishment_id,
                    "order_item_checkpoint_started": True,
                }
            ],
        },
    )
    assert movement_update_response.status_code == 200
    movement_item = movement_update_response.json()["item"]["items"][0]
    assert movement_item["order_item_status"] == "Перемещение"
    assert movement_item["order_item_source_establishment_id"] == establishment_id
    assert movement_item["order_item_destination_establishment_id"] == destination_establishment_id
    assert movement_item["order_item_checkpoint_started"] is True
    assert movement_item["order_item_checkpoint_completed"] is False

    inventory_response = client.post(
        f"{API_PREFIX}/inventories",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "inventory_establishment_id": establishment_id,
            "items": [
                {
                    "product_id": 1,
                    "inventory_item_quantity": 3,
                    "inventory_item_cost": "10.00",
                }
            ],
        },
    )
    assert inventory_response.status_code == 201
    assert inventory_response.json()["item"]["inventory_status"] == "Новый"
    assert inventory_response.json()["item"]["inventory_supplier"] is None

    product_registration_response = client.post(
        f"{API_PREFIX}/product-registrations",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "product_registration_establishment_id": establishment_id,
            "product_registration_supplier": "ЗАО Север",
            "items": [
                {
                    "product_id": 1,
                    "product_registration_item_quantity": 4,
                    "product_registration_item_cost": "11.00",
                }
            ],
        },
    )
    assert product_registration_response.status_code == 201
    assert product_registration_response.json()["item"]["product_registration_status"] == "Новый"
    assert product_registration_response.json()["item"]["product_registration_supplier"] == "ЗАО Север"

    messages_response = client.get(f"{API_PREFIX}/messages?page=1&page_size=20", headers={"Authorization": f"Bearer {user_token}"})
    assert messages_response.status_code == 200
    messages_payload = messages_response.json()["items"]
    message_types = {item["message_type"] for item in messages_payload}
    assert {"order", "inventory", "product_registration"}.issubset(message_types)
    assert any(item["message_type"] == "order" and item["message_status"] == "В обработке" and item["message_status_color"] == "#3b82f6" for item in messages_payload)


def test_order_audit_payload_contains_field_and_item_changes(client, integration_db_session, integration_admin, integration_user):
    integration_admin.user_password = hash_password("AdminPass123")
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()

    admin_token = login(client, "admin", "AdminPass123")["token"]
    user_token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, user_token)

    reference_payload = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {user_token}"}).json()
    establishment_id = reference_payload["establishments"][0]["establishment_id"]
    order_method_id = next(item for item in reference_payload["order_methods"] if item["order_method_name"] == "Авито")["order_method_id"]
    new_status_id = next(item for item in reference_payload["statuses"] if item["status_type"] == "orders" and item["status_status"] == "Новый")["status_id"]
    processing_status_id = next(item for item in reference_payload["statuses"] if item["status_type"] == "orders" and item["status_status"] == "В обработке")["status_id"]
    order_product_status_id = next(item for item in reference_payload["statuses"] if item["status_type"] == "order_products" and item["status_status"] == "Заказ поставщику")["status_id"]

    create_response = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_sub_method": "СДЭК",
            "order_customer": "Марина",
            "order_info": "Москва, первая линия",
            "items": [
                {
                    "product_article": "AUD-001",
                    "product_name": "Audit Product",
                    "order_item_quantity": 2,
                    "order_item_price": "19.99",
                }
            ],
        },
    )
    assert create_response.status_code == 201
    order_id = create_response.json()["item"]["order_id"]

    create_audit_response = client.get(
        f"{API_PREFIX}/audit-events?entity_type=order&entity_id={order_id}&event_type={EVENT_TYPE_ORDER_CREATE}&page=1&page_size=10",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert create_audit_response.status_code == 200
    create_audit_item = create_audit_response.json()["items"][0]
    assert create_audit_item["actor_user_login"] == "worker"
    assert create_audit_item["event_payload"]["items_count"] == 1
    assert create_audit_item["event_payload"]["order"]["order_customer"] == "Марина"

    update_response = client.put(
        f"{API_PREFIX}/orders/{order_id}",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_sub_method": "Авито",
            "order_customer": "Марина Петрова",
            "order_info": "Москва, вторая линия",
            "order_status_id": processing_status_id,
            "items": [
                {
                    "product_article": "AUD-001",
                    "product_name": "Audit Product",
                    "order_item_quantity": 5,
                    "order_item_price": "21.50",
                    "order_item_status_id": order_product_status_id,
                },
                {
                    "product_article": "AUD-002",
                    "product_name": "Second Audit Product",
                    "order_item_quantity": 1,
                    "order_item_price": "7.00",
                },
            ],
        },
    )
    assert update_response.status_code == 200

    update_audit_response = client.get(
        f"{API_PREFIX}/audit-events?entity_type=order&entity_id={order_id}&event_type={EVENT_TYPE_ORDER_UPDATE}&page=1&page_size=10",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert update_audit_response.status_code == 200
    update_audit_item = update_audit_response.json()["items"][0]
    changed_fields = update_audit_item["event_payload"]["changed_fields"]
    assert changed_fields["order_customer"] == {"from": "Марина", "to": "Марина Петрова"}
    assert changed_fields["order_status"] == {"from": "Новый", "to": "В обработке"}
    assert update_audit_item["event_payload"]["items"]["before_count"] == 1
    assert update_audit_item["event_payload"]["items"]["after_count"] == 2
    assert len(update_audit_item["event_payload"]["items"]["added"]) == 1
    assert len(update_audit_item["event_payload"]["items"]["updated"]) == 1
    assert update_audit_item["event_payload"]["items"]["updated"][0]["changes"]["order_item_quantity"] == {"from": 2, "to": 5}
    assert update_audit_item["event_payload"]["items"]["updated"][0]["changes"]["order_item_price"] == {"from": "19.99", "to": "21.50"}

    status_update_response = client.put(
        f"{API_PREFIX}/orders/{order_id}/status",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"order_status_id": new_status_id},
    )
    assert status_update_response.status_code == 200

    status_audit_response = client.get(
        f"{API_PREFIX}/audit-events?entity_type=order&entity_id={order_id}&event_type={EVENT_TYPE_ORDER_UPDATE}&page=1&page_size=10",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert status_audit_response.status_code == 200
    status_audit_item = status_audit_response.json()["items"][0]
    assert status_audit_item["event_payload"]["changed_fields"]["order_status"] == {"from": "В обработке", "to": "Новый"}
    assert status_audit_item["event_payload"]["items"]["added"] == []
    assert status_audit_item["event_payload"]["items"]["removed"] == []
    assert status_audit_item["event_payload"]["items"]["updated"] == []


def test_order_history_returns_humanized_events_for_regular_user(client, integration_db_session, integration_admin, integration_user):
    integration_admin.user_password = hash_password("AdminPass123")
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()

    login(client, "admin", "AdminPass123")
    user_token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, user_token)

    reference_payload = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {user_token}"}).json()
    establishment_id = reference_payload["establishments"][0]["establishment_id"]
    order_method_id = next(item for item in reference_payload["order_methods"] if item["order_method_name"] == "Авито")["order_method_id"]
    processing_status_id = next(item for item in reference_payload["statuses"] if item["status_type"] == "orders" and item["status_status"] == "В обработке")["status_id"]
    order_product_status_id = next(item for item in reference_payload["statuses"] if item["status_type"] == "order_products" and item["status_status"] == "Заказ поставщику")["status_id"]

    create_response = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_sub_method": "СДЭК",
            "order_customer": "Марина",
            "items": [{"product_article": "HIST-001", "product_name": "History Product", "order_item_quantity": 2, "order_item_price": "10.00"}],
        },
    )
    assert create_response.status_code == 201
    order_id = create_response.json()["item"]["order_id"]

    # Смена статуса заказа на «В обработке» + статуса товаров на «Заказано» одним обновлением.
    update_response = client.put(
        f"{API_PREFIX}/orders/{order_id}",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_sub_method": "СДЭК",
            "order_customer": "Марина",
            "order_status_id": processing_status_id,
            "items": [{"product_article": "HIST-001", "product_name": "History Product", "order_item_quantity": 2, "order_item_price": "10.00", "order_item_status_id": order_product_status_id}],
        },
    )
    assert update_response.status_code == 200

    # Обычный пользователь (не админ) должен видеть историю своего заказа.
    history_response = client.get(f"{API_PREFIX}/orders/{order_id}/history", headers={"Authorization": f"Bearer {user_token}"})
    assert history_response.status_code == 200
    entries = history_response.json()["items"]
    texts = [entry["text"] for entry in entries]

    assert "создал заказ" in texts
    assert "сменил статус заказа на «В обработке»" in texts
    # Один товар — история называет его поимённо.
    assert "сменил статус товара «History Product» на «Заказ поставщику»" in texts
    assert all(entry["actor_name"] for entry in entries)

    # Новые события сверху: создание (самое старое) — последним в списке.
    assert texts[-1] == "создал заказ"


def test_order_history_item_status_lists_product_names():
    # Два товара в один статус — группируем с перечислением наименований.
    payload = {
        "items": {
            "updated": [
                {"changes": {"order_item_status": {"to": "В наличии"}}, "after": {"order_item_name": "Товар A"}},
                {"changes": {"order_item_status": {"to": "В наличии"}}, "after": {"order_item_name": "Товар B"}},
            ]
        }
    }
    texts = [text for _, text in _order_update_history_texts(payload)]
    assert texts == ['сменил статус товаров на «В наличии»: «Товар A», «Товар B»']

    # Один товар — называем поимённо.
    single = {"items": {"updated": [{"changes": {"order_item_status": {"to": "Собрано"}}, "after": {"order_item_name": "Только один"}}]}}
    assert [t for _, t in _order_update_history_texts(single)] == ['сменил статус товара «Только один» на «Собрано»']


def test_order_history_entry_for_cdek_waybill():
    event = SimpleNamespace(
        event_type=EVENT_TYPE_CDEK_WAYBILL_CREATE,
        event_payload={"cdek_track_number": "1234567890"},
        created_at=None,
        audit_event_id=7,
        actor=None,
    )
    entries = _order_history_entries_for_event(event)
    assert len(entries) == 1
    assert entries[0]["kind"] == "cdek"
    assert entries[0]["text"] == "создал накладную СДЭК №1234567890"


def test_cdek_waybill_track_backfilled_into_audit(integration_db_session, integration_user):
    from app.core.audit_types import ENTITY_TYPE_CDEK
    from app.services.audit import log_audit_event
    from app.services.cdek_orders import record_waybill_track_in_audit
    from app.repositories.audit_events import AuditEventRepository

    order_id = 987654
    # Событие создания накладной без номера (трек ещё не присвоен СДЭК).
    log_audit_event(
        integration_db_session,
        actor_user_id=integration_user.user_id,
        entity_type=ENTITY_TYPE_CDEK,
        entity_id=order_id,
        event_type=EVENT_TYPE_CDEK_WAYBILL_CREATE,
        event_payload={"order_id": order_id, "cdek_track_number": None},
    )

    # Трек пришёл асинхронно → бэкфиллим в существующее событие.
    record_waybill_track_in_audit(integration_db_session, order_id, "1002233445")

    rows, _ = AuditEventRepository(integration_db_session).list(
        actor_user_id=None, entity_type=ENTITY_TYPE_CDEK, entity_id=order_id,
        event_type=EVENT_TYPE_CDEK_WAYBILL_CREATE, date_from=None, date_to=None, page=1, page_size=10,
    )
    assert rows[0].event_payload["cdek_track_number"] == "1002233445"
    # Актор-создатель сохранён.
    assert rows[0].actor_user_id == integration_user.user_id

    # Повторный вызов с другим номером не перезатирает уже проставленный.
    record_waybill_track_in_audit(integration_db_session, order_id, "9999999999")
    rows2, _ = AuditEventRepository(integration_db_session).list(
        actor_user_id=None, entity_type=ENTITY_TYPE_CDEK, entity_id=order_id,
        event_type=EVENT_TYPE_CDEK_WAYBILL_CREATE, date_from=None, date_to=None, page=1, page_size=10,
    )
    assert rows2[0].event_payload["cdek_track_number"] == "1002233445"


def test_cdek_helper_posts_waybill_comment_bypassing_access(client, integration_db_session, integration_admin):
    from fastapi import HTTPException
    from app.schemas.orders import OrderCommentCreatePayload
    from app.services.cdek_chat import ensure_cdek_helper
    from app.services.orders import OrderService

    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    admin_token = login(client, "admin", "AdminPass123")["token"]
    ref = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {admin_token}"}).json()
    est = ref["establishments"][0]["establishment_id"]
    method = next(m for m in ref["order_methods"] if m["order_method_name"] == "Авито")["order_method_id"]
    order = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "order_establishment_id": est, "order_method_id": method, "order_sub_method": "СДЭК",
            "order_customer": "Клиент",
            "items": [{"product_article": "CDEK-1", "product_name": "P", "order_item_quantity": 1, "order_item_price": "1.00"}],
        },
    ).json()["item"]
    order_id = order["order_id"]

    # Бот СДЭК создаётся как системный пользователь без ролей на складах.
    helper = ensure_cdek_helper(integration_db_session)
    assert helper["user_login"] == "cdek_helper"
    payload = OrderCommentCreatePayload(order_comment_text="Накладные СДЭК готовы")

    # Обычный путь (с проверкой доступа) для бота падает 404 — как было в проде.
    raised_404 = False
    try:
        OrderService(integration_db_session).add_order_comment(order_id, payload, helper, enforce_access=True)
    except HTTPException as exc:
        raised_404 = exc.status_code == 404
    assert raised_404

    # Системный путь (enforce_access=False) постит от имени бота.
    res = OrderService(integration_db_session).add_order_comment(order_id, payload, helper, enforce_access=False)
    assert res["order_comment_owner_user_login"] == "cdek_helper"


def test_admin_activation_sets_verified_user(client, integration_db_session, integration_admin):
    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()

    admin_token = login(client, "admin", "AdminPass123")["token"]
    create_response = client.post(
        f"{API_PREFIX}/users",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "user_login": "inactive_new_user",
            "user_password": "UserPass123",
            "user_admin": False,
            "user_active": False,
            "user_first_name": "Inactive",
            "user_second_name": "New",
            "user_age": 22,
            "user_address": "Zero Street",
        },
    )
    assert create_response.status_code == 201
    created_user_id = create_response.json()["item"]["user_id"]

    activate_response = client.put(
        f"{API_PREFIX}/users/{created_user_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"user_active": True},
    )
    assert activate_response.status_code == 200
    assert activate_response.json()["item"]["user_verified_user_id"] == integration_admin.user_id

    created_user = integration_db_session.query(User).filter(User.user_id == created_user_id).one()
    assert created_user.user_verified_user_id == integration_admin.user_id


def test_order_info_can_be_empty_on_create_and_update(client, integration_db_session, integration_admin, integration_user):
    integration_admin.user_password = hash_password("AdminPass123")
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()

    user_token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, user_token)

    reference_payload = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {user_token}"}).json()
    establishment_id = reference_payload["establishments"][0]["establishment_id"]
    order_method_id = reference_payload["order_methods"][0]["order_method_id"]
    order_status_id = next(item for item in reference_payload["statuses"] if item["status_type"] == "orders" and item["status_status"] == "Новый")["status_id"]

    create_response = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_customer": "Марина",
            "order_info": "",
            "items": [
                {
                    "product_article": "EMPTY-INFO-001",
                    "product_name": "Test Product",
                    "order_item_quantity": 1,
                    "order_item_price": "10.00",
                }
            ],
        },
    )
    assert create_response.status_code == 201
    created_order = create_response.json()["item"]
    assert created_order["order_info"] == ""

    update_response = client.put(
        f"{API_PREFIX}/orders/{created_order['order_id']}",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_customer": "Марина",
            "order_info": "",
            "order_status_id": order_status_id,
            "items": [
                {
                    "product_article": "EMPTY-INFO-001",
                    "product_name": "Test Product",
                    "order_item_quantity": 1,
                    "order_item_price": "10.00",
                }
            ],
        },
    )
    assert update_response.status_code == 200
    assert update_response.json()["item"]["order_info"] == ""


def test_admin_can_import_products_from_xlsx(client, integration_db_session, integration_admin):
    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()

    admin_token = login(client, "admin", "AdminPass123")["token"]

    existing_product_response = client.post(
        f"{API_PREFIX}/products",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "product_article": "EXIST-1",
            "product_name": "Old Name",
            "product_cost_usd": "7.00",
        },
    )
    assert existing_product_response.status_code == 201

    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Артикул", "Наименование", "ignored", "cost_usd"])
    sheet.append([None, "Секция", None, None])
    sheet.append(["EXIST-1", "New Name", None, "8,50"])
    sheet.append(["000777", "Imported Product", None, 12.34])

    from io import BytesIO

    buffer = BytesIO()
    workbook.save(buffer)

    import_response = client.post(
        f"{API_PREFIX}/products/import-xlsx",
        headers={"Authorization": f"Bearer {admin_token}"},
        files={"file": ("products.xlsx", buffer.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )

    assert import_response.status_code == 200
    payload = import_response.json()["item"]
    assert payload["status"] in {"queued", "running"}
    assert payload["total_rows"] == 3
    job_id = payload["job_id"]

    final_payload = None
    for _ in range(40):
        status_response = client.get(f"{API_PREFIX}/products/import-xlsx/{job_id}", headers={"Authorization": f"Bearer {admin_token}"})
        assert status_response.status_code == 200
        final_payload = status_response.json()["item"]
        if final_payload["status"] in {"completed", "failed"}:
            break
        import time
        time.sleep(0.05)

    assert final_payload is not None
    assert final_payload["status"] == "completed"
    assert final_payload["created"] == 1
    assert final_payload["updated"] == 1
    assert final_payload["skipped"] == 1

    products_response = client.get(f"{API_PREFIX}/products?search=000777", headers={"Authorization": f"Bearer {admin_token}"})
    assert products_response.status_code == 200
    created_product = next(item for item in products_response.json()["items"] if item["product_article"] == "000777")
    assert created_product["product_name"] == "Imported Product"
    assert created_product["product_cost_usd"] == "12.34"

    updated_response = client.get(f"{API_PREFIX}/products?search=EXIST-1", headers={"Authorization": f"Bearer {admin_token}"})
    assert updated_response.status_code == 200
    updated_product = next(item for item in updated_response.json()["items"] if item["product_article"] == "EXIST-1")
    assert updated_product["product_name"] == "New Name"
    assert updated_product["product_cost_usd"] == "8.50"

def _add_user(db_session, *, login, first_name, second_name, active=True, password="WorkerPass123"):
    user = User(
        user_login=login,
        user_password=hash_password(password),
        user_admin=False,
        user_active=active,
        user_first_name=first_name,
        user_second_name=second_name,
        user_age=30,
        user_address="Somewhere",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def test_chat_participants_returns_active_users_for_non_admin(client, integration_db_session, integration_user):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    manager = _add_user(integration_db_session, login="manager", first_name="Stanislav", second_name="Kirillov")
    _add_user(integration_db_session, login="ghost", first_name="In", second_name="Active", active=False)

    user_token = login(client, "worker", "WorkerPass123")["token"]
    response = client.get(f"{API_PREFIX}/users/participants", headers={"Authorization": f"Bearer {user_token}"})

    assert response.status_code == 200
    logins = {item["user_login"] for item in response.json()["items"]}
    assert "worker" in logins
    assert "manager" in logins
    assert "ghost" not in logins
    manager_item = next(item for item in response.json()["items"] if item["user_login"] == "manager")
    assert manager_item["user_first_name"] == "Stanislav"
    assert manager_item["user_second_name"] == "Kirillov"
    assert "user_id" in manager_item


def test_message_create_sends_mention_push_to_active_mentioned_users(client, integration_db_session, integration_user, monkeypatch):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    manager = _add_user(integration_db_session, login="manager", first_name="Stanislav", second_name="Kirillov")
    ghost = _add_user(integration_db_session, login="ghost", first_name="In", second_name="Active", active=False)

    captured = {}

    def fake_mention_push(db, *, recipient_user_ids, sender_name, context, entity_id):
        captured["recipient_user_ids"] = recipient_user_ids
        captured["context"] = context
        captured["sender_name"] = sender_name
        return len(recipient_user_ids)

    monkeypatch.setattr("app.services.messages.send_mention_push_event", fake_mention_push)

    user_token = login(client, "worker", "WorkerPass123")["token"]
    response = client.post(
        f"{API_PREFIX}/messages",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "message_type": "message",
            "message_text": "@Kirillov Stanislav привет",
            "mentioned_user_ids": [manager.user_id, ghost.user_id, integration_user.user_id],
        },
    )

    assert response.status_code == 201
    assert captured["recipient_user_ids"] == [manager.user_id]
    assert captured["context"] == "chat"
    assert "Worker" in captured["sender_name"]


def test_order_update_sends_push_when_items_added_or_removed(client, integration_db_session, integration_user, monkeypatch):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    user_token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, user_token)

    reference_payload = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {user_token}"}).json()
    establishment_id = reference_payload["establishments"][0]["establishment_id"]
    order_method_id = next(item for item in reference_payload["order_methods"] if item["order_method_name"] == "Самовывоз")["order_method_id"]

    def item(article, name):
        return {"product_article": article, "product_name": name, "order_item_quantity": 1, "order_item_price": "10.00"}

    create_response = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_customer": "Марина",
            "order_info": "Лена",
            "items": [item("CHG-1", "First")],
        },
    )
    assert create_response.status_code == 201
    order = create_response.json()["item"]

    captured = []
    monkeypatch.setattr(
        "app.services.orders.send_order_change_push_event",
        lambda db, **kwargs: captured.append(kwargs) or 1,
    )

    base_update = {
        "order_establishment_id": establishment_id,
        "order_method_id": order_method_id,
        "order_customer": "Марина",
        "order_info": "Лена",
        "order_status_id": order["order_status_id"],
    }

    add_response = client.put(
        f"{API_PREFIX}/orders/{order['order_id']}",
        headers={"Authorization": f"Bearer {user_token}"},
        json={**base_update, "items": [item("CHG-1", "First"), item("CHG-2", "Second")]},
    )
    assert add_response.status_code == 200
    assert captured[-1]["added_count"] == 1
    assert captured[-1]["removed_count"] == 0

    remove_response = client.put(
        f"{API_PREFIX}/orders/{order['order_id']}",
        headers={"Authorization": f"Bearer {user_token}"},
        json={**base_update, "items": [item("CHG-1", "First")]},
    )
    assert remove_response.status_code == 200
    assert captured[-1]["added_count"] == 0
    assert captured[-1]["removed_count"] == 1


def test_order_update_does_not_push_when_items_unchanged(client, integration_db_session, integration_user, monkeypatch):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    user_token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, user_token)

    reference_payload = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {user_token}"}).json()
    establishment_id = reference_payload["establishments"][0]["establishment_id"]
    order_method_id = next(item for item in reference_payload["order_methods"] if item["order_method_name"] == "Самовывоз")["order_method_id"]

    create_response = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_customer": "Марина",
            "order_info": "Лена",
            "items": [{"product_article": "UNCH-1", "product_name": "Item", "order_item_quantity": 1, "order_item_price": "10.00"}],
        },
    )
    assert create_response.status_code == 201
    order = create_response.json()["item"]

    captured = []
    monkeypatch.setattr(
        "app.services.orders.send_order_change_push_event",
        lambda db, **kwargs: captured.append(kwargs) or 1,
    )

    update_response = client.put(
        f"{API_PREFIX}/orders/{order['order_id']}",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_customer": "Марина Новая",
            "order_info": "Лена",
            "order_status_id": order["order_status_id"],
            "items": [{"product_article": "UNCH-1", "product_name": "Item", "order_item_quantity": 5, "order_item_price": "20.00"}],
        },
    )
    assert update_response.status_code == 200
    assert captured == []


def _create_simple_order(client, token, **extra):
    ref = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {token}"}).json()
    establishment_id = ref["establishments"][0]["establishment_id"]
    order_method_id = ref["order_methods"][0]["order_method_id"]
    response = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_customer": "Клиент",
            "order_info": "инфо",
            "items": [{"product_article": "DEL-001", "product_name": "Del Product", "order_item_quantity": 1, "order_item_price": "10.00"}],
            **extra,
        },
    )
    assert response.status_code == 201
    return response.json()["item"]["order_id"]


def test_delete_order_by_owner_removes_order_and_tombstones_card(client, integration_db_session, integration_user):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, token)
    order_id = _create_simple_order(client, token)

    messages = client.get(f"{API_PREFIX}/messages?page=1&page_size=20", headers={"Authorization": f"Bearer {token}"}).json()["items"]
    assert any(m["message_type"] == "order" and m["message_order_id"] == order_id for m in messages)

    delete_response = client.delete(f"{API_PREFIX}/orders/{order_id}", headers={"Authorization": f"Bearer {token}"})
    assert delete_response.status_code == 204

    assert client.get(f"{API_PREFIX}/orders/{order_id}", headers={"Authorization": f"Bearer {token}"}).status_code == 404
    messages_after = client.get(f"{API_PREFIX}/messages?page=1&page_size=20", headers={"Authorization": f"Bearer {token}"}).json()["items"]
    assert not any(m.get("message_order_id") == order_id for m in messages_after)


def test_delete_order_forbidden_for_non_owner_non_admin(client, integration_db_session, integration_user):
    integration_user.user_password = hash_password("WorkerPass123")
    other = User(user_login="worker2", user_password=hash_password("Worker2Pass123"), user_admin=False, user_active=True, user_first_name="Worker2", user_second_name="User", user_age=27, user_address="Street 2")
    integration_db_session.add(other)
    integration_db_session.commit()
    owner_token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, owner_token)
    other_token = login(client, "worker2", "Worker2Pass123")["token"]

    est_id = _first_establishment_ids(client, owner_token, 1)[0]
    order_id = _create_simple_order(client, owner_token)
    # worker2 видит склад заказа (view=establishment), но удаляет только свои
    # (delete_scope=own) → чужой заказ удалить не может → 403.
    _set_profile_db(integration_db_session, other, establishment_ids=[est_id], view_scope="establishment", delete_scope="own")
    forbidden = client.delete(f"{API_PREFIX}/orders/{order_id}", headers={"Authorization": f"Bearer {other_token}"})
    assert forbidden.status_code == 403
    assert client.get(f"{API_PREFIX}/orders/{order_id}", headers={"Authorization": f"Bearer {owner_token}"}).status_code == 200


def test_delete_order_allowed_for_admin(client, integration_db_session, integration_user, integration_admin):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    owner_token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, owner_token)
    admin_token = login(client, "admin", "AdminPass123")["token"]

    order_id = _create_simple_order(client, owner_token)
    assert client.delete(f"{API_PREFIX}/orders/{order_id}", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 204
    assert client.get(f"{API_PREFIX}/orders/{order_id}", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 404


def _first_establishment_ids(client, token, n=2):
    ref = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {token}"}).json()
    ests = ref["establishments"]
    return [e["establishment_id"] for e in ests[:n]]


def test_admin_sets_permission_profile_and_it_reaches_user(client, integration_db_session, integration_user, integration_admin):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    admin_token = login(client, "admin", "AdminPass123")["token"]
    est = _first_establishment_ids(client, admin_token, 2)

    resp = _set_profile_api(client, admin_token, integration_user.user_id,
                            establishment_ids=est, view_scope="establishment", can_create=True, edit_scope="own", delete_scope="own")
    assert resp.status_code == 200
    roles = {r["establishment_id"]: r for r in resp.json()["item"]["user_establishment_roles"]}
    assert set(roles) == set(est)
    assert roles[est[0]]["view_scope"] == "establishment" and roles[est[0]]["can_create"] is True
    assert roles[est[0]]["edit_scope"] == "own" and roles[est[0]]["delete_scope"] == "own"

    # настройки доходят до пользователя при логине
    user = login(client, "worker", "WorkerPass123")["user"]
    user_roles = {r["establishment_id"]: r for r in user["user_establishment_roles"]}
    assert set(user_roles) == set(est) and user_roles[est[0]]["edit_scope"] == "own"


def test_set_permissions_replaces_previous(client, integration_db_session, integration_user, integration_admin):
    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    admin_token = login(client, "admin", "AdminPass123")["token"]
    est = _first_establishment_ids(client, admin_token, 2)
    uid = integration_user.user_id

    _set_profile_api(client, admin_token, uid, establishment_ids=[est[0]], view_scope="establishment")
    resp = _set_profile_api(client, admin_token, uid, establishment_ids=[est[1]], view_scope="own", edit_scope="establishment")
    roles = {r["establishment_id"]: r for r in resp.json()["item"]["user_establishment_roles"]}
    assert set(roles) == {est[1]}  # доступ к est[0] снят
    assert roles[est[1]]["view_scope"] == "own" and roles[est[1]]["edit_scope"] == "establishment"


def test_non_admin_cannot_set_permissions(client, integration_db_session, integration_user, integration_admin):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    worker_token = login(client, "worker", "WorkerPass123")["token"]
    est = _first_establishment_ids(client, worker_token, 1)
    resp = _set_profile_api(client, worker_token, integration_user.user_id, establishment_ids=est, view_scope="establishment")
    assert resp.status_code == 403


def test_admin_can_delete_other_users_chat_message(client, integration_db_session, integration_user, integration_admin):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    worker_token = login(client, "worker", "WorkerPass123")["token"]
    admin_token = login(client, "admin", "AdminPass123")["token"]

    mid = client.post(f"{API_PREFIX}/messages", headers={"Authorization": f"Bearer {worker_token}"},
                      json={"message_type": "message", "message_text": "чужое сообщение"}).json()["item"]["message_id"]

    # админ удаляет чужое сообщение → 204
    assert client.delete(f"{API_PREFIX}/messages/{mid}", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 204


def test_non_admin_cannot_delete_other_users_message(client, integration_db_session, integration_user, integration_admin):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    worker_token = login(client, "worker", "WorkerPass123")["token"]
    admin_token = login(client, "admin", "AdminPass123")["token"]

    # сообщение от админа, обычный пользователь пытается удалить → 403
    mid = client.post(f"{API_PREFIX}/messages", headers={"Authorization": f"Bearer {admin_token}"},
                      json={"message_type": "message", "message_text": "сообщение админа"}).json()["item"]["message_id"]
    assert client.delete(f"{API_PREFIX}/messages/{mid}", headers={"Authorization": f"Bearer {worker_token}"}).status_code == 403


def test_orders_list_scoped_by_profile(client, integration_db_session, integration_user, integration_admin):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    admin_token = login(client, "admin", "AdminPass123")["token"]
    worker_token = login(client, "worker", "WorkerPass123")["token"]
    est = _first_establishment_ids(client, admin_token, 2)
    ref = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {admin_token}"}).json()
    method_id = ref["order_methods"][0]["order_method_id"]

    def make_order(token, establishment_id, customer):
        return client.post(f"{API_PREFIX}/orders", headers={"Authorization": f"Bearer {token}"},
            json={"order_establishment_id": establishment_id, "order_method_id": method_id, "order_customer": customer, "order_info": "x",
                  "items": [{"product_article": "SC-1", "product_name": "P", "order_item_quantity": 1, "order_item_price": "5.00"}]}).json()["item"]["order_id"]

    o_est0 = make_order(admin_token, est[0], "склад 0")
    o_est1 = make_order(admin_token, est[1], "склад 1")

    def worker_ids():
        return {o["order_id"] for o in client.get(f"{API_PREFIX}/orders?page=1&page_size=100", headers={"Authorization": f"Bearer {worker_token}"}).json()["items"]}

    # view=establishment, член только est[0] + может создавать → видит est[0], не est[1]
    _set_profile_db(integration_db_session, integration_user, establishment_ids=[est[0]], view_scope="establishment", can_create=True, edit_scope="own")
    own0 = make_order(worker_token, est[0], "мой на складе 0")
    ids = worker_ids()
    assert o_est0 in ids and own0 in ids
    assert o_est1 not in ids

    # view=own → видит только свои
    _set_profile_db(integration_db_session, integration_user, establishment_ids=[est[0]], view_scope="own")
    ids_own = worker_ids()
    assert own0 in ids_own
    assert o_est0 not in ids_own and o_est1 not in ids_own

    # член ОБОИХ складов (view=establishment на каждом) → видит всё из обоих
    _set_profile_db(integration_db_session, integration_user, establishment_ids=[est[0], est[1]], view_scope="establishment")
    ids_both = worker_ids()
    assert {o_est0, o_est1, own0}.issubset(ids_both)


def test_inventories_and_registrations_scoped_to_accessible_establishments(client, integration_db_session, integration_user, integration_admin):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    admin_token = login(client, "admin", "AdminPass123")["token"]
    worker_token = login(client, "worker", "WorkerPass123")["token"]
    est = _first_establishment_ids(client, admin_token, 2)

    def make_inv(est_id):
        return client.post(f"{API_PREFIX}/inventories", headers={"Authorization": f"Bearer {admin_token}"},
            json={"inventory_establishment_id": est_id,
                  "items": [{"product_article": "IV-1", "product_name": "P", "inventory_item_quantity": 1, "inventory_item_cost": "10.00"}]}).json()["item"]["inventory_id"]

    def make_reg(est_id):
        return client.post(f"{API_PREFIX}/product-registrations", headers={"Authorization": f"Bearer {admin_token}"},
            json={"product_registration_establishment_id": est_id, "product_registration_supplier": "Поставщик",
                  "items": [{"product_article": "RG-1", "product_name": "P", "product_registration_item_quantity": 1, "product_registration_item_cost": "10.00"}]}).json()["item"]["product_registration_id"]

    inv0, inv1 = make_inv(est[0]), make_inv(est[1])
    reg0, reg1 = make_reg(est[0]), make_reg(est[1])

    # worker: view=establishment, член только est[0] → видит только est[0]
    _set_profile_db(integration_db_session, integration_user, establishment_ids=[est[0]], view_scope="establishment")

    inv_ids = {i["inventory_id"] for i in client.get(f"{API_PREFIX}/inventories?page=1&page_size=100", headers={"Authorization": f"Bearer {worker_token}"}).json()["items"]}
    assert inv0 in inv_ids and inv1 not in inv_ids
    reg_ids = {r["product_registration_id"] for r in client.get(f"{API_PREFIX}/product-registrations?page=1&page_size=100", headers={"Authorization": f"Bearer {worker_token}"}).json()["items"]}
    assert reg0 in reg_ids and reg1 not in reg_ids

    # одиночный доступ: недоступный склад → 404
    assert client.get(f"{API_PREFIX}/inventories/{inv1}", headers={"Authorization": f"Bearer {worker_token}"}).status_code == 404
    assert client.get(f"{API_PREFIX}/inventories/{inv0}", headers={"Authorization": f"Bearer {worker_token}"}).status_code == 200


def _set_profile_db(db_session, user, *, establishment_ids=(), view_scope="establishment", can_create=False, edit_scope="none", delete_scope="none"):
    # Задать права по складам напрямую через БД (для тестов прав). Один и тот же набор
    # scope применяется к каждому складу из establishment_ids. Прежние членства чистим.
    for existing in db_session.query(UserEstablishmentRole).filter(UserEstablishmentRole.user_establishment_role_user_id == user.user_id).all():
        db_session.delete(existing)
    db_session.flush()
    for establishment_id in dict.fromkeys(establishment_ids):
        db_session.add(UserEstablishmentRole(
            user_establishment_role_user_id=user.user_id,
            user_establishment_role_establishment_id=establishment_id,
            user_establishment_role_view_scope=view_scope,
            user_establishment_role_can_create=can_create,
            user_establishment_role_edit_scope=edit_scope,
            user_establishment_role_delete_scope=delete_scope,
        ))
    db_session.commit()


def _set_profile_api(client, admin_token, user_id, *, establishment_ids, view_scope="establishment", can_create=False, edit_scope="none", delete_scope="none"):
    establishments = [{"establishment_id": e, "view_scope": view_scope, "can_create": can_create, "edit_scope": edit_scope, "delete_scope": delete_scope} for e in establishment_ids]
    return client.put(
        f"{API_PREFIX}/users/{user_id}/permissions",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"establishments": establishments},
    )


def _grant_full_access(client, db_session, user, token):
    # Полный доступ (менеджер) на всех складах — чтобы функциональные тесты работали.
    ref = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {token}"}).json()
    _set_profile_db(db_session, user, establishment_ids=[e["establishment_id"] for e in ref["establishments"]],
                    view_scope="establishment", can_create=True, edit_scope="establishment", delete_scope="establishment")


def _orders_status_id(client, token):
    ref = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {token}"}).json()
    return next(s["status_id"] for s in ref["statuses"] if s["status_type"] == "orders")


def test_edit_scope_none_forbids_edit_establishment_allows(client, integration_db_session, integration_user, integration_admin):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    admin_token = login(client, "admin", "AdminPass123")["token"]
    worker_token = login(client, "worker", "WorkerPass123")["token"]
    est = _first_establishment_ids(client, admin_token, 1)[0]
    order_id = _create_simple_order(client, admin_token)  # владелец — админ
    new_status = _orders_status_id(client, admin_token)

    # view=establishment, edit=none (просмотр) → видит, но менять нельзя → 403
    _set_profile_db(integration_db_session, integration_user, establishment_ids=[est], view_scope="establishment", edit_scope="none")
    assert client.get(f"{API_PREFIX}/orders/{order_id}", headers={"Authorization": f"Bearer {worker_token}"}).status_code == 200
    assert client.put(f"{API_PREFIX}/orders/{order_id}/status", headers={"Authorization": f"Bearer {worker_token}"}, json={"order_status_id": new_status}).status_code == 403

    # edit=establishment (менеджер) → правит любой заказ склада → 200
    _set_profile_db(integration_db_session, integration_user, establishment_ids=[est], view_scope="establishment", edit_scope="establishment")
    assert client.put(f"{API_PREFIX}/orders/{order_id}/status", headers={"Authorization": f"Bearer {worker_token}"}, json={"order_status_id": new_status}).status_code == 200


def test_edit_scope_own_edits_own_not_others(client, integration_db_session, integration_user, integration_admin):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    admin_token = login(client, "admin", "AdminPass123")["token"]
    worker_token = login(client, "worker", "WorkerPass123")["token"]
    est = _first_establishment_ids(client, admin_token, 1)[0]
    others_order = _create_simple_order(client, admin_token)  # владелец — админ
    new_status = _orders_status_id(client, admin_token)

    # editor: view=establishment, can_create, edit=own → свои правит, чужие — нет
    _set_profile_db(integration_db_session, integration_user, establishment_ids=[est], view_scope="establishment", can_create=True, edit_scope="own")
    own_order = _create_simple_order(client, worker_token)
    assert client.put(f"{API_PREFIX}/orders/{own_order}/status", headers={"Authorization": f"Bearer {worker_token}"}, json={"order_status_id": new_status}).status_code == 200
    assert client.put(f"{API_PREFIX}/orders/{others_order}/status", headers={"Authorization": f"Bearer {worker_token}"}, json={"order_status_id": new_status}).status_code == 403


def test_can_create_required_to_create_order(client, integration_db_session, integration_user, integration_admin):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    worker_token = login(client, "worker", "WorkerPass123")["token"]
    est = _first_establishment_ids(client, worker_token, 1)[0]
    ref = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {worker_token}"}).json()
    method_id = ref["order_methods"][0]["order_method_id"]
    body = {"order_establishment_id": est, "order_method_id": method_id, "order_customer": "C", "order_info": "x",
            "items": [{"product_article": "CR-1", "product_name": "P", "order_item_quantity": 1, "order_item_price": "5.00"}]}

    # can_create=False → 403
    _set_profile_db(integration_db_session, integration_user, establishment_ids=[est], view_scope="establishment", can_create=False)
    assert client.post(f"{API_PREFIX}/orders", headers={"Authorization": f"Bearer {worker_token}"}, json=body).status_code == 403

    # can_create=True, член склада → 201
    _set_profile_db(integration_db_session, integration_user, establishment_ids=[est], view_scope="establishment", can_create=True)
    assert client.post(f"{API_PREFIX}/orders", headers={"Authorization": f"Bearer {worker_token}"}, json=body).status_code == 201


def test_admin_sets_user_menu_sections(client, integration_db_session, integration_user, integration_admin):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    admin_token = login(client, "admin", "AdminPass123")["token"]

    resp = client.put(f"{API_PREFIX}/users/{integration_user.user_id}", headers={"Authorization": f"Bearer {admin_token}"},
                      json={"user_sections": ["orders", "chat"]})
    assert resp.status_code == 200
    assert resp.json()["item"]["user_sections"] == ["orders", "chat"]

    # доходит до пользователя при логине
    user = login(client, "worker", "WorkerPass123")["user"]
    assert user["user_sections"] == ["orders", "chat"]

    # недопустимый раздел → 400
    bad = client.put(f"{API_PREFIX}/users/{integration_user.user_id}", headers={"Authorization": f"Bearer {admin_token}"},
                     json={"user_sections": ["orders", "users"]})
    assert bad.status_code == 400


def test_order_payment_mark_and_unmark(client, integration_db_session, integration_admin, integration_user):
    # Отметка «Оплачено» с кнопки в карточке: ставится, снимается и попадает в историю.
    integration_admin.user_password = hash_password("AdminPass123")
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()

    login(client, "admin", "AdminPass123")
    user_token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, user_token)

    reference_payload = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {user_token}"}).json()
    establishment_id = reference_payload["establishments"][0]["establishment_id"]
    order_method_id = reference_payload["order_methods"][0]["order_method_id"]

    create_response = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_customer": "Степан",
            "items": [{"product_article": "PAY-001", "product_name": "Paid Product", "order_item_quantity": 1, "order_item_price": "6690.00"}],
        },
    )
    assert create_response.status_code == 201
    created = create_response.json()["item"]
    order_id = created["order_id"]
    # Новый заказ — не оплачен.
    assert created["order_paid"] is False
    assert created["order_paid_at"] is None

    paid_response = client.put(
        f"{API_PREFIX}/orders/{order_id}/payment",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"order_paid": True},
    )
    assert paid_response.status_code == 200
    paid = paid_response.json()["item"]
    assert paid["order_paid"] is True
    assert paid["order_paid_at"]
    assert paid["order_paid_by_user_id"] == integration_user.user_id
    assert paid["order_paid_by_user_login"] == "worker"

    # Отметка видна и в списке, и в карточке заказа.
    listed = client.get(f"{API_PREFIX}/orders", headers={"Authorization": f"Bearer {user_token}"}).json()["items"]
    assert next(item for item in listed if item["order_id"] == order_id)["order_paid"] is True

    unpaid_response = client.put(
        f"{API_PREFIX}/orders/{order_id}/payment",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"order_paid": False},
    )
    assert unpaid_response.status_code == 200
    unpaid = unpaid_response.json()["item"]
    assert unpaid["order_paid"] is False
    assert unpaid["order_paid_at"] is None
    assert unpaid["order_paid_by_user_id"] is None

    history = client.get(f"{API_PREFIX}/orders/{order_id}/history", headers={"Authorization": f"Bearer {user_token}"}).json()["items"]
    texts = [entry["text"] for entry in history]
    assert "отметил заказ оплаченным" in texts
    assert "снял отметку об оплате" in texts
    # Оплата — не «отредактировал заказ»: отдельная строка истории.
    assert texts.count("отредактировал заказ") == 0


def test_order_closed_at_stops_on_done_or_cancelled(client, integration_db_session, integration_user):
    # Счётчик дней замирает на «Выполнен» и «Отменен» и не сдвигается при переходе
    # между ними. Возврат в работу сбрасывает дату, следующее закрытие ставит новую.
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, token)

    order_id = _create_simple_order(client, token)
    created = client.get(f"{API_PREFIX}/orders/{order_id}", headers={"Authorization": f"Bearer {token}"}).json()["item"]
    assert created["order_closed_at"] is None

    reference = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {token}"}).json()

    def status_id(name: str) -> int:
        return next(item["status_id"] for item in reference["statuses"] if item["status_type"] == "orders" and item["status_status"] == name)

    def set_status(name: str) -> dict:
        response = client.put(
            f"{API_PREFIX}/orders/{order_id}/status",
            headers={"Authorization": f"Bearer {token}"},
            json={"order_status_id": status_id(name)},
        )
        assert response.status_code == 200
        return response.json()["item"]

    done = set_status("Выполнен")
    assert done["order_closed_at"]
    frozen = done["order_closed_at"]

    cancelled = set_status("Отменен")
    assert cancelled["order_closed_at"] == frozen

    reopened = set_status("Новый")
    assert reopened["order_closed_at"] is None

    done_again = set_status("Выполнен")
    assert done_again["order_closed_at"]
    assert done_again["order_closed_at"] != frozen

    kept = done_again["order_closed_at"]
    updated = client.put(
        f"{API_PREFIX}/orders/{order_id}",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "order_establishment_id": done_again["order_establishment_id"],
            "order_method_id": done_again["order_method_id"],
            "order_customer": done_again["order_customer"],
            "order_info": done_again["order_info"],
            "order_status_id": status_id("Выполнен"),
            "items": [
                {
                    "product_article": item["order_item_article"],
                    "product_name": item["order_item_name"],
                    "order_item_quantity": item["order_item_quantity"],
                    "order_item_price": item["order_item_price"],
                    "order_item_status_id": item["order_item_status_id"],
                }
                for item in done_again["items"]
            ],
        },
    )
    assert updated.status_code == 200
    assert updated.json()["item"]["order_closed_at"] == kept


def test_order_payment_forbidden_without_edit_rights(client, integration_db_session, integration_user, integration_admin):
    # Нет прав на редактирование заказа — нет и отметки об оплате.
    integration_admin.user_password = hash_password("AdminPass123")
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    admin_token = login(client, "admin", "AdminPass123")["token"]
    worker_token = login(client, "worker", "WorkerPass123")["token"]

    reference_payload = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {admin_token}"}).json()
    establishment_id = reference_payload["establishments"][0]["establishment_id"]
    order_method_id = reference_payload["order_methods"][0]["order_method_id"]
    admin_order = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_customer": "Клиент админа",
            "items": [{"product_article": "PAY-002", "product_name": "Admin Product", "order_item_quantity": 1, "order_item_price": "10.00"}],
        },
    ).json()["item"]

    forbidden = client.put(
        f"{API_PREFIX}/orders/{admin_order['order_id']}/payment",
        headers={"Authorization": f"Bearer {worker_token}"},
        json={"order_paid": True},
    )
    assert forbidden.status_code in (403, 404)


def test_order_comment_pin_limit_and_unpin(client, integration_db_session, integration_admin, integration_user):
    # Закрепление сообщений чата заказа: не больше трёх, чужое закрепить можно,
    # флаг приходит в карточке заказа, действие пишется в историю.
    integration_admin.user_password = hash_password("AdminPass123")
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()

    admin_token = login(client, "admin", "AdminPass123")["token"]
    user_token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, user_token)

    reference_payload = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {user_token}"}).json()
    establishment_id = reference_payload["establishments"][0]["establishment_id"]
    order_method_id = reference_payload["order_methods"][0]["order_method_id"]

    order_id = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_customer": "Пинна",
            "items": [{"product_article": "PIN-001", "product_name": "Pinned Product", "order_item_quantity": 1, "order_item_price": "100.00"}],
        },
    ).json()["item"]["order_id"]

    comment_ids = []
    for index in range(4):
        response = client.post(
            f"{API_PREFIX}/orders/{order_id}/comments",
            headers={"Authorization": f"Bearer {user_token}"},
            json={"order_comment_text": f"Сообщение {index}"},
        )
        assert response.status_code == 201
        item = response.json()["item"]
        assert item["order_comment_is_pinned"] is False
        comment_ids.append(item["order_comment_id"])

    for comment_id in comment_ids[:3]:
        pinned = client.put(
            f"{API_PREFIX}/orders/{order_id}/comments/{comment_id}/pin",
            headers={"Authorization": f"Bearer {user_token}"},
            json={"order_comment_is_pinned": True},
        )
        assert pinned.status_code == 200
        assert pinned.json()["item"]["order_comment_is_pinned"] is True

    # Четвёртое закрепление упирается в лимит.
    over_limit = client.put(
        f"{API_PREFIX}/orders/{order_id}/comments/{comment_ids[3]}/pin",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"order_comment_is_pinned": True},
    )
    assert over_limit.status_code == 400

    # Флаг виден в карточке заказа — из неё список закреплённых собирает клиент.
    detail = client.get(f"{API_PREFIX}/orders/{order_id}", headers={"Authorization": f"Bearer {user_token}"}).json()["item"]
    assert [c["order_comment_text"] for c in detail["comments"] if c["order_comment_is_pinned"]] == ["Сообщение 0", "Сообщение 1", "Сообщение 2"]

    # Открепить чужое сообщение может любой, кто видит заказ (здесь — админ).
    unpinned = client.put(
        f"{API_PREFIX}/orders/{order_id}/comments/{comment_ids[0]}/pin",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"order_comment_is_pinned": False},
    )
    assert unpinned.status_code == 200
    assert unpinned.json()["item"]["order_comment_is_pinned"] is False

    # Место освободилось — четвёртое закрепляется.
    freed = client.put(
        f"{API_PREFIX}/orders/{order_id}/comments/{comment_ids[3]}/pin",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"order_comment_is_pinned": True},
    )
    assert freed.status_code == 200

    missing = client.put(
        f"{API_PREFIX}/orders/{order_id}/comments/999999/pin",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"order_comment_is_pinned": True},
    )
    assert missing.status_code == 404

    history_texts = [entry["text"] for entry in client.get(f"{API_PREFIX}/orders/{order_id}/history", headers={"Authorization": f"Bearer {user_token}"}).json()["items"]]
    assert "закрепил сообщение в чате заказа" in history_texts
    assert "открепил сообщение в чате заказа" in history_texts


def test_order_can_be_created_without_order_method(client, integration_db_session, integration_user, integration_admin):
    # Заказ с сайта приходит без способа заказа — менеджер выбирает его сам.
    integration_admin.user_password = hash_password("AdminPass123")
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    login(client, "admin", "AdminPass123")
    user_token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, user_token)

    reference_payload = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {user_token}"}).json()
    establishment_id = reference_payload["establishments"][0]["establishment_id"]
    order_method_id = reference_payload["order_methods"][0]["order_method_id"]

    created = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_customer": "Степан",
            "items": [{"product_article": "NM-001", "product_name": "No Method", "order_item_quantity": 1, "order_item_price": "10.00"}],
        },
    )
    assert created.status_code == 201, created.text
    item = created.json()["item"]
    order_id = item["order_id"]
    assert item["order_method_id"] is None
    assert item["order_method_name"] is None

    # Заказ без способа виден в списке и открывается.
    listed = client.get(f"{API_PREFIX}/orders", headers={"Authorization": f"Bearer {user_token}"}).json()["items"]
    assert next(row for row in listed if row["order_id"] == order_id)["order_method_id"] is None
    assert client.get(f"{API_PREFIX}/orders/{order_id}", headers={"Authorization": f"Bearer {user_token}"}).status_code == 200

    # Подспособ без способа — ошибка.
    bad = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_sub_method": "СДЭК",
            "order_customer": "Степан",
            "items": [{"product_article": "NM-002", "product_name": "Sub Only", "order_item_quantity": 1, "order_item_price": "10.00"}],
        },
    )
    assert bad.status_code == 400

    # Менеджер выбирает способ — заказ обновляется.
    status_id = next(row["status_id"] for row in reference_payload["statuses"] if row["status_type"] == "orders")
    updated = client.put(
        f"{API_PREFIX}/orders/{order_id}",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_method_id": order_method_id,
            "order_customer": "Степан",
            "order_status_id": status_id,
            "items": [{"product_article": "NM-001", "product_name": "No Method", "order_item_quantity": 1, "order_item_price": "10.00"}],
        },
    )
    assert updated.status_code == 200
    assert updated.json()["item"]["order_method_id"] == order_method_id


def test_order_line_without_article_does_not_create_catalog_product(client, integration_db_session, integration_user, integration_admin):
    # Заказ с сайта: ненайденное имя остаётся строкой заказа и не заводит товар.
    from app.models.reference_data import Product

    integration_admin.user_password = hash_password("AdminPass123")
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    login(client, "admin", "AdminPass123")
    user_token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, user_token)

    reference_payload = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {user_token}"}).json()
    establishment_id = reference_payload["establishments"][0]["establishment_id"]
    status_id = next(row["status_id"] for row in reference_payload["statuses"] if row["status_type"] == "orders")
    name = "Aventus Creed 30 ml unmatched"

    created = client.post(
        f"{API_PREFIX}/orders",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_customer": "Сайт",
            "order_status_id": status_id,
            "items": [{"product_name": name, "order_item_quantity": 1, "order_item_price": "10.00"}],
        },
    )
    assert created.status_code == 201, created.text
    item = created.json()["item"]["items"][0]
    assert item["order_item_name"] == name
    assert item["order_item_product_id"] is None
    assert item["order_item_article"] is None
    assert integration_db_session.query(Product).filter(Product.product_name == name).count() == 0

    # Повторное сохранение заказа не должно завести карточку задним числом.
    updated = client.put(
        f"{API_PREFIX}/orders/{created.json()['item']['order_id']}",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "order_establishment_id": establishment_id,
            "order_customer": "Сайт",
            "order_status_id": status_id,
            "items": [{"product_name": name, "order_item_quantity": 2, "order_item_price": "10.00"}],
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["item"]["items"][0]["order_item_product_id"] is None
    assert integration_db_session.query(Product).filter(Product.product_name == name).count() == 0


def test_system_push_allowed_for_service_user_and_admin_only(client, integration_db_session, integration_user, integration_admin, monkeypatch):
    # Пуш «прайс обновлён» шлёт сервисный пользователь прайса; обычный — не может.
    import app.api.routes.system as system_routes

    sent: list[dict] = []
    monkeypatch.setattr(
        system_routes,
        "send_system_push",
        lambda db, *, sender_user_id, title, body, event_type: sent.append(
            {"sender_user_id": sender_user_id, "title": title, "body": body, "event_type": event_type}
        )
        or 3,
    )

    integration_admin.user_password = hash_password("AdminPass123")
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    admin_token = login(client, "admin", "AdminPass123")["token"]
    worker_token = login(client, "worker", "WorkerPass123")["token"]

    body = {"title": "Прайс", "body": "День добрый! Прайс обновлён", "event_type": "price_updated"}

    ok = client.post(f"{API_PREFIX}/notifications/system", headers={"Authorization": f"Bearer {admin_token}"}, json=body)
    assert ok.status_code == 200
    assert ok.json() == {"delivered": 3}
    assert sent[-1]["event_type"] == "price_updated"

    forbidden = client.post(f"{API_PREFIX}/notifications/system", headers={"Authorization": f"Bearer {worker_token}"}, json=body)
    assert forbidden.status_code == 403

    # Сервисный логин из SYSTEM_PUSH_LOGINS — можно (не админ).
    monkeypatch.setattr(system_routes, "SYSTEM_PUSH_LOGINS", {"worker"})
    allowed = client.post(f"{API_PREFIX}/notifications/system", headers={"Authorization": f"Bearer {worker_token}"}, json=body)
    assert allowed.status_code == 200
    assert len(sent) == 2

    # Пустой текст — 422 (пуш без содержимого не шлём).
    bad = client.post(f"{API_PREFIX}/notifications/system", headers={"Authorization": f"Bearer {admin_token}"}, json={"title": "", "body": ""})
    assert bad.status_code == 422


def test_packed_item_status_is_seeded(client, integration_db_session, integration_user):
    # «Упаковано» — финальный шаг сборки в «Отгрузках»: статус должен быть в справочнике.
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    token = login(client, "worker", "WorkerPass123")["token"]

    statuses = client.get(f"{API_PREFIX}/reference-data", headers={"Authorization": f"Bearer {token}"}).json()["statuses"]
    packed = next((s for s in statuses if s["status_type"] == "order_products" and s["status_status"] == "Упаковано"), None)
    assert packed is not None
    assert packed["status_color"]


def test_delete_inventory_and_registration_respect_delete_scope_and_tombstone_cards(client, integration_db_session, integration_user, integration_admin):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    admin_token = login(client, "admin", "AdminPass123")["token"]
    worker_token = login(client, "worker", "WorkerPass123")["token"]
    est_id = _first_establishment_ids(client, admin_token, 1)[0]
    admin = {"Authorization": f"Bearer {admin_token}"}
    worker = {"Authorization": f"Bearer {worker_token}"}

    inv_id = client.post(f"{API_PREFIX}/inventories", headers=admin,
        json={"inventory_establishment_id": est_id,
              "items": [{"product_article": "IV-D", "product_name": "P", "inventory_item_quantity": 1, "inventory_item_cost": "10.00"}]}).json()["item"]["inventory_id"]
    reg_id = client.post(f"{API_PREFIX}/product-registrations", headers=admin,
        json={"product_registration_establishment_id": est_id, "product_registration_supplier": "Поставщик",
              "items": [{"product_article": "RG-D", "product_name": "P", "product_registration_item_quantity": 1, "product_registration_item_cost": "10.00"}]}).json()["item"]["product_registration_id"]

    messages = client.get(f"{API_PREFIX}/messages?page=1&page_size=50", headers=admin).json()["items"]
    assert any(m.get("message_inventory_id") == inv_id for m in messages)
    assert any(m.get("message_product_registration_id") == reg_id for m in messages)

    # worker видит склад, но удалять может только свои документы → чужие 403.
    _set_profile_db(integration_db_session, integration_user, establishment_ids=[est_id], view_scope="establishment", delete_scope="own")
    assert client.delete(f"{API_PREFIX}/inventories/{inv_id}", headers=worker).status_code == 403
    assert client.delete(f"{API_PREFIX}/product-registrations/{reg_id}", headers=worker).status_code == 403

    assert client.delete(f"{API_PREFIX}/inventories/{inv_id}", headers=admin).status_code == 204
    assert client.delete(f"{API_PREFIX}/product-registrations/{reg_id}", headers=admin).status_code == 204
    assert client.get(f"{API_PREFIX}/inventories/{inv_id}", headers=admin).status_code == 404
    assert client.get(f"{API_PREFIX}/product-registrations/{reg_id}", headers=admin).status_code == 404

    messages_after = client.get(f"{API_PREFIX}/messages?page=1&page_size=50", headers=admin).json()["items"]
    assert not any(m.get("message_inventory_id") == inv_id for m in messages_after)
    assert not any(m.get("message_product_registration_id") == reg_id for m in messages_after)


def test_contact_card_edit_rename_orders_shipped_totals_and_delete(client, integration_db_session, integration_user):
    from app.models.contacts import Contact
    from app.models.orders import OrderItem

    integration_user.user_password = hash_password("WorkerPass123")
    other = User(user_login="worker2", user_password=hash_password("Worker2Pass123"), user_admin=False, user_active=True, user_first_name="Worker2", user_second_name="User", user_age=27, user_address="Street 2")
    integration_db_session.add(other)
    integration_db_session.commit()
    token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, token)
    auth = {"Authorization": f"Bearer {token}"}
    est_id = _first_establishment_ids(client, token, 1)[0]

    contact = Contact(contact_type="buyer", contact_name="Клиент", contact_establishment_id=est_id, contact_owner_user_id=integration_user.user_id)
    integration_db_session.add(contact)
    integration_db_session.commit()
    contact_id = contact.contact_id

    order_id = _create_simple_order(client, token, order_contact_id=contact_id)
    # Тёзка без привязки: то же имя «Клиент», но к карточке не относится.
    namesake_id = _create_simple_order(client, token, cdek={"recipient_name": "Чужой", "city_code": 44, "city_name": "Москва"})
    assert client.get(f"{API_PREFIX}/orders/{namesake_id}", headers=auth).json()["item"]["order_contact_id"] is None
    shipped = integration_db_session.query(Status).filter_by(status_type="order_products", status_status="Отгружено").one()
    item = integration_db_session.query(OrderItem).filter_by(order_item_order_id=order_id).one()
    item.order_item_status_id = shipped.status_id
    integration_db_session.commit()

    orders = client.get(f"{API_PREFIX}/contacts/{contact_id}/orders", headers=auth).json()
    assert [o["order_id"] for o in orders["items"]] == [order_id]
    # СДЭК — только по ключу: по имени данные тёзки не подтягиваются, по contact_id у покупателя их нет.
    assert client.get(f"{API_PREFIX}/cdek/prefill?customer=Клиент", headers=auth).json()["item"] == {}
    assert client.get(f"{API_PREFIX}/cdek/prefill?contact_id={contact_id}", headers=auth).json()["item"] == {}
    assert orders["items"][0]["items"][0]["order_item_status"] == "Отгружено"
    assert [t["amount"] for t in orders["shipped_totals"]] == [10.0]

    # Переименование тянет заказы за собой — связь и сумма сохраняются.
    renamed = client.put(f"{API_PREFIX}/contacts/{contact_id}", headers=auth, json={"contact_name": "  Новый   Клиент ", "contact_info": "+7 900", "contact_establishment_id": est_id})
    assert renamed.status_code == 200
    assert renamed.json()["item"]["contact_name"] == "Новый Клиент"
    assert client.get(f"{API_PREFIX}/orders/{order_id}", headers=auth).json()["item"]["order_customer"] == "Новый Клиент"
    # Тёзку переименование не задело.
    assert client.get(f"{API_PREFIX}/orders/{namesake_id}", headers=auth).json()["item"]["order_customer"] == "Клиент"
    assert len(client.get(f"{API_PREFIX}/contacts/{contact_id}/orders", headers=auth).json()["items"]) == 1

    # Чужой контакт: worker2 со складом, но delete/edit «только свои» → 403.
    other_token = login(client, "worker2", "Worker2Pass123")["token"]
    _set_profile_db(integration_db_session, other, establishment_ids=[est_id], view_scope="establishment", edit_scope="own", delete_scope="own")
    other_auth = {"Authorization": f"Bearer {other_token}"}
    assert client.put(f"{API_PREFIX}/contacts/{contact_id}", headers=other_auth, json={"contact_name": "X"}).status_code == 403
    assert client.delete(f"{API_PREFIX}/contacts/{contact_id}", headers=other_auth).status_code == 403

    # Без раздела «Контрагенты» карточка закрыта.
    other.user_sections = ["chat", "crm", "orders"]
    integration_db_session.commit()
    assert client.get(f"{API_PREFIX}/contacts/{contact_id}", headers=other_auth).status_code == 403

    assert client.delete(f"{API_PREFIX}/contacts/{contact_id}", headers=auth).status_code == 204
    assert client.get(f"{API_PREFIX}/contacts/{contact_id}", headers=auth).status_code == 404
    # Заказ остаётся, привязка снята.
    kept = client.get(f"{API_PREFIX}/orders/{order_id}", headers=auth)
    assert kept.status_code == 200 and kept.json()["item"]["order_contact_id"] is None


def test_order_contact_link_save_contact_update_and_cdek_prefill(client, integration_db_session, integration_user):
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    token = login(client, "worker", "WorkerPass123")["token"]
    _grant_full_access(client, integration_db_session, integration_user, token)
    auth = {"Authorization": f"Bearer {token}"}

    # «Сохранить клиента» создаёт карточку и привязывает к ней заказ; СДЭК — по ключу.
    order_id = _create_simple_order(client, token, save_contact=True, cdek={"recipient_name": "Мой", "recipient_phone": "+7900", "city_code": 44, "city_name": "Москва"})
    order = client.get(f"{API_PREFIX}/orders/{order_id}", headers=auth).json()["item"]
    contact_id = order["order_contact_id"]
    assert contact_id is not None
    prefill = client.get(f"{API_PREFIX}/cdek/prefill?contact_id={contact_id}", headers=auth).json()["item"]
    assert prefill["recipient_name"] == "Мой" and prefill["city_code"] == 44

    # Несуществующий покупатель — 400.
    ref = client.get(f"{API_PREFIX}/reference-data", headers=auth).json()
    body = {
        "order_establishment_id": ref["establishments"][0]["establishment_id"],
        "order_method_id": ref["order_methods"][0]["order_method_id"],
        "order_customer": "Клиент",
        "order_contact_id": 999999,
        "items": [{"product_article": "DEL-001", "product_name": "Del Product", "order_item_quantity": 1, "order_item_price": "10.00"}],
    }
    assert client.post(f"{API_PREFIX}/orders", headers=auth, json=body).status_code == 400

    # Правка без поля order_contact_id (старые клиенты) — привязка сохраняется; null — снимает.
    update = {
        "order_establishment_id": order["order_establishment_id"],
        "order_method_id": order["order_method_id"],
        "order_customer": order["order_customer"],
        "order_info": order["order_info"],
        "order_status_id": order["order_status_id"],
        "items": [{"product_article": "DEL-001", "product_name": "Del Product", "order_item_quantity": 1, "order_item_price": "10.00"}],
    }
    assert client.put(f"{API_PREFIX}/orders/{order_id}", headers=auth, json=update).json()["item"]["order_contact_id"] == contact_id
    assert client.put(f"{API_PREFIX}/orders/{order_id}", headers=auth, json={**update, "order_contact_id": None}).json()["item"]["order_contact_id"] is None


def test_inventory_and_registration_history(client, integration_db_session, integration_user, integration_admin):
    # История документа собирается из аудита: создание, смена статуса (с названием)
    # и полная правка; новые сверху, вне области видимости — 404, как у карточки.
    integration_user.user_password = hash_password("WorkerPass123")
    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    admin = {"Authorization": f"Bearer {login(client, 'admin', 'AdminPass123')['token']}"}
    worker = {"Authorization": f"Bearer {login(client, 'worker', 'WorkerPass123')['token']}"}
    est = _first_establishment_ids(client, admin["Authorization"].split()[1], 2)
    statuses = client.get(f"{API_PREFIX}/reference-data", headers=admin).json()["statuses"]

    cases = [
        ("inventories", "inventory", "инвентаризацию",
         {"items": [{"product_article": "IH-1", "product_name": "P", "inventory_item_quantity": 1, "inventory_item_cost": "10.00"}]}),
        ("product-registrations", "product_registration", "приёмку",
         {"product_registration_supplier": "Поставщик",
          "items": [{"product_article": "RH-1", "product_name": "P", "product_registration_item_quantity": 1, "product_registration_item_cost": "10.00"}]}),
    ]
    for path, prefix, noun, body in cases:
        doc = client.post(f"{API_PREFIX}/{path}", headers=admin, json={f"{prefix}_establishment_id": est[1], **body}).json()["item"]
        doc_id = doc[f"{prefix}_id"]
        target = next(s for s in statuses if s["status_type"] == prefix and s["status_id"] != doc[f"{prefix}_status_id"])
        assert client.put(f"{API_PREFIX}/{path}/{doc_id}/status", headers=admin, json={f"{prefix}_status_id": target["status_id"]}).status_code == 200
        edited = {f"{prefix}_establishment_id": est[1], **body}
        edited["items"] = [{**body["items"][0], f"{prefix}_item_quantity": 2}]
        assert client.put(f"{API_PREFIX}/{path}/{doc_id}", headers=admin, json=edited).status_code == 200

        response = client.get(f"{API_PREFIX}/{path}/{doc_id}/history", headers=admin)
        assert response.status_code == 200
        items = response.json()["items"]
        assert [i["kind"] for i in items] == ["edit", "status", "create"]
        assert items[0]["text"] == f"отредактировал {noun}"
        assert items[1]["text"] == f"сменил статус на «{target['status_status']}»"
        assert items[2]["text"] == f"создал {noun}"

        # worker видит только est[0] → история чужого документа скрыта.
        _set_profile_db(integration_db_session, integration_user, establishment_ids=[est[0]], view_scope="establishment")
        assert client.get(f"{API_PREFIX}/{path}/{doc_id}/history", headers=worker).status_code == 404


def test_price_search_by_registrations(client, integration_db_session, integration_admin):
    # «Поиск по приёмкам»: точный отбор по словам, цена по режиму (последняя / средние).
    from datetime import datetime, timedelta
    from app.models.product_registrations import ProductRegistration

    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    admin = {"Authorization": f"Bearer {login(client, 'admin', 'AdminPass123')['token']}"}
    est = _first_establishment_ids(client, admin["Authorization"].split()[1], 1)[0]

    def make_reg(cost: str, name: str = "Kilian Angels Share 50ml", article: str = "KAS-50") -> int:
        resp = client.post(f"{API_PREFIX}/product-registrations", headers=admin, json={
            "product_registration_establishment_id": est, "product_registration_supplier": "Поставщик",
            "items": [{"product_article": article, "product_name": name, "product_registration_item_quantity": 1, "product_registration_item_cost": cost}],
        })
        assert resp.status_code == 201
        return resp.json()["item"]["product_registration_id"]

    old_id = make_reg("100.00")
    mid_id = make_reg("200.00")
    last_id = make_reg("120.00")
    make_reg("999.00", name="Другой товар", article="OTHER-1")
    # Первая приёмка — полгода назад: не входит в «за 3 месяца».
    base = datetime.utcnow()
    for reg_id, age in ((old_id, 180), (mid_id, 10), (last_id, 1)):
        row = integration_db_session.get(ProductRegistration, reg_id)
        row.product_registration_created_at = base - timedelta(days=age)
    integration_db_session.commit()

    def search(q: str, mode: str) -> list[dict]:
        resp = client.get(f"{API_PREFIX}/price/registrations", headers=admin, params={"q": q, "mode": mode})
        assert resp.status_code == 200
        return resp.json()["results"]

    # Все слова должны быть в наименовании/артикуле (порядок не важен, регистр тоже).
    assert [r["name"] for r in search("share kilian", "last")] == ["Kilian Angels Share 50ml"]
    assert search("kilian 100ml", "last") == []
    assert len(search("kas-50", "last")) == 1  # по артикулу
    # Части слов, как в точном поиске по прайсам («To Fo Tob Ch 100» → Tom Ford Tobacco Chocolat 100ml).
    make_reg("150.00", name="Tom Ford: Tobacco Chocolat 100ml", article="TF-TC-100")
    assert [r["name"] for r in search("To Fo Tob Ch 100", "last")] == ["Tom Ford: Tobacco Chocolat 100ml"]

    last = search("kilian", "last")[0]
    assert last["price"] == "120.00" and last["registration_id"] == last_id
    assert search("kilian", "avg_all")[0]["price"] == "140.00"  # (100+200+120)/3
    assert search("kilian", "avg_3m")[0]["price"] == "160.00"   # (200+120)/2
    assert client.get(f"{API_PREFIX}/price/registrations", headers=admin, params={"q": "x", "mode": "bad"}).status_code == 400

    # С доставкой: цена в поиске — себестоимость с долей доставки (50 + 100/5 шт = 70),
    # и в последней приёмке, и в средней.
    usd = next(c["currency_id"] for c in client.get(f"{API_PREFIX}/reference-data", headers=admin).json()["currencies"] if c["currency_name"] == "USD")
    resp = client.post(f"{API_PREFIX}/product-registrations", headers=admin, json={
        "product_registration_establishment_id": est, "product_registration_supplier": "Поставщик",
        "product_registration_shipping_cost": "100.00", "product_registration_shipping_currency_id": usd,
        "items": [{"product_article": "SHIP-SEARCH", "product_name": "Shipping Search Product", "product_registration_item_quantity": 5, "product_registration_item_cost": "50.00", "product_registration_item_currency_id": usd, "product_registration_item_weight": "1.000"}],
    })
    assert resp.status_code == 201
    assert search("shipping search", "last")[0]["price"] == "70.00"
    assert search("shipping search", "avg_all")[0]["price"] == "70.00"


def test_products_list_filters_by_source(client, integration_db_session, integration_admin):
    # «Товары» делятся на подтянутые из прайса CL (без владельца) и созданные
    # пользователями (с владельцем) — фильтр source.
    from app.models.reference_data import Product

    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    admin = {"Authorization": f"Bearer {login(client, 'admin', 'AdminPass123')['token']}"}

    created = client.post(f"{API_PREFIX}/products", headers=admin, json={
        "product_article": "SRC-USER-1", "product_name": "Созданный руками", "product_cost_usd": "16000.00",
    })
    assert created.status_code == 201
    integration_db_session.add(Product(product_article="SRC-CL-1", product_name="Из прайса CL", product_cost_usd="10.00", product_owner_user_id=None))
    integration_db_session.commit()

    def articles(source: str | None) -> set[str]:
        params = {"page_size": 100, "search": "SRC-"}
        if source:
            params["source"] = source
        resp = client.get(f"{API_PREFIX}/products", headers=admin, params=params)
        assert resp.status_code == 200
        return {p["product_article"] for p in resp.json()["items"]}

    assert articles("price") == {"SRC-CL-1"}
    assert articles("user") == {"SRC-USER-1"}
    assert articles(None) == {"SRC-CL-1", "SRC-USER-1"}
    assert client.get(f"{API_PREFIX}/products", headers=admin, params={"source": "bad"}).status_code == 422


def test_registration_shipping_distributed_by_weight(client, integration_db_session, integration_admin):
    # Доставка приёмки делится по весу (вес штуки × кол-во), остаток округления — на
    # последнюю позицию. Правка без ключей веса/доставки (веб) их не теряет.
    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    admin = {"Authorization": f"Bearer {login(client, 'admin', 'AdminPass123')['token']}"}
    ref = client.get(f"{API_PREFIX}/reference-data", headers=admin).json()
    est = ref["establishments"][0]["establishment_id"]
    usd = next(c["currency_id"] for c in ref["currencies"] if c["currency_name"] == "USD")
    rub = next(c["currency_id"] for c in ref["currencies"] if c["currency_name"] == "RUB")
    armani = {"product_article": "SHIP-1", "product_name": "Giorgio Armani Si Passione Eclat 100ml", "product_registration_item_quantity": 5, "product_registration_item_cost": "50.00", "product_registration_item_currency_id": usd}
    parfums = {"product_article": "SHIP-2", "product_name": "Essential Parfums Bois Imperial 2ml", "product_registration_item_quantity": 2, "product_registration_item_cost": "200.00", "product_registration_item_currency_id": usd}
    base = {"product_registration_establishment_id": est, "product_registration_supplier": "Поставщик"}

    created = client.post(f"{API_PREFIX}/product-registrations", headers=admin, json={
        **base,
        "product_registration_shipping_cost": "100.00",
        "items": [{**armani, "product_registration_item_weight": "1.000"}, {**parfums, "product_registration_item_weight": "0.500"}],
    })
    assert created.status_code == 201
    doc = created.json()["item"]
    assert doc["product_registration_shipping_currency_id"] == usd  # валюта по умолчанию
    first, second = doc["items"]
    assert first["product_registration_item_line_shipping"] == "83.33"
    assert first["product_registration_item_shipping_per_unit"] == "16.67"
    assert first["product_registration_item_cost_per_unit"] == "66.67"
    assert second["product_registration_item_line_shipping"] == "16.67"  # сумма сходится: 100.00
    assert second["product_registration_item_shipping_per_unit"] == "8.34"
    assert second["product_registration_item_cost_per_unit"] == "208.34"
    # Итого по строкам сходится с «товары + доставка»: 250 + 400 + 100 = 750.00.
    assert first["product_registration_item_line_total"] == "333.33"
    assert second["product_registration_item_line_total"] == "416.67"
    url = f"{API_PREFIX}/product-registrations/{doc['product_registration_id']}"

    # Как правит веб: ключей веса и доставки нет — всё остаётся.
    web_edit = client.put(url, headers=admin, json={**base, "items": [{**armani, "product_registration_item_quantity": 10}, parfums]}).json()["item"]
    assert web_edit["product_registration_shipping_cost"] == "100.00"
    assert web_edit["items"][0]["product_registration_item_weight"] == "1.000"
    assert web_edit["items"][1]["product_registration_item_weight"] == "0.500"
    assert web_edit["items"][0]["product_registration_item_line_shipping"] == "90.91"  # 10 кг из 11

    # Позиция в другой валюте: доля доставки есть, но с доставкой не сложить без курса.
    mixed = client.put(url, headers=admin, json={
        **base,
        "product_registration_shipping_cost": "100.00",
        "items": [{**armani, "product_registration_item_weight": "1.000"}, {**parfums, "product_registration_item_currency_id": rub, "product_registration_item_weight": "0.500"}],
    }).json()["item"]
    assert mixed["items"][0]["product_registration_item_cost_per_unit"] == "66.67"
    assert mixed["items"][1]["product_registration_item_line_shipping"] == "16.67"
    assert mixed["items"][1]["product_registration_item_cost_per_unit"] is None
    assert mixed["items"][1]["product_registration_item_line_total"] is None

    # Явный null: вес снят — на позицию доставка не приходится, всё идёт на вторую.
    cleared = client.put(url, headers=admin, json={
        **base,
        "items": [{**armani, "product_registration_item_weight": None}, {**parfums, "product_registration_item_weight": "0.500"}],
    }).json()["item"]
    assert cleared["items"][0]["product_registration_item_weight"] is None
    assert cleared["items"][0]["product_registration_item_cost_per_unit"] is None
    assert cleared["items"][1]["product_registration_item_line_shipping"] == "100.00"

    # Явный null у доставки — очистка.
    no_shipping = client.put(url, headers=admin, json={**base, "product_registration_shipping_cost": None, "items": [armani, parfums]}).json()["item"]
    assert no_shipping["product_registration_shipping_cost"] is None
    assert no_shipping["product_registration_shipping_currency_id"] is None
    assert no_shipping["items"][1]["product_registration_item_line_shipping"] is None


def test_product_weight_reference(client, integration_db_session, integration_admin):
    # Справочник веса по наименованию: наполняется из приёмки и со страницы «Товары»,
    # подставляется в товар; правка старой приёмки без смены веса его не затирает.
    from app.services.product_specs import normalize_product_name

    assert normalize_product_name(" Tom  Ford: Tobacco Ёлка 100 мл ") == "tom ford: tobacco елка 100ml"
    assert normalize_product_name("Tom Ford: Tobacco Елка 100ml") == "tom ford: tobacco елка 100ml"

    integration_admin.user_password = hash_password("AdminPass123")
    integration_db_session.commit()
    admin = {"Authorization": f"Bearer {login(client, 'admin', 'AdminPass123')['token']}"}
    est = client.get(f"{API_PREFIX}/reference-data", headers=admin).json()["establishments"][0]["establishment_id"]
    item = {"product_article": "SPEC-1", "product_name": "Spec Product 100ml", "product_registration_item_quantity": 1, "product_registration_item_cost": "10.00"}
    base = {"product_registration_establishment_id": est, "product_registration_supplier": "Поставщик"}

    def product() -> dict:
        items = client.get(f"{API_PREFIX}/products", headers=admin, params={"search": "SPEC-1"}).json()["items"]
        assert len(items) == 1
        return items[0]

    first = client.post(f"{API_PREFIX}/product-registrations", headers=admin, json={**base, "items": [item]}).json()["item"]
    assert product()["product_weight"] is None

    # Вес из новой приёмки попал в справочник.
    second = client.post(f"{API_PREFIX}/product-registrations", headers=admin, json={**base, "items": [{**item, "product_registration_item_weight": "1.000"}]}).json()["item"]
    assert product()["product_weight"] == "1.000"
    match = client.post(f"{API_PREFIX}/products/match", headers=admin, json={"names": ["Spec Product 100ml"]}).json()["results"][0]
    assert match["matched"]["product_weight"] == "1.000"

    # Новая приёмка с другим весом перезаписывает.
    third = client.post(f"{API_PREFIX}/product-registrations", headers=admin, json={**base, "items": [{**item, "product_registration_item_weight": "2.000"}]}).json()["item"]
    assert product()["product_weight"] == "2.000"

    # Правка старой приёмки без смены веса — свежий вес остаётся.
    keep = client.put(f"{API_PREFIX}/product-registrations/{second['product_registration_id']}", headers=admin, json={**base, "items": [{**item, "product_registration_item_quantity": 3, "product_registration_item_weight": "1.000"}]})
    assert keep.status_code == 200
    assert product()["product_weight"] == "2.000"

    # Правка приёмки со сменой веса — перезаписывает.
    client.put(f"{API_PREFIX}/product-registrations/{third['product_registration_id']}", headers=admin, json={**base, "items": [{**item, "product_registration_item_weight": "2.500"}]})
    assert product()["product_weight"] == "2.500"

    # Страница «Товары»: правка веса, вес едет за переименованным товаром, null стирает.
    url = f"{API_PREFIX}/products/{product()['product_id']}"
    assert client.put(url, headers=admin, json={"product_weight": "0.750"}).json()["item"]["product_weight"] == "0.750"
    renamed = client.put(url, headers=admin, json={"product_name": "Spec Product New 100ml"}).json()["item"]
    assert renamed["product_weight"] == "0.750"
    assert client.put(url, headers=admin, json={"product_weight": None}).json()["item"]["product_weight"] is None
    # Без данных по-прежнему 400.
    assert client.put(url, headers=admin, json={}).status_code == 400
    # Старая приёмка без веса так и осталась без него — снимок, а не ссылка.
    assert client.get(f"{API_PREFIX}/product-registrations/{first['product_registration_id']}", headers=admin).json()["item"]["items"][0]["product_registration_item_weight"] is None


def test_price_suppliers_changed_event(client, integration_db_session, integration_admin, integration_user, monkeypatch):
    # Бэкенд прайса сообщает о новом прайсе поставщика → SSE `price_suppliers_changed`.
    # Слать могут админ и сервисный пользователь прайса, обычный сотрудник — нет.
    import app.services.card_sync as card_sync

    published: list[dict] = []
    monkeypatch.setattr(card_sync.broker, "publish", lambda event: published.append(event))
    integration_admin.user_password = hash_password("AdminPass123")
    integration_user.user_password = hash_password("WorkerPass123")
    integration_db_session.commit()
    admin = {"Authorization": f"Bearer {login(client, 'admin', 'AdminPass123')['token']}"}
    worker = {"Authorization": f"Bearer {login(client, 'worker', 'WorkerPass123')['token']}"}

    assert client.post(f"{API_PREFIX}/price/suppliers/changed", headers=worker).status_code == 403
    assert published == []
    assert client.post(f"{API_PREFIX}/price/suppliers/changed", headers=admin).status_code == 200
    assert published == [{"type": "price_suppliers_changed"}]
