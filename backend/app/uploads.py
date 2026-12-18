"""Validation of uploaded evidence. Files are only ever read as data. Nothing here runs them."""

import re
from pathlib import PurePosixPath

from .engine.types import EvidenceKind

_TEXT = frozenset(
    """
    txt log md markdown rst adoc csv tsv json jsonl xml yaml yml toml ini cfg conf diff patch html css scss js mjs
    cjs jsx ts tsx vue svelte py rb go rs java kt swift c h cc cpp hpp cs php sh ps1 sql tf proto gradle
    """.split()  # noqa: SIM905
)
_JPEG = (b"\xff\xd8\xff", "image/jpeg")
_IMAGES = {"png": (b"\x89PNG\r\n\x1a\n", "image/png"), "jpg": _JPEG, "jpeg": _JPEG}


class InvalidUpload(ValueError):
    pass


def clean_name(name: str) -> str:
    """Keeps a relative path such as src/app.py but removes anything that could escape a folder."""
    parts = [p for p in name.replace("\\", "/").split("/") if p not in ("", ".", "..")]
    cleaned = re.sub(r'[\x00-\x1f\x7f<>:"|?*]', "", "/".join(parts)).strip()
    if not cleaned:
        raise InvalidUpload("The file needs a name.")
    return cleaned[-200:]


def check_upload(name: str, data: bytes, kind: EvidenceKind) -> tuple[str, str]:
    """Returns the clean name and the content type, or raises InvalidUpload."""
    name = clean_name(name)
    if not data:
        raise InvalidUpload("The file is empty.")
    extension = PurePosixPath(name).suffix.lower().lstrip(".")
    if extension in _IMAGES:
        magic, content_type = _IMAGES[extension]
        if not data.startswith(magic):
            raise InvalidUpload("The file content does not match its extension.")
        if kind is not EvidenceKind.IMAGE:
            raise InvalidUpload("Images must be uploaded with the kind 'image'.")
        return name, content_type
    if kind is EvidenceKind.IMAGE:
        raise InvalidUpload("Only PNG and JPEG images are accepted.")
    if kind is EvidenceKind.URL:
        raise InvalidUpload("Add URLs with the URL endpoint instead of a file.")
    if extension not in _TEXT:
        raise InvalidUpload("This file type is not accepted.")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise InvalidUpload("The file must be UTF-8 text.") from None
    if "\x00" in text:
        raise InvalidUpload("The file must be plain text.")
    return name, "text/plain"
