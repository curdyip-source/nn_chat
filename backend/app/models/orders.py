from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

SQL_ID_TYPE = BigInteger().with_variant(Integer, "sqlite")


class Order(Base):
    __tablename__ = "orders"

    order_id: Mapped[int] = mapped_column(SQL_ID_TYPE, primary_key=True, index=True)
    order_establishment_id: Mapped[int] = mapped_column(SQL_ID_TYPE, ForeignKey("establishments.establishment_id", ondelete="RESTRICT"), nullable=False, index=True)
    # Способ заказа может быть не выбран: заказы с сайта приходят без него —
    # менеджер проставляет способ сам, заглушка вводила бы в заблуждение.
    order_method_id: Mapped[int | None] = mapped_column(SQL_ID_TYPE, ForeignKey("order_methods.order_method_id", ondelete="RESTRICT"), nullable=True, index=True)
    order_sub_method: Mapped[str | None] = mapped_column(String(255), nullable=True)
    order_contact_method: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # Канал продаж (Розница/Опт/Дроп) — значение из редактируемого справочника
    # order_sales_channels, хранится строкой как order_sub_method.
    order_sales_channel: Mapped[str | None] = mapped_column(String(50), nullable=True)
    order_customer: Mapped[str] = mapped_column(String(255), nullable=False)
    # Покупатель по ключу (карточка «Контрагенты»). order_customer — лишь снимок имени:
    # одинаковых имён много, поэтому связь заказа с покупателем — только через этот FK.
    order_contact_id: Mapped[int | None] = mapped_column(SQL_ID_TYPE, ForeignKey("contacts.contact_id", ondelete="SET NULL"), nullable=True, index=True)
    order_info: Mapped[str] = mapped_column(Text, nullable=False)
    order_status_id: Mapped[int] = mapped_column(SQL_ID_TYPE, ForeignKey("statuses.status_id", ondelete="RESTRICT"), nullable=False, index=True)
    order_owner_user_id: Mapped[int] = mapped_column(SQL_ID_TYPE, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    order_created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), index=True)
    # Момент, когда заказ стал «Выполнен» или «Отменен». NULL, пока он в работе:
    # счётчик дней в карточке идёт до этой даты и останавливается. Переход между
    # этими двумя статусами дату не сдвигает; возврат в работу — обнуляет.
    order_closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # --- Оплата: отметка «Оплачено» с кнопки в карточке заказа ---
    # Хранится моментом оплаты (а не флагом): NULL = не оплачен, дата = когда
    # отметили. Кто отметил — для строки «Оплата» в карточке и истории заказа.
    order_paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    order_paid_by_user_id: Mapped[int | None] = mapped_column(SQL_ID_TYPE, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True)

    # --- СДЭК (доставка): заполняется при создании накладной ---
    order_cdek_recipient_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    order_cdek_recipient_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    order_cdek_city_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    order_cdek_city_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    order_cdek_delivery_mode: Mapped[str | None] = mapped_column(String(10), nullable=True)  # 'pvz' | 'door'
    order_cdek_pvz_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    order_cdek_pvz_address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    order_cdek_delivery_address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Отправитель (origin): город + опциональный ПВЗ сдачи (shipment_point). Сохраняем,
    # чтобы подставлять как дефолт при следующем создании накладной.
    order_cdek_from_city_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    order_cdek_from_city_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    order_cdek_shipment_point: Mapped[str | None] = mapped_column(String(50), nullable=True)
    order_cdek_shipment_point_address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    order_cdek_uuid: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    order_cdek_track_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    order_cdek_status: Mapped[str | None] = mapped_column(String(100), nullable=True)
    order_cdek_status_updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    establishment = relationship("Establishment", back_populates="orders")
    order_method = relationship("OrderMethod", back_populates="orders")
    status = relationship("Status", back_populates="orders")
    owner = relationship("User", back_populates="orders", foreign_keys=[order_owner_user_id])
    paid_by = relationship("User", foreign_keys=[order_paid_by_user_id])
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan", order_by="OrderItem.order_item_id")
    comments = relationship("OrderComment", back_populates="order", cascade="all, delete-orphan")
    # Задачи заказа: живут в тудулисте, но показываются в карточке заказа и в СРМ.
    todos = relationship("Todo", back_populates="order")
    messages = relationship("Message", back_populates="order")


