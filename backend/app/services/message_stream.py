"""Рассылка живых событий в SSE.

Подписчики этого процесса получают событие сразу. Если задан REDIS_URL, то же
событие уходит в Redis, и его забирают другие процессы. Своё эхо из Redis
игнорируется, чтобы клиент не видел событие дважды. Нет Redis или он недоступен —
этот процесс всё равно раздаёт события своим соединениям. Пропущенное клиент
догоняет сверкой.
"""

from __future__ import annotations

import asyncio
import json
import logging
import threading
import uuid

logger = logging.getLogger("app.message_stream")

CHANNEL = "nufnaf:events"
_QUEUE_MAXSIZE = 200


def encode_remote(origin: str, event: dict) -> str:
    return json.dumps({"origin": origin, "event": event}, ensure_ascii=False)


def decode_remote(raw: str, own_origin: str) -> dict | None:
    """Событие другого процесса. Своё эхо и битый пакет — None."""
    try:
        payload = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict) or payload.get("origin") == own_origin:
        return None
    event = payload.get("event")
    if not isinstance(event, dict):
        return None
    return event


class MessageStreamBroker:
    def __init__(self, redis_url: str = "", queue_maxsize: int = _QUEUE_MAXSIZE) -> None:
        self._url = redis_url.strip()
        self._queue_maxsize = queue_maxsize
        self._origin = uuid.uuid4().hex
        self._loop: asyncio.AbstractEventLoop | None = None
        self._subscribers: set[asyncio.Queue] = set()
        self._lock = threading.Lock()
        self._client = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop, client=None) -> None:
        """Запомнить цикл событий. client — подмена Redis в тестах."""
        self._loop = loop
        if client is not None:
            self._client = client
            return
        if self._client is not None or not self._url:
            return
        try:
            self._connect()
        except Exception:
            logger.warning("message_stream.redis_unavailable", exc_info=True)

    def close(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2)
        self._thread = None
        client = self._client
        self._client = None
        if client is not None:
            try:
                client.close()
            except Exception:
                logger.warning("message_stream.redis_close_failed", exc_info=True)

    def subscribe(self) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=self._queue_maxsize)
        with self._lock:
            self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        with self._lock:
            self._subscribers.discard(queue)

    def publish(self, event: dict) -> None:
        """Раздать событие своим соединениям и, если есть Redis, другим процессам."""
        self._deliver(event)
        client = self._client
        if client is None:
            return
        try:
            client.publish(CHANNEL, encode_remote(self._origin, event))
        except Exception:
            logger.warning("message_stream.redis_publish_failed", extra={"event_type": "message_stream.redis_publish_failed"})

    def receive_remote(self, raw: str) -> None:
        event = decode_remote(raw, self._origin)
        if event is not None:
            self._deliver(event)

    def _deliver(self, event: dict) -> None:
        loop = self._loop
        if loop is None:
            return
        with self._lock:
            subscribers = list(self._subscribers)
        for queue in subscribers:
            loop.call_soon_threadsafe(self._put_nowait, queue, event)

    @staticmethod
    def _put_nowait(queue: asyncio.Queue, event: dict) -> None:
        try:
            queue.put_nowait(event)
        except asyncio.QueueFull:
            logger.warning("message_stream.drop", extra={"event_type": "message_stream.drop"})

    def _connect(self) -> None:
        import redis

        client = redis.Redis.from_url(
            self._url,
            socket_connect_timeout=2,
            health_check_interval=30,
        )
        client.ping()
        self._client = client
        self._stop.clear()
        self._thread = threading.Thread(target=self._listen, name="message-stream-redis", daemon=True)
        self._thread.start()
        logger.info("message_stream.redis_connected")

    def _listen(self) -> None:
        while not self._stop.is_set():
            try:
                self._listen_once()
            except Exception:
                logger.warning("message_stream.redis_listen_failed", exc_info=True)
                if self._stop.wait(2):
                    return

    def _listen_once(self) -> None:
        client = self._client
        if client is None:
            return
        pubsub = client.pubsub()
        try:
            pubsub.subscribe(CHANNEL)
            while not self._stop.is_set():
                message = pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if not message or message.get("type") != "message":
                    continue
                data = message.get("data")
                if isinstance(data, bytes):
                    data = data.decode()
                if isinstance(data, str):
                    self.receive_remote(data)
        finally:
            try:
                pubsub.close()
            except Exception:
                pass


def _redis_url() -> str:
    from app.core.config import REDIS_URL

    return REDIS_URL


broker = MessageStreamBroker(_redis_url())
