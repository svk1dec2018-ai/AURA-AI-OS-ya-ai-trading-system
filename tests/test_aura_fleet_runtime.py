import asyncio
import json
import sys
import threading
from datetime import UTC, datetime
from http.client import HTTPConnection
from http.server import HTTPServer
from io import BytesIO
from pathlib import Path
from types import ModuleType

import pytest

from aura.fleet.bus import InMemoryEventBus
from aura.fleet.events import FleetEvent, FleetEventKind
from aura.fleet.manifest import AURA_FLEET
from aura.fleet.streaming import RedisFleetSSE
from aura.fleet.worker import FleetWorker


def test_worker_emits_health_without_business_fabrication() -> None:
    async def scenario():
        bus = InMemoryEventBus()
        service = next(item for item in AURA_FLEET if item.service_id == "aura-ml")
        worker = FleetWorker(service, bus, heartbeat_seconds=0.01)
        task = asyncio.create_task(worker.run())
        await asyncio.sleep(0.03)
        worker.stop()
        await task
        rows = await bus.read("system.health", after_id="0-0", count=50)
        assert rows
        assert all(event.kind is FleetEventKind.SYSTEM_HEALTH for _, event in rows)
        assert any(event.payload["service_id"] == "aura-ml" for _, event in rows)
        assert not await bus.read("ml.vote", after_id="0-0", count=10)

    asyncio.run(scenario())


def test_in_memory_latest_cursor_matches_redis_semantics() -> None:
    async def scenario():
        bus = InMemoryEventBus()
        first = FleetEvent(
            kind=FleetEventKind.SYSTEM_HEALTH,
            source="test",
            occurred_at=datetime(2026, 9, 19, 12, 0, tzinfo=UTC),
        )
        await bus.publish("system.health", first)
        assert await bus.read("system.health", after_id="$", count=10) == ()

    asyncio.run(scenario())


class FakeRedisClient:
    def __init__(self) -> None:
        self.calls = 0
        self.closed = False

    def ping(self):
        return True

    def xread(self, _streams, block=None, count=None):
        self.calls += 1
        if self.calls == 1:
            payload = json.dumps(
                FleetEvent(
                    kind=FleetEventKind.SYSTEM_HEALTH,
                    source="aura-data",
                    payload={"state": "running"},
                ).model_dump(mode="json"),
                default=str,
            )
            return [(
                "aura:system.health",
                [("1-0", {"event": payload})],
            )]
        return []

    def close(self):
        self.closed = True


def test_sse_reader_serializes_redis_fleet_event() -> None:
    client = FakeRedisClient()
    reader = RedisFleetSSE("redis://unused", client=client)
    assert reader.ping() is True
    iterator = reader.iter_sse(("system.health",), duration_seconds=1.0, block_ms=1)
    first = next(iterator).decode("utf-8")
    assert "system.health|1-0" in first
    assert '"source":"aura-data"' in first
    assert '"state":"running"' in first
    reader.close()
    assert client.closed is True


@pytest.fixture
def redis_stub(monkeypatch):
    redis = ModuleType("redis")
    errors = ModuleType("redis.exceptions")
    errors.RedisError = type("RedisError", (Exception,), {})
    for name in ("ConnectionError", "AuthenticationError", "TimeoutError"):
        setattr(errors, name, type(name, (errors.RedisError,), {}))
    redis.exceptions = errors
    monkeypatch.setitem(sys.modules, "redis", redis)
    monkeypatch.setitem(sys.modules, "redis.exceptions", errors)
    return redis


def test_sse_reader_keeps_redis_dependency_optional(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "redis", None)
    monkeypatch.setitem(sys.modules, "redis.exceptions", None)
    reader = RedisFleetSSE("redis://unused", client=FakeRedisClient())
    assert reader.ping() is True
    reader.close()
    with pytest.raises(RuntimeError, match="requires AURA distributed dependencies"):
        RedisFleetSSE("redis://unused").ping()


def test_sse_reader_bounds_network_timeouts(redis_stub) -> None:
    options = {}
    client = FakeRedisClient()

    def from_url(url, **kwargs):
        options.update(kwargs)
        return client

    redis_stub.from_url = from_url
    reader = RedisFleetSSE("redis://unused")
    try:
        assert reader.ping() is True
        assert 0 < options["socket_connect_timeout"] <= 5
        # XREAD normally blocks for five seconds; allow that healthy wait while
        # bounding a stalled socket rather than hanging the HTTP worker forever.
        assert 5 < options["socket_timeout"] <= 15
    finally:
        reader.close()


@pytest.mark.parametrize("error_name", ["ConnectionError", "AuthenticationError", "TimeoutError"])
def test_fleet_http_returns_503_without_redis_credentials(
    redis_stub, monkeypatch, error_name
) -> None:
    from aura.webapp.server_v3 import AuraRequestHandlerV3

    secret_url = "redis://owner:private-password@127.0.0.1:6379/0"
    client = FakeRedisClient()

    def unavailable():
        raise getattr(redis_stub.exceptions, error_name)(secret_url)

    client.ping = unavailable
    redis_stub.from_url = lambda url, **kwargs: client
    monkeypatch.setenv("AURA_REDIS_URL", secret_url)
    server = HTTPServer(("127.0.0.1", 0), AuraRequestHandlerV3)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connection = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
    try:
        connection.request("GET", "/api/fleet/events")
        response = connection.getresponse()
        body = response.read().decode("utf-8")
        assert response.status == 503
        assert json.loads(body) == {
            "ok": False,
            "error": "Fleet Redis unavailable: Redis connection failed",
        }
        assert secret_url not in body
        assert "private-password" not in body
    finally:
        connection.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
    assert client.closed is True


def test_fleet_stream_emits_safe_error_and_closes_after_redis_read_failure(
    redis_stub, monkeypatch
) -> None:
    from aura.webapp.server_v3 import AuraRequestHandlerV3

    client = FakeRedisClient()
    first_read = client.xread

    def xread(*args, **kwargs):
        if client.calls:
            raise redis_stub.exceptions.ConnectionError("redis://owner:private-password@host/0")
        return first_read(*args, **kwargs)

    client.xread = xread
    redis_stub.from_url = lambda url, **kwargs: client
    handler = object.__new__(AuraRequestHandlerV3)
    handler.wfile = BytesIO()
    statuses = []
    monkeypatch.setattr(handler, "send_response", statuses.append)
    monkeypatch.setattr(handler, "send_header", lambda *args: None)
    monkeypatch.setattr(handler, "_security_headers", lambda: None)
    monkeypatch.setattr(handler, "end_headers", lambda: None)

    handler._stream_fleet_events(("system.health",))

    raw = handler.wfile.getvalue().decode("utf-8")
    frames = [json.loads(line[6:]) for line in raw.splitlines() if line.startswith("data: ")]
    assert statuses == [200]
    assert frames[0]["stream"] == "system.health"
    assert frames[1] == {"error": "Redis stream read failed"}
    assert "private-password" not in raw
    assert client.closed is True


def test_beginner_fleet_launchers_exist() -> None:
    root = Path(__file__).resolve().parents[1]
    start_cmd = root / "START_AURA_FLEET.cmd"
    start_ps = root / "scripts" / "start_aura_fleet.ps1"
    stop_cmd = root / "STOP_AURA_FLEET.cmd"
    assert start_cmd.exists()
    assert start_ps.exists()
    assert stop_cmd.exists()
    text = start_ps.read_text(encoding="utf-8")
    assert "redis:7-alpine" in text
    assert "aura.fleet.process_supervisor" in text
    assert "AURA FLEET READY" in text