class OrderItem(Base):
    __tablename__ = "order_items"

    order_item_id: Mapped[int] = mapped_column(SQL_ID_TYPE, primary_key=True, index=True)
    order_item_order_id: Mapped[int] = mapped_column(SQL_ID_TYPE, ForeignKey("orders.order_id", ondelete="CASCADE"), nullable=False, index=True)
    order_item_product_id: Mapped[int | None] = mapped_column(SQL_ID_TYPE, ForeignKey("products.product_id", ondelete="SET NULL"), nullable=True, index=True)
    order_item_name: Mapped[str] = mapped_column(String(500), nullable=False)
    order_item_article: Mapped[str | None] = mapped_column(String(100), nullable=True)
    order_item_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    order_item_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    order_item_status_id: Mapped[int | None] = mapped_column(SQL_ID_TYPE, ForeignKey("statuses.status_id", ondelete="SET NULL"), nullable=True, index=True)
    order_item_supplier: Mapped[str | None] = mapped_column(String(255), nullable=True)
    order_item_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    order_item_source_establishment_id: Mapped[int | None] = mapped_column(SQL_ID_TYPE, ForeignKey("establishments.establishment_id", ondelete="SET NULL"), nullable=True, index=True)
    order_item_destination_establishment_id: Mapped[int | None] = mapped_column(SQL_ID_TYPE, ForeignKey("establishments.establishment_id", ondelete="SET NULL"), nullable=True, index=True)
    order_item_currency_id: Mapped[int | None] = mapped_column(SQL_ID_TYPE, ForeignKey("currencies.currency_id", ondelete="SET NULL"), nullable=True, index=True)
    order_item_checkpoint_started: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    order_item_checkpoint_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    order_item_owner_user_id: Mapped[int] = mapped_column(SQL_ID_TYPE, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    order_item_created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    # --- Финансы: снимок себестоимости на момент создания позиции ---
    # cost_usd — из products.product_cost_usd на момент создания; cost_rate — курс
    # USD/RUB на тот же момент. Снимок, а не пересчёт задним числом: если товар или
    # курс позже изменятся, прошлые заказы не должны "поплыть" в отчёте. RUB/маржа
    # считаются на лету (cost_usd * cost_rate), не хранятся.
    order_item_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    order_item_cost_rate: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    # Заполняются при ручной коррекции себестоимости в разделе «Финансы».
    order_item_cost_updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    order_item_cost_updated_by_user_id: Mapped[int | None] = mapped_column(SQL_ID_TYPE, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True)
    # Закупочная цена за единицу В ВАЛЮТЕ ПОЗИЦИИ — то, что вносят в «Финансах»
    # приложения (cost_usd при этом пересчитывается для веба). NULL — не внесена.
    order_item_purchase_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    # «Фиксатор»: зафиксированную позицию нельзя править (ни закупку, ни курс).
    order_item_cost_locked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    order_item_cost_locked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    order_item_cost_locked_by_user_id: Mapped[int | None] = mapped_column(SQL_ID_TYPE, ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True)
    # Момент, когда позиция стала «Отгружено» (не дата создания заказа!) — по этому
    # полю «Финансы» фильтруют «проданное» за период. Ставится при переходе статуса
    # в «Отгружено» и сохраняется как есть, если статус остаётся «Отгружено» при
    # правках заказа (см. app/services/orders.py::_resolve_item_shipped_at);
    # обнуляется, если статус уходит от «Отгружено».
    order_item_shipped_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)

    order = relationship("Order", back_populates="items")
    product = relationship("Product", back_populates="order_items")
    status = relationship("Status", back_populates="order_items")
    source_establishment = relationship("Establishment", foreign_keys=[order_item_source_establishment_id], back_populates="source_order_items")
    destination_establishment = relationship("Establishment", foreign_keys=[order_item_destination_establishment_id], back_populates="destination_order_items")
    currency = relationship("Currency", back_populates="order_items")


class OrderComment(Base):
    __tablename__ = "order_comments"

    order_comment_id: Mapped[int] = mapped_column(SQL_ID_TYPE, primary_key=True, index=True)
    order_comment_order_id: Mapped[int] = mapped_column(SQL_ID_TYPE, ForeignKey("orders.order_id", ondelete="CASCADE"), nullable=False, index=True)
    order_comment_text: Mapped[str] = mapped_column(Text, nullable=False)
    order_comment_owner_user_id: Mapped[int] = mapped_column(SQL_ID_TYPE, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    # Закреплённое сообщение чата заказа: его текст выводится в карточке заказа в списках
    # СРМ («Все заказы», «Отгрузки») — чтобы важное было видно без открытия заказа.
    order_comment_is_pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    order_comment_created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    order = relationship("Order", back_populates="comments")
    owner = relationship("User", back_populates="order_comments")
    attachments = relationship("OrderCommentAttachment", back_populates="comment", cascade="all, delete-orphan")


class OrderCommentAttachment(Base):
    __tablename__ = "order_comment_attachments"

    attachment_id: Mapped[int] = mapped_column(SQL_ID_TYPE, primary_key=True, index=True)
    attachment_order_comment_id: Mapped[int] = mapped_column(SQL_ID_TYPE, ForeignKey("order_comments.order_comment_id", ondelete="CASCADE"), nullable=False, index=True)
    attachment_owner_user_id: Mapped[int] = mapped_column(SQL_ID_TYPE, ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    attachment_kind: Mapped[str] = mapped_column(String(50), nullable=False)
    attachment_original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    attachment_mime_type: Mapped[str] = mapped_column(String(150), nullable=False)
    attachment_storage_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    attachment_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    attachment_created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())

    comment = relationship("OrderComment", back_populates="attachments")
    owner = relationship("User", back_populates="order_comment_attachments")