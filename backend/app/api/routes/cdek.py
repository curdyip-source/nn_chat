from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.dependencies.auth import get_current_user
from app.schemas.cdek import CdekWaybillCreate
from app.services import cdek, cdek_orders

router = APIRouter(prefix="/cdek", tags=["cdek"])


def _guard():
    if not cdek.config.CDEK_ENABLED:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Интеграция СДЭК не настроена")


@router.get("/cities/suggest")
def suggest_cities_route(
    name: str = Query(min_length=2, max_length=100),
    _: dict = Depends(get_current_user),
) -> dict:
    """Поиск города по названию (автодополнение) — пользователь видит имена, не коды."""
    _guard()
    try:
        return {"items": cdek.suggest_cities(name)}
    except cdek.CdekError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))


@router.get("/delivery-points")
def delivery_points_route(
    city_code: int = Query(ge=1),
    query: str | None = Query(default=None, max_length=200),
    type: str = Query(default="PVZ"),
    _: dict = Depends(get_current_user),
) -> dict:
    """ПВЗ/постаматы выбранного города; при `query` фильтруем по адресу/названию."""
    _guard()
    try:
        points = cdek.delivery_points(city_code, type_=type)
    except cdek.CdekError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
    if query:
        q = query.strip().lower()
        points = [p for p in points if q in (p["address"] or "").lower() or q in (p["name"] or "").lower()]
    return {"items": points}


@router.get("/tariffs")
def tariffs_route(
    to_code: int = Query(ge=1),
    from_code: int | None = Query(default=None, ge=1),
    weight: int = Query(default=500, ge=1),
    _: dict = Depends(get_current_user),
) -> dict:
    """Доступные тарифы (цены/сроки). from_code по умолчанию — город отправителя (конфиг)."""
    _guard()
    sender = from_code or cdek.config.CDEK_SENDER_CITY_CODE
    try:
        return {"items": cdek.calculate_tariff_list(sender, to_code, weight)}
    except cdek.CdekError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))


@router.get("/prefill")
def prefill_route(
    contact_id: int | None = Query(default=None, ge=1),
    customer: str | None = Query(default=None, max_length=255),
    _: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """СДЭК-данные покупателя (из его прошлых заказов) — для автозаполнения заказа.

    Только по contact_id. customer (имя) принимаем ради старых сборок приложения,
    но игнорируем — по имени подтягивались данные чужих тёзок.
    """
    return {"item": cdek_orders.get_prefill(db, contact_id)}


@router.get("/defaults")
def origin_default_route(
    _: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Дефолт отправителя (последний использованный ПВЗ сдачи + город) — для подстановки."""
    return {"item": cdek_orders.get_origin_default(db)}


@router.post("/orders/{order_id}/waybill", status_code=status.HTTP_201_CREATED)
def create_waybill_route(
    order_id: int,
    payload: CdekWaybillCreate,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Создать накладную СДЭК для заказа (сохраняет uuid/трек/статус в заказ)."""
    return {"item": cdek_orders.create_waybill(db, order_id, payload, current_user)}


@router.delete("/orders/{order_id}/waybill")
def delete_waybill_route(
    order_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Сбросить накладную СДЭК заказа (удалить в CDEK + очистить), чтобы создать заново."""
    return {"item": cdek_orders.delete_waybill(db, order_id)}


@router.get("/orders/{order_id}/status")
def waybill_status_route(
    order_id: int,
    _: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Актуальный статус накладной СДЭК заказа (подтягивает из CDEK)."""
    return {"item": cdek_orders.get_status(db, order_id)}


@router.post("/webhook")
async def cdek_webhook_route(request: Request) -> dict:
    """Приёмник статус-вебхуков CDEK. Без авторизации — вызывает сам CDEK.

    Сразу отвечаем 200 и обновляем статус в фоне. Иначе молчание СДЭК (до 20 с)
    замораживает единственный процесс чата, и не открываются даже обычные заказы.
    """
    try:
        body = await request.json()
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    cdek_orders.schedule_status_webhook(body)
    return {"ok": True}
