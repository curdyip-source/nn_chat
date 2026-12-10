from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from app.services.push_preferences import resolved_push_preferences
from app.services.screen_preferences import resolved_screen_preferences


def serialize_datetime(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def serialize_decimal(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return format(value, "f")


def serialize_user(row) -> dict:
    verified_by = getattr(row, "verified_by", None)
    return {
        "user_id": row.user_id,
        "user_login": row.user_login,
        "user_admin": row.user_admin,
        "user_active": row.user_active,
        "user_first_name": row.user_first_name,
        "user_second_name": row.user_second_name,
        "user_profile_photo": row.user_profile_photo,
        "user_age": row.user_age,
        "user_address": row.user_address,
        "user_verified_user_id": row.user_verified_user_id,
        "user_verified_user_login": verified_by.user_login if verified_by else None,
        "user_created_at": serialize_datetime(row.user_created_at),
        "user_sections": row.user_sections,
        "user_order_statuses": row.user_order_statuses,
        "user_push_preferences": resolved_push_preferences(getattr(row, "user_push_preferences", None)),
        "user_screen_preferences": resolved_screen_preferences(getattr(row, "user_screen_preferences", None)),
        # Права по складам (per-warehouse): по строке настроек на каждый склад-членство.
        "user_establishment_roles": [
            {
                "establishment_id": membership.user_establishment_role_establishment_id,
                "view_scope": membership.user_establishment_role_view_scope,
                "can_create": membership.user_establishment_role_can_create,
                "edit_scope": membership.user_establishment_role_edit_scope,
                "delete_scope": membership.user_establishment_role_delete_scope,
            }
            for membership in (getattr(row, "establishment_roles", None) or [])
        ],
    }


def serialize_chat_participant(row) -> dict:
    return {
        "user_id": row.user_id,
        "user_login": row.user_login,
        "user_first_name": row.user_first_name,
        "user_second_name": row.user_second_name,
        "user_profile_photo": row.user_profile_photo,
    }


def serialize_user_session(row, *, is_current: bool = False) -> dict:
    return {
        "session_id": row.session_id,
        "session_created_at": serialize_datetime(row.session_created_at),
        "session_expires_at": serialize_datetime(row.session_expires_at),
        "is_current": is_current,
    }


def serialize_document(row) -> dict:
    owner = getattr(row, "owner", None)
    verified_by = getattr(row, "verified_by", None)
    return {
        "document_id": row.document_id,
        "document_owner_user_id": row.document_owner_user_id,
        "document_kind": row.document_kind,
        "document_original_filename": row.document_original_filename,
        "document_mime_type": row.document_mime_type,
        "document_storage_key": row.document_storage_key,
        "document_status": row.document_status,
        "document_note": row.document_note,
        "document_size_bytes": row.document_size_bytes,
        "document_created_at": serialize_datetime(row.document_created_at),
        "document_verified_at": serialize_datetime(row.document_verified_at),
        "owner_login": owner.user_login if owner else None,
        "verified_by_login": verified_by.user_login if verified_by else None,
    }


def serialize_audit_event(row) -> dict:
    actor = getattr(row, "actor", None)
    return {
        "audit_event_id": row.audit_event_id,
        "actor_user_id": row.actor_user_id,
        "actor_user_login": actor.user_login if actor else None,
        "entity_type": row.entity_type,
        "entity_id": row.entity_id,
        "event_type": row.event_type,
        "event_payload": row.event_payload,
        "request_id": row.request_id,
        "ip_address": row.ip_address,
        "user_agent": row.user_agent,
        "created_at": serialize_datetime(row.created_at),
    }


def serialize_establishment(row) -> dict:
    owner = getattr(row, "owner", None)
    return {
        "establishment_id": row.establishment_id,
        "establishment_name": row.establishment_name,
        "establishment_address": row.establishment_address,
        "establishment_owner_user_id": row.establishment_owner_user_id,
        "establishment_owner_user_login": owner.user_login if owner else None,
        "establishment_created_at": serialize_datetime(row.establishment_created_at),
    }


def serialize_order_method(row) -> dict:
    owner = getattr(row, "owner", None)
    return {
        "order_method_id": row.order_method_id,
        "order_method_name": row.order_method_name,
        "order_method_sub_methods": row.order_method_sub_methods or [],
        "order_method_owner_user_id": row.order_method_owner_user_id,
        "order_method_owner_user_login": owner.user_login if owner else None,
        "order_method_created_at": serialize_datetime(row.order_method_created_at),
    }


def serialize_order_sales_channel(row) -> dict:
    return {
        "order_sales_channel_id": row.order_sales_channel_id,
        "order_sales_channel_name": row.order_sales_channel_name,
        "order_sales_channel_owner_user_id": row.order_sales_channel_owner_user_id,
        "order_sales_channel_created_at": serialize_datetime(row.order_sales_channel_created_at),
    }


def serialize_exchange_rate(row) -> dict:
    updated_by = getattr(row, "updated_by", None)
    return {
        "exchange_rate_id": row.exchange_rate_id,
        "exchange_rate_date": row.exchange_rate_date.isoformat() if row.exchange_rate_date else None,
        "exchange_rate_value": serialize_decimal(row.exchange_rate_value),
        "exchange_rate_source": row.exchange_rate_source,
        "exchange_rate_fetched_at": serialize_datetime(row.exchange_rate_fetched_at),
        "exchange_rate_updated_by_user_id": row.exchange_rate_updated_by_user_id,
        "exchange_rate_updated_by_user_login": updated_by.user_login if updated_by else None,
        "exchange_rate_created_at": serialize_datetime(row.exchange_rate_created_at),
    }


def serialize_finance_expense_category(row) -> dict:
    owner = getattr(row, "owner", None)
    return {
        "finance_expense_category_id": row.finance_expense_category_id,
        "finance_expense_category_name": row.finance_expense_category_name,
        "finance_expense_category_owner_user_id": row.finance_expense_category_owner_user_id,
        "finance_expense_category_owner_user_login": owner.user_login if owner else None,
        "finance_expense_category_created_at": serialize_datetime(row.finance_expense_category_created_at),
    }


def serialize_finance_expense(row) -> dict:
    category = getattr(row, "category", None)
    owner = getattr(row, "owner", None)
    return {
        "finance_expense_id": row.finance_expense_id,
        "finance_expense_category_id": row.finance_expense_category_id,
        "finance_expense_category_name": category.finance_expense_category_name if category else None,
        "finance_expense_period": row.finance_expense_period.isoformat() if row.finance_expense_period else None,
        "finance_expense_amount": serialize_decimal(row.finance_expense_amount),
        "finance_expense_note": row.finance_expense_note,
        "finance_expense_owner_user_id": row.finance_expense_owner_user_id,
        "finance_expense_owner_user_login": owner.user_login if owner else None,
        "finance_expense_created_at": serialize_datetime(row.finance_expense_created_at),
    }


def serialize_status(row) -> dict:
    owner = getattr(row, "owner", None)
    return {
        "status_id": row.status_id,
        "status_type": row.status_type,
        "status_status": row.status_status,
        "status_color": row.status_color,
        "status_owner_user_id": row.status_owner_user_id,
        "status_owner_user_login": owner.user_login if owner else None,
        "status_created_at": serialize_datetime(row.status_created_at),
    }


def serialize_currency(row) -> dict:
    owner = getattr(row, "owner", None)
    return {
        "currency_id": row.currency_id,
        "currency_name": row.currency_name,
        "currency_sign": row.currency_sign,
        "currency_owner_user_id": row.currency_owner_user_id,
        "currency_owner_user_login": owner.user_login if owner else None,
        "currency_created_at": serialize_datetime(row.currency_created_at),
    }


def serialize_product(row) -> dict:
    owner = getattr(row, "owner", None)
    return {
        "product_id": row.product_id,
        "product_article": row.product_article,
        "product_name": row.product_name,
        "product_cost_usd": serialize_decimal(row.product_cost_usd),
        "product_owner_user_id": row.product_owner_user_id,
        "product_owner_user_login": owner.user_login if owner else None,
        "product_created_at": serialize_datetime(row.product_created_at),
    }


def serialize_contact(row) -> dict:
    establishment = getattr(row, "establishment", None)
    order_method = getattr(row, "order_method", None)
    owner = getattr(row, "owner", None)
    return {
        "contact_id": row.contact_id,
        "contact_type": row.contact_type,
        "contact_name": row.contact_name,
        "contact_info": row.contact_info,
        "contact_establishment_id": row.contact_establishment_id,
        "contact_establishment_name": establishment.establishment_name if establishment else None,
        "contact_order_method_id": row.contact_order_method_id,
        "contact_order_method_name": order_method.order_method_name if order_method else None,
        "contact_order_sub_method": row.contact_order_sub_method,
        "contact_contact_method": row.contact_contact_method,
        "contact_sales_channel": row.contact_sales_channel,
        "contact_owner_user_id": row.contact_owner_user_id,
        "contact_owner_user_login": owner.user_login if owner else None,
        "contact_created_at": serialize_datetime(row.contact_created_at),
    }


def serialize_message_attachment(row) -> dict:
    return {
        "attachment_id": row.attachment_id,
        "attachment_kind": row.attachment_kind,
        "attachment_original_filename": row.attachment_original_filename,
        "attachment_mime_type": row.attachment_mime_type,
        "attachment_storage_key": row.attachment_storage_key,
        "attachment_size_bytes": row.attachment_size_bytes,
        "attachment_created_at": serialize_datetime(row.attachment_created_at),
    }


def compute_order_item_money(row) -> dict:
    """Единая денежная логика позиции заказа — используется и в сериализации, и в
    своде «Финансы», чтобы цифры не могли разойтись.

    order_item_price хранится В ВАЛЮТЕ ПОЗИЦИИ (order_item_currency_id), а не всегда
    в рублях — по умолчанию это USD (см. get_default_currency_or_400), т.к. цены
    в основном ведутся в долларах. Раньше цену молча считали рублями — из-за этого
    валовая прибыль по долларовым позициям уходила в глубокий минус. Конвертируем по
    тому же курсу, что снят для себестоимости (order_item_cost_rate — курс на дату
    заказа), так что цена и себестоимость всегда сравниваются в одних единицах.
    """
    currency = getattr(row, "currency", None)
    currency_name = ((currency.currency_name if currency else None) or "RUB").strip().upper()
    cost_usd = row.order_item_cost_usd
    cost_rate = row.order_item_cost_rate
    is_usd_price = currency_name == "USD"

    if is_usd_price:
        price_rub = row.order_item_price * cost_rate if cost_rate is not None else None
    else:
        price_rub = row.order_item_price

    cost_rub = cost_usd * cost_rate if cost_usd is not None and cost_rate is not None else None
    margin = (price_rub - cost_rub) if price_rub is not None and cost_rub is not None else None
    # Маржа в долларах показывается в строке позиции всегда (по договорённости), не
    # только для долларовых продаж — для рублёвых считаем её делением margin/rate
    # (для долларовых это математически то же самое, что price - cost_usd).
    margin_usd = (margin / cost_rate) if margin is not None and cost_rate is not None else None
    # Итого по позиции (за все order_item_quantity штук, не за одну) — margin/margin_usd
    # выше посчитаны ЗА ЕДИНИЦУ, как и order_item_price, здесь просто умножаем на кол-во.
    quantity = row.order_item_quantity
    margin_total = margin * quantity if margin is not None else None
    margin_usd_total = margin_usd * quantity if margin_usd is not None else None

    return {
        "currency_name": currency_name,
        "cost_usd": cost_usd,
        "cost_rate": cost_rate,
        "price_rub": price_rub,
        "cost_rub": cost_rub,
        "margin": margin,
        "margin_usd": margin_usd,
        "margin_total": margin_total,
        "margin_usd_total": margin_usd_total,
    }


def serialize_order_item(row) -> dict:
    status = getattr(row, "status", None)
    source_establishment = getattr(row, "source_establishment", None)
    destination_establishment = getattr(row, "destination_establishment", None)
    money = compute_order_item_money(row)
    cost_usd = money["cost_usd"]
    cost_rate = money["cost_rate"]
    cost_rub = money["cost_rub"]
    margin = money["margin"]
    return {
        "order_item_id": row.order_item_id,
        "order_item_order_id": row.order_item_order_id,
        "order_item_product_id": row.order_item_product_id,
        "order_item_name": row.order_item_name,
        "order_item_article": row.order_item_article,
        "order_item_quantity": row.order_item_quantity,
        "order_item_price": serialize_decimal(row.order_item_price),
        "order_item_status_id": row.order_item_status_id,
        "order_item_status": status.status_status if status else None,
        "order_item_status_color": status.status_color if status else None,
        "order_item_supplier": row.order_item_supplier,
        "order_item_note": row.order_item_note,
        "order_item_source_establishment_id": row.order_item_source_establishment_id,
        "order_item_source_establishment_name": source_establishment.establishment_name if source_establishment else None,
        "order_item_destination_establishment_id": row.order_item_destination_establishment_id,
        "order_item_destination_establishment_name": destination_establishment.establishment_name if destination_establishment else None,
        "order_item_currency_id": row.order_item_currency_id,
        "order_item_checkpoint_started": row.order_item_checkpoint_started,
        "order_item_checkpoint_completed": row.order_item_checkpoint_completed,
        "order_item_created_at": serialize_datetime(row.order_item_created_at),
        # Момент отгрузки (не дата создания заказа!) — по нему «Финансы» фильтруют период.
        "order_item_shipped_at": serialize_datetime(getattr(row, "order_item_shipped_at", None)),
        # Финансы: снимок себестоимости на момент создания + расчёт на лету.
        "order_item_currency_name": money["currency_name"],
        "order_item_price_rub": serialize_decimal(money["price_rub"]),
        "order_item_cost_usd": serialize_decimal(cost_usd),
        "order_item_cost_rate": serialize_decimal(cost_rate),
        "order_item_cost_rub": serialize_decimal(cost_rub),
        "order_item_margin": serialize_decimal(margin),
        "order_item_margin_usd": serialize_decimal(money["margin_usd"]),
        # Итого по позиции (× order_item_quantity) — то, что реально заработали на этой строке.
        "order_item_margin_total": serialize_decimal(money["margin_total"]),
        "order_item_margin_usd_total": serialize_decimal(money["margin_usd_total"]),
        "order_item_cost_updated_at": serialize_datetime(getattr(row, "order_item_cost_updated_at", None)),
    }


def serialize_order_comment(row) -> dict:
    owner = getattr(row, "owner", None)
    return {
        "order_comment_id": row.order_comment_id,
        "order_comment_order_id": row.order_comment_order_id,
        "order_comment_text": row.order_comment_text,
        "order_comment_owner_user_id": row.order_comment_owner_user_id,
        "order_comment_owner_user_login": owner.user_login if owner else None,
        "order_comment_owner_first_name": owner.user_first_name if owner else None,
        "order_comment_owner_second_name": owner.user_second_name if owner else None,
        "order_comment_owner_profile_photo": owner.user_profile_photo if owner else None,
        "order_comment_created_at": serialize_datetime(row.order_comment_created_at),
        "order_comment_is_pinned": bool(getattr(row, "order_comment_is_pinned", False)),
        "attachments": [serialize_message_attachment(item) for item in getattr(row, "attachments", [])],
    }


def serialize_order(row) -> dict:
    establishment = getattr(row, "establishment", None)
    order_method = getattr(row, "order_method", None)
    status = getattr(row, "status", None)
    owner = getattr(row, "owner", None)
    paid_by = getattr(row, "paid_by", None)
    comments = sorted(
        getattr(row, "comments", []),
        key=lambda item: (serialize_datetime(getattr(item, "order_comment_created_at", None)) or "", getattr(item, "order_comment_id", 0)),
    )
    return {
        "order_id": row.order_id,
        "order_establishment_id": row.order_establishment_id,
        "order_establishment_name": establishment.establishment_name if establishment else None,
        "order_method_id": row.order_method_id,
        "order_method_name": order_method.order_method_name if order_method else None,
        "order_sub_method": row.order_sub_method,
        "order_contact_method": row.order_contact_method,
        "order_sales_channel": row.order_sales_channel,
        "order_customer": row.order_customer,
        "order_contact_id": row.order_contact_id,
        "order_info": row.order_info,
        "order_status_id": row.order_status_id,
        "order_status": status.status_status if status else None,
        "order_status_color": status.status_color if status else None,
        "order_owner_user_id": row.order_owner_user_id,
        "order_owner_user_login": owner.user_login if owner else None,
        "order_owner_first_name": owner.user_first_name if owner else None,
        "order_owner_second_name": owner.user_second_name if owner else None,
        "order_created_at": serialize_datetime(row.order_created_at),
        "order_closed_at": serialize_datetime(row.order_closed_at),
        # Оплата: флаг для кнопки в карточке + кто и когда отметил (для «Оплата» в параметрах).
        "order_paid": row.order_paid_at is not None,
        "order_paid_at": serialize_datetime(row.order_paid_at),
        "order_paid_by_user_id": row.order_paid_by_user_id,
        "order_paid_by_user_login": paid_by.user_login if paid_by else None,
        "order_paid_by_first_name": paid_by.user_first_name if paid_by else None,
        "order_paid_by_second_name": paid_by.user_second_name if paid_by else None,
        "cdek": {
            "has_waybill": bool(row.order_cdek_uuid),
            "uuid": row.order_cdek_uuid,
            "track_number": row.order_cdek_track_number,
            "status": row.order_cdek_status,
            "status_updated_at": serialize_datetime(row.order_cdek_status_updated_at),
            "recipient_name": row.order_cdek_recipient_name,
            "recipient_phone": row.order_cdek_recipient_phone,
            "city_code": row.order_cdek_city_code,
            "city_name": row.order_cdek_city_name,
            "delivery_mode": row.order_cdek_delivery_mode,
            "pvz_code": row.order_cdek_pvz_code,
            "pvz_address": row.order_cdek_pvz_address,
            "delivery_address": row.order_cdek_delivery_address,
        },
        "items": [serialize_order_item(item) for item in getattr(row, "items", [])],
        "comments": [serialize_order_comment(item) for item in comments],
        # Задачи заказа едут в самой карточке: из них рисуется блок «Задачи» в
        # просмотре заказа и бабл с количеством в списках СРМ. Их видно всем, кому
        # виден заказ, — отдельного гейта не нужно.
        "todos": [serialize_todo(item) for item in sorted(getattr(row, "todos", []), key=lambda t: t.todo_id)],
    }


def serialize_inventory_item(row) -> dict:
    return {
        "inventory_item_id": row.inventory_item_id,
        "inventory_item_product_id": row.inventory_item_product_id,
        "inventory_item_name": row.inventory_item_name,
        "inventory_item_article": row.inventory_item_article,
        "inventory_item_quantity": row.inventory_item_quantity,
        "inventory_item_cost": serialize_decimal(row.inventory_item_cost),
        "inventory_item_currency_id": row.inventory_item_currency_id,
        "inventory_item_created_at": serialize_datetime(row.inventory_item_created_at),
    }


def serialize_inventory(row) -> dict:
    establishment = getattr(row, "establishment", None)
    status = getattr(row, "status", None)
    owner = getattr(row, "owner", None)
    return {
        "inventory_id": row.inventory_id,
        "inventory_establishment_id": row.inventory_establishment_id,
        "inventory_establishment_name": establishment.establishment_name if establishment else None,
        "inventory_supplier": row.inventory_supplier,
        "inventory_status_id": row.inventory_status_id,
        "inventory_status": status.status_status if status else None,
        "inventory_status_color": status.status_color if status else None,
        "inventory_owner_user_id": row.inventory_owner_user_id,
        "inventory_owner_user_login": owner.user_login if owner else None,
        "inventory_owner_first_name": owner.user_first_name if owner else None,
        "inventory_owner_second_name": owner.user_second_name if owner else None,
        "inventory_created_at": serialize_datetime(row.inventory_created_at),
        "items": [serialize_inventory_item(item) for item in getattr(row, "items", [])],
    }


def distribute_registration_shipping(shipping_cost: Decimal | None, items: list) -> dict[int, Decimal]:
    """Доставка приёмки по позициям пропорционально весу: {order_index: доля строки}.

    Вес строки = вес штуки × кол-во. Копейки округляем, остаток отдаём последней
    позиции с весом, чтобы сумма сошлась с доставкой до цента. Позиции без веса в
    расчёт не входят; если веса нет ни у кого — распределять нечего.
    """
    if shipping_cost is None:
        return {}
    weighted = [
        (index, Decimal(item.product_registration_item_weight) * item.product_registration_item_quantity)
        for index, item in enumerate(items)
        if item.product_registration_item_weight
    ]
    total_weight = sum((line_weight for _, line_weight in weighted), Decimal("0"))
    if not total_weight:
        return {}
    cent = Decimal("0.01")
    shipping = Decimal(shipping_cost)
    shares: dict[int, Decimal] = {}
    allocated = Decimal("0")
    for position, (index, line_weight) in enumerate(weighted):
        if position == len(weighted) - 1:
            line_shipping = shipping - allocated
        else:
            line_shipping = (shipping * line_weight / total_weight).quantize(cent, rounding=ROUND_HALF_UP)
        allocated += line_shipping
        shares[index] = line_shipping
    return shares


def registration_unit_costs(registration) -> dict[int, Decimal]:
    """{id позиции: цена за штуку с доставкой} без округления. Доставка в другой валюте
    или позиция без веса — просто цена: складывать разные валюты без курса нельзя."""
    # Порядок по id — как в serialize_product_registration: от него зависит, какой
    # позиции достанется остаток округления.
    items = sorted(registration.items, key=lambda item: item.product_registration_item_id)
    shares = distribute_registration_shipping(registration.product_registration_shipping_cost, items)
    costs: dict[int, Decimal] = {}
    for index, item in enumerate(items):
        cost = Decimal(item.product_registration_item_cost)
        share = shares.get(index)
        if share is not None and item.product_registration_item_currency_id == registration.product_registration_shipping_currency_id:
            cost += share / item.product_registration_item_quantity
        costs[item.product_registration_item_id] = cost
    return costs


def serialize_product_registration_item(row, *, line_shipping: Decimal | None = None, shipping_currency_id: int | None = None) -> dict:
    cent = Decimal("0.01")
    shipping_per_unit = None
    cost_per_unit = None
    line_total = None
    if line_shipping is not None:
        exact_per_unit = line_shipping / row.product_registration_item_quantity
        shipping_per_unit = exact_per_unit.quantize(cent, rounding=ROUND_HALF_UP)
        # Себестоимость с доставкой — только если доставка в валюте позиции: складывать
        # доллары с рублями без курса нельзя.
        if row.product_registration_item_currency_id == shipping_currency_id:
            cost_per_unit = (Decimal(row.product_registration_item_cost) + exact_per_unit).quantize(cent, rounding=ROUND_HALF_UP)
            # Итого по строке — из точной доли доставки, а не из округлённой цены за
            # штуку: иначе сумма строк разошлась бы с «Итого с учётом доставки».
            line_total = (Decimal(row.product_registration_item_cost) * row.product_registration_item_quantity + line_shipping).quantize(cent, rounding=ROUND_HALF_UP)
    return {
        "product_registration_item_id": row.product_registration_item_id,
        "product_registration_item_product_id": row.product_registration_item_product_id,
        "product_registration_item_name": row.product_registration_item_name,
        "product_registration_item_article": row.product_registration_item_article,
        "product_registration_item_quantity": row.product_registration_item_quantity,
        "product_registration_item_cost": serialize_decimal(row.product_registration_item_cost),
        "product_registration_item_currency_id": row.product_registration_item_currency_id,
        "product_registration_item_created_at": serialize_datetime(row.product_registration_item_created_at),
        "product_registration_item_weight": serialize_decimal(row.product_registration_item_weight),
        "product_registration_item_line_shipping": serialize_decimal(line_shipping),
        "product_registration_item_shipping_per_unit": serialize_decimal(shipping_per_unit),
        "product_registration_item_cost_per_unit": serialize_decimal(cost_per_unit),
        "product_registration_item_line_total": serialize_decimal(line_total),
    }


def serialize_product_registration(row) -> dict:
    establishment = getattr(row, "establishment", None)
    status = getattr(row, "status", None)
    owner = getattr(row, "owner", None)
    # Порядок по id: остаток округления достаётся последней позиции — она должна быть
    # одной и той же при каждом чтении.
    items = sorted(getattr(row, "items", []), key=lambda item: item.product_registration_item_id)
    shares = distribute_registration_shipping(row.product_registration_shipping_cost, items)
    return {
        "product_registration_id": row.product_registration_id,
        "product_registration_establishment_id": row.product_registration_establishment_id,
        "product_registration_establishment_name": establishment.establishment_name if establishment else None,
        "product_registration_supplier": row.product_registration_supplier,
        "product_registration_status_id": row.product_registration_status_id,
        "product_registration_status": status.status_status if status else None,
        "product_registration_status_color": status.status_color if status else None,
        "product_registration_owner_user_id": row.product_registration_owner_user_id,
        "product_registration_owner_user_login": owner.user_login if owner else None,
        "product_registration_owner_first_name": owner.user_first_name if owner else None,
        "product_registration_owner_second_name": owner.user_second_name if owner else None,
        "product_registration_created_at": serialize_datetime(row.product_registration_created_at),
        "product_registration_shipping_cost": serialize_decimal(row.product_registration_shipping_cost),
        "product_registration_shipping_currency_id": row.product_registration_shipping_currency_id,
        "items": [
            serialize_product_registration_item(item, line_shipping=shares.get(index), shipping_currency_id=row.product_registration_shipping_currency_id)
            for index, item in enumerate(items)
        ],
    }


def serialize_message(row) -> dict:
    owner = getattr(row, "owner", None)
    order = getattr(row, "order", None)
    inventory = getattr(row, "inventory", None)
    product_registration = getattr(row, "product_registration", None)
    message_status = None
    message_status_color = None
    if order is not None and getattr(order, "status", None) is not None:
        message_status = order.status.status_status
        message_status_color = order.status.status_color
    elif inventory is not None and getattr(inventory, "status", None) is not None:
        message_status = inventory.status.status_status
        message_status_color = inventory.status.status_color
    elif product_registration is not None and getattr(product_registration, "status", None) is not None:
        message_status = product_registration.status.status_status
        message_status_color = product_registration.status.status_color
    return {
        "message_id": row.message_id,
        "message_type": row.message_type,
        "message_text": row.message_text,
        "message_owner_user_id": row.message_owner_user_id,
        "message_owner_user_login": owner.user_login if owner else None,
        "message_owner_first_name": owner.user_first_name if owner else None,
        "message_owner_second_name": owner.user_second_name if owner else None,
        "message_owner_profile_photo": owner.user_profile_photo if owner else None,
        "message_order_id": row.message_order_id,
        "message_inventory_id": row.message_inventory_id,
        "message_product_registration_id": row.message_product_registration_id,
        "message_status": message_status,
        "message_status_color": message_status_color,
        "message_created_at": serialize_datetime(row.message_created_at),
        "message_updated_at": serialize_datetime(row.message_updated_at),
        "message_deleted": False,
        "attachments": [serialize_message_attachment(item) for item in getattr(row, "attachments", [])],
        "order": serialize_order(order) if order else None,
        "inventory": serialize_inventory(inventory) if inventory else None,
        "product_registration": serialize_product_registration(product_registration) if product_registration else None,
    }


def serialize_message_tombstone(row) -> dict:
    """Minimal payload for a soft-deleted message so clients can drop it from the cache."""
    return {
        "message_id": row.message_id,
        "message_deleted": True,
        "message_updated_at": serialize_datetime(row.message_updated_at),
    }

def serialize_todo_list(row) -> dict:
    return {
        "todo_list_id": row.todo_list_id,
        "todo_list_name": row.todo_list_name,
        "todo_list_position": row.todo_list_position,
        "todo_list_created_at": serialize_datetime(row.todo_list_created_at),
    }


def serialize_todo_subtask(row) -> dict:
    return {
        "todo_subtask_id": row.todo_subtask_id,
        "todo_subtask_title": row.todo_subtask_title,
        "todo_subtask_done": bool(row.todo_subtask_done),
        "todo_subtask_position": row.todo_subtask_position,
    }


def serialize_todo_assignee(row) -> dict:
    user = getattr(row, "user", None)
    return {
        "user_id": row.todo_assignee_user_id,
        "user_login": user.user_login if user else None,
        "user_first_name": user.user_first_name if user else None,
        "user_second_name": user.user_second_name if user else None,
        "user_profile_photo": user.user_profile_photo if user else None,
    }


def serialize_todo(row) -> dict:
    owner = getattr(row, "owner", None)
    return {
        "todo_id": row.todo_id,
        "todo_list_id": row.todo_list_id,
        "todo_order_id": row.todo_order_id,
        "todo_owner_user_id": row.todo_owner_user_id,
        "todo_owner_user_login": owner.user_login if owner else None,
        "todo_owner_first_name": owner.user_first_name if owner else None,
        "todo_owner_second_name": owner.user_second_name if owner else None,
        "assignees": [serialize_todo_assignee(item) for item in sorted(getattr(row, "assignees", []), key=lambda a: a.todo_assignee_user_id)],
        "todo_title": row.todo_title,
        "todo_note": row.todo_note,
        "todo_do_at": serialize_datetime(row.todo_do_at),
        "todo_deadline_at": serialize_datetime(row.todo_deadline_at),
        "todo_someday": bool(row.todo_someday),
        "todo_tags": list(row.todo_tags or []),
        "todo_completed": row.todo_completed_at is not None,
        "todo_completed_at": serialize_datetime(row.todo_completed_at),
        "todo_archived": bool(row.todo_archived),
        "todo_position": row.todo_position,
        "todo_created_at": serialize_datetime(row.todo_created_at),
        "subtasks": [serialize_todo_subtask(item) for item in sorted(getattr(row, "subtasks", []), key=lambda s: (s.todo_subtask_position, s.todo_subtask_id))],
    }
