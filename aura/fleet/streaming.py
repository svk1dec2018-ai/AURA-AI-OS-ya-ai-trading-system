from __future__ import annotations  # noqa: I001

import importlib
import json
import time
import typing


DEFAULT_SSE_STREAMS = (
    "system.health",
    "ml.vote",
    "agents.verdict",
    "risk.decision",
    "execution.fill",
)


class RedisFleetSSE:
    """Synchronous Redis Streams reader for the local HTTP SSE gateway."""

    def __init__(
        self,
        url: str,
        *,
        namespace: str = "aura",
        client: typing.Any | None = None,
    ) -> None:
        self.url = url
        self.namespace = namespace
        self._client = client
        self._redis_errors: tuple[type[Exception], ...] = ()
        try:
            redis_exceptions = importlib.import_module("redis.exceptions")
        except ModuleNotFoundError:
            pass
        else:
            self._redis_errors = (redis_exceptions.RedisError,)

    @property
    def client(self) -> typing.Any:
        if self._client is None:
            try:
                redis = __import__("redis")
            except ModuleNotFoundError as exc:
                raise RuntimeError(
                    "Fleet streaming requires AURA distributed dependencies"
                ) from exc
            self._client = redis.from_url(
                self.url,
                decode_responses=True,
                socket_connect_timeout=2.0,
                socket_timeout=10.0,
            )
        return self._client

    def ping(self) -> bool:
        try:
            return bool(self.client.ping())
        except self._redis_errors as exc:
            raise RuntimeError("Redis connection failed") from exc

    def close(self) -> None:
        if self._client is not None:
            self._client.close()

    def iter_sse(
        self,
        streams: tuple[str, ...] = DEFAULT_SSE_STREAMS,
        *,
        duration_seconds: float = 30.0,
        block_ms: int = 5000,
    ) -> typing.Iterator[bytes]:
        if duration_seconds <= 0:
            raise ValueError("duration_seconds must be positive")
        if block_ms <= 0:
            raise ValueError("block_ms must be positive")
        if not streams:
            raise ValueError("at least one fleet stream is required")

        cursors = {
            self._stream_name(stream): "$"
            for stream in streams
        }
        deadline = time.monotonic() + duration_seconds
        while time.monotonic() < deadline:
            try:
                rows = self.client.xread(
                    cursors,
                    block=block_ms,
                    count=100,
                )
            except self._redis_errors as exc:
                raise RuntimeError("Redis stream read failed") from exc
            if not rows:
                yield b": heartbeat\n\n"
                continue
            for stream_name, records in rows:
                logical_stream = self._logical_name(str(stream_name))
                for record_id, fields in records:
                    cursors[str(stream_name)] = str(record_id)
                    raw = fields.get("event")
                    if not raw:
                        continue
                    try:
                        event = json.loads(raw)
                    except (TypeError, json.JSONDecodeError):
                        continue
                    payload = json.dumps(
                        {
                            "stream": logical_stream,
                            "record_id": str(record_id),
                            "event": event,
                        },
                        separators=(",", ":"),
                    )
                    yield (
                        "id: "
                        + logical_stream
                        + "|"
                        + str(record_id)
                        + "\n"
                        + "data: "
                        + payload
                        + "\n\n"
                    ).encode("utf-8")

    def _stream_name(self, stream: str) -> str:
        normalized = stream.strip().replace(" ", "_")
        if not normalized:
            raise ValueError("stream is required")
        return f"{self.namespace}:{normalized}"

    def _logical_name(self, stream_name: str) -> str:
        prefix = self.namespace + ":"
        return stream_name.removeprefix(prefix)
