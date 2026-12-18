"""Serves the built web app. Every file is listed at startup, so a request can never reach another path."""

import base64
import hashlib
import mimetypes
import re
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response

_INLINE_SCRIPT = re.compile(r"<script(?![^>]*\ssrc=)[^>]*>(.*?)</script>", re.DOTALL)
BASE_POLICY = (
    "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; font-src 'self'; "
    "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)


@dataclass(frozen=True)
class _File:
    body: bytes
    media_type: str
    headers: dict[str, str]


def page_policy(html: str) -> str:
    """Allows exactly the inline scripts that the build put in this page, by hash."""
    hashes = {
        base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        for script in _INLINE_SCRIPT.findall(html)
        if script
    }
    sources = " ".join(["'self'", *(f"'sha256-{value}'" for value in sorted(hashes))])
    return f"{BASE_POLICY}; script-src {sources}"


def _load(root: Path) -> dict[str, _File]:
    files: dict[str, _File] = {}
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        name = path.relative_to(root).as_posix()
        if "/__next." in f"/{name}":
            # On Windows, Next.js writes folders where the browser asks for dots.
            folder, _, rest = f"/{name}".rpartition("/__next.")
            name = f"{folder}/__next.{rest.replace('/', '.')}".lstrip("/")
        body = path.read_bytes()
        if name.endswith(".html"):
            headers = {"Content-Security-Policy": page_policy(body.decode()), "Cache-Control": "no-cache"}
            entry = _File(body, "text/html; charset=utf-8", headers)
            files[name.removesuffix(".html").removesuffix("index").rstrip("/")] = entry
            continue
        cache = "public, max-age=31536000, immutable" if name.startswith("_next/static/") else "no-cache"
        media_type = "text/javascript" if name.endswith(".js") else mimetypes.guess_type(name)[0]
        files[name] = _File(body, media_type or "application/octet-stream", {"Cache-Control": cache})
    return files


def mount_site(app: FastAPI, root: Path) -> None:
    files = _load(root)

    # Next.js sends HEAD requests before it moves between static pages.
    @app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def site(path: str, request: Request) -> Response:
        if path.startswith("api/"):
            raise HTTPException(404, "Not found.")
        entry = files.get(path.rstrip("/"))
        status = 200
        if entry is None:
            entry = files.get("404")
            status = 404
        if entry is None:
            raise HTTPException(404, "Not found.")
        return Response(entry.body, status_code=status, media_type=entry.media_type, headers=entry.headers)
