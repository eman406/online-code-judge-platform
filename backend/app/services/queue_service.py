import logging
import socket
from urllib.parse import urlparse

from app.core.config import settings

logger = logging.getLogger(__name__)


class RedisQueueClient:
    """Lightweight RESP2 Redis client using stdlib sockets (no external dependency)."""

    def __init__(self, redis_url: str | None = None, timeout: float = 3.0) -> None:
        self.redis_url = redis_url or settings.REDIS_URL
        self.timeout = timeout

    def _parse_url(self) -> tuple[str, int, int, str | None]:
        parsed = urlparse(self.redis_url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 6379
        db_index = 0
        if parsed.path and parsed.path.strip("/"):
            try:
                db_index = int(parsed.path.strip("/"))
            except ValueError:
                db_index = 0
        password = parsed.password
        return host, port, db_index, password

    def _encode_command(self, *args: str | int) -> bytes:
        parts = [f"*{len(args)}\r\n".encode()]
        for arg in args:
            raw = str(arg).encode("utf-8")
            parts.append(f"${len(raw)}\r\n".encode() + raw + b"\r\n")
        return b"".join(parts)

    def _read_line(self, reader) -> bytes:
        line = reader.readline()
        if not line:
            raise ConnectionError("Unexpected EOF from Redis")
        return line[:-2] if line.endswith(b"\r\n") else line

    def _read_response(self, reader):
        line = self._read_line(reader)
        prefix = line[:1]
        payload = line[1:]

        if prefix == b"+":
            return payload.decode("utf-8", errors="replace")
        if prefix == b"-":
            raise RuntimeError(payload.decode("utf-8", errors="replace"))
        if prefix == b":":
            return int(payload)
        if prefix == b"$":
            length = int(payload)
            if length == -1:
                return None
            data = reader.read(length)
            reader.read(2)  # Consume CRLF
            return data.decode("utf-8", errors="replace")
        if prefix == b"*":
            count = int(payload)
            if count == -1:
                return None
            return [self._read_response(reader) for _ in range(count)]
        raise RuntimeError(f"Unsupported Redis RESP prefix: {prefix!r}")

    def _execute(self, *args: str | int, socket_timeout: float | None = None):
        host, port, db_index, password = self._parse_url()
        effective_timeout = socket_timeout or self.timeout

        with socket.create_connection((host, port), timeout=effective_timeout) as sock:
            sock.settimeout(effective_timeout)
            reader = sock.makefile("rb")
            if password:
                sock.sendall(self._encode_command("AUTH", password))
                self._read_response(reader)
            if db_index:
                sock.sendall(self._encode_command("SELECT", db_index))
                self._read_response(reader)
            sock.sendall(self._encode_command(*args))
            return self._read_response(reader)

    def ping(self) -> bool:
        try:
            return self._execute("PING") == "PONG"
        except (OSError, RuntimeError, ValueError) as exc:
            logger.debug("Redis ping failed: %s", type(exc).__name__)
            return False

    def enqueue_submission(self, submission_id: int) -> bool:
        try:
            self._execute("LPUSH", settings.SUBMISSION_QUEUE_NAME, submission_id)
            return True
        except (OSError, RuntimeError, ValueError) as exc:
            logger.warning("Redis enqueue failed: %s", type(exc).__name__)
            return False

    def dequeue_submission(self, timeout_seconds: int = 5) -> int | None:
        try:
            res = self._execute(
                "BRPOP",
                settings.SUBMISSION_QUEUE_NAME,
                timeout_seconds,
                socket_timeout=timeout_seconds + 2.0,
            )
            if isinstance(res, list) and len(res) == 2:
                return int(res[1])
            return None
        except (OSError, RuntimeError, ValueError) as exc:
            logger.debug("Redis dequeue failed: %s", type(exc).__name__)
            return None

    def queue_length(self) -> int | None:
        try:
            res = self._execute("LLEN", settings.SUBMISSION_QUEUE_NAME)
            return int(res) if res is not None else 0
        except (OSError, RuntimeError, ValueError):
            return None

    def check_rate_limit(
        self,
        key: str,
        *,
        limit: int = 15,
        window_seconds: int = 60,
    ) -> bool:
        """Return True if request is within limit; fails open if Redis is unavailable."""
        try:
            current = self._execute("INCR", key)
            if current == 1:
                self._execute("EXPIRE", key, window_seconds)
            return int(current) <= limit
        except (OSError, RuntimeError, ValueError):
            return True

    def get_status(self) -> dict[str, object]:
        connected = self.ping()
        length = self.queue_length() if connected else None
        return {
            "connected": connected,
            "queue_name": settings.SUBMISSION_QUEUE_NAME,
            "queue_length": length,
        }


queue_client = RedisQueueClient()
