import json
import logging
from datetime import UTC, datetime

from .engine.text import redact

_FIELDS = ("request_id", "method", "path", "status", "ms", "forwarded")


class JsonFormatter(logging.Formatter):
    """One JSON object per line. Values that look like credentials are hidden."""

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, object] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact(record.getMessage()),
        }
        entry.update({key: getattr(record, key) for key in _FIELDS if hasattr(record, key)})
        if record.exc_info:
            entry["error"] = redact(self.formatException(record.exc_info))
        return json.dumps(entry, ensure_ascii=False)


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    logging.getLogger("uvicorn.access").disabled = True
    # httpx logs full URLs, which can contain private query strings.
    logging.getLogger("httpx").setLevel(logging.WARNING)
