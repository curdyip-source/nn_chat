import hmac

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import SITE_ORDER_KEY, SITE_ORDER_LOGIN
from app.core.database import get_db
from app.core.request_context import set_current_user_id
from app.core.site_order_access import site_order_key_allowed
from app.core.tokens import decode_access_token
from app.models.user_sessions import UserSession
from app.repositories.sessions import SessionRepository
from app.repositories.users import UserRepository
from app.services.serializers import serialize_user
from app.services.users import get_user_by_id_or_401


def get_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Требуется авторизация")

    prefix = "Bearer "
    if not authorization.startswith(prefix):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Неверный формат токена")

    token = authorization[len(prefix):].strip()
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Пустой токен")

    return token


def _user_for_site_order_key(request: Request, key: str, db: Session) -> dict:
    if not SITE_ORDER_KEY or not hmac.compare_digest(key, SITE_ORDER_KEY):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Неверный ключ заказа с сайта")
    if not site_order_key_allowed(request.method, request.url.path):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Этим ключом можно только создать заказ с сайта",
        )
    row = UserRepository(db).get_by_login(SITE_ORDER_LOGIN)
    if row is None or not row.user_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Учётка заказа с сайта не найдена")
    user = serialize_user(row)
    set_current_user_id(user["user_id"])
    request.state.user_id = user["user_id"]
    return user


def get_current_user(request: Request, authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> dict:
    site_key = request.headers.get("x-site-order-key")
    if site_key:
        return _user_for_site_order_key(request, site_key, db)
    session = get_current_session(authorization, db)

    try:
        user = get_user_by_id_or_401(db, session.session_user_id)
        set_current_user_id(user["user_id"])
        request.state.user_id = user["user_id"]
        return user
    except HTTPException:
        SessionRepository(db).delete_by_id(session.session_id)
        raise


def get_current_session(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> UserSession:
    token = get_bearer_token(authorization)
    payload = decode_access_token(token)
    session = SessionRepository(db).get_active_by_id(payload["session_id"])
    if not session:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Сессия не найдена")
    if session.session_user_id != payload["user_id"]:
        SessionRepository(db).delete_by_id(session.session_id)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Сессия не соответствует токену")
    return session


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if not user["user_admin"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Нужны права администратора")
    return user


def require_section(*keys: str):
    """Доступ по разделам СРМ (user_sections) — как гейтинг вкладок во фронте
    (AppShell.tsx: CRM_KEYS), только теперь проверяется и на сервере, а не только
    скрытием кнопки в сайдбаре. Админ — всегда; user_sections=None — доступ ко всем
    разделам (дефолт); иначе нужны ВСЕ переданные ключи (напр. "crm" и "finance")."""

    def _dependency(user: dict = Depends(get_current_user)) -> dict:
        if user["user_admin"]:
            return user
        sections = user.get("user_sections")
        if sections is None or all(key in sections for key in keys):
            return user
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Нет доступа к этому разделу")

    return _dependency