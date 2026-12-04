"""Живые события доходят своим клиентам и чужому процессу, без второго эха."""
import asyncio

from app.services.message_stream import MessageStreamBroker, decode_remote, encode_remote


class _Redis:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.published: list[tuple[str, str]] = []

    def publish(self, channel: str, message: str) -> None:
        if self.fail:
            raise ConnectionError("redis down")
        self.published.append((channel, message))


def test_subscriber_receives_the_event_once():
    redis = _Redis()
    loop = asyncio.new_event_loop()
    broker = MessageStreamBroker()
    broker.bind_loop(loop, client=redis)
    queue = broker.subscribe()

    async def go():
        broker.publish({"type": "created", "id": 7})
        await asyncio.sleep(0)
        return queue.get_nowait()

    try:
        assert loop.run_until_complete(go()) == {"type": "created", "id": 7}
    finally:
        loop.close()
    assert len(redis.published) == 1
    assert decode_remote(redis.published[0][1], broker._origin) is None


def test_other_process_event_is_delivered_and_own_echo_is_not():
    loop = asyncio.new_event_loop()
    broker = MessageStreamBroker()
    broker.bind_loop(loop, client=_Redis())
    queue = broker.subscribe()

    async def go():
        broker.receive_remote(encode_remote("other-process", {"type": "updated"}))
        broker.receive_remote(encode_remote(broker._origin, {"type": "created"}))
        await asyncio.sleep(0)
        assert queue.get_nowait() == {"type": "updated"}
        assert queue.empty()

    try:
        loop.run_until_complete(go())
    finally:
        loop.close()


def test_redis_outage_still_delivers_locally():
    loop = asyncio.new_event_loop()
    broker = MessageStreamBroker()
    broker.bind_loop(loop, client=_Redis(fail=True))
    queue = broker.subscribe()

    async def go():
        broker.publish({"type": "deleted", "message_id": 3})
        await asyncio.sleep(0)
        return queue.get_nowait()

    try:
        assert loop.run_until_complete(go()) == {"type": "deleted", "message_id": 3}
    finally:
        loop.close()


def test_full_queue_drops_the_extra_event():
    loop = asyncio.new_event_loop()
    broker = MessageStreamBroker(queue_maxsize=1)
    broker.bind_loop(loop, client=_Redis())
    queue = broker.subscribe()

    async def go():
        broker.publish({"n": 1})
        broker.publish({"n": 2})
        await asyncio.sleep(0)
        assert queue.get_nowait() == {"n": 1}
        assert queue.empty()

    try:
        loop.run_until_complete(go())
    finally:
        loop.close()


def test_unsubscribed_client_receives_nothing():
    loop = asyncio.new_event_loop()
    broker = MessageStreamBroker()
    broker.bind_loop(loop, client=_Redis())
    queue = broker.subscribe()
    broker.unsubscribe(queue)

    async def go():
        broker.publish({"type": "created"})
        await asyncio.sleep(0)
        assert queue.empty()

    try:
        loop.run_until_complete(go())
    finally:
        loop.close()
