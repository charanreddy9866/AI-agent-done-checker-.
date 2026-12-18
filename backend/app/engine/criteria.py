"""Finds acceptance criteria in a task and decides what kind of evidence each statement needs."""

import re

from .text import keywords, to_lines
from .types import Category

MAX_CRITERIA = 50
_BULLET = re.compile(r"^\s*(?:[-*+•]|\d{1,3}[.)])\s+(?:\[[ xX]\]\s*)?(\S.*)$")
_OBLIGATION = re.compile(r"(?i)\b(?:must|should|shall|needs? to|has to|have to|required)\b")
_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+")

_CATEGORIES: tuple[tuple[Category, re.Pattern[str]], ...] = (
    (
        Category.TESTS,
        re.compile(r"(?i)\b(?:unit |integration |e2e )?(?:tests?|specs?|test suite|coverage)\b"),
    ),
    (Category.PUSH, re.compile(r"(?i)\b(?:push(?:ed|es)?|commit(?:s|ted)?|merged?|pull request)\b")),
    (
        Category.DEPLOY,
        re.compile(
            r"(?i)\b(?:deploy(?:ed|s|ment)?|hosted|goes live|is live|made live|publicly (?:accessible|available))\b"
        ),
    ),
    (Category.MIGRATION, re.compile(r"(?i)\b(?:migrat(?:e|es|ed|ion|ions))\b")),
    (
        Category.API,
        re.compile(
            r"(?i)\b(?:(?:api|endpoint|route)\b.{0,60}\b(?:works?|working|responds?|returns?|reachable|healthy)"
            r"|(?:returns?|responds? with) (?:an? )?(?:http )?[1-5]\d\d)\b"
        ),
    ),
    (
        Category.DOCS,
        re.compile(
            r"(?i)\b(?:readme|documentation|changelog|(?:user |setup |install(?:ation)? )guide|documented)\b"
        ),
    ),
)


def extract_criteria(task: str) -> list[str]:
    """Bullets win. Without bullets, every sentence that says something checkable counts."""
    bullets: list[str] = []
    sentences: list[str] = []
    for line in to_lines(task):
        if line.lstrip().startswith(("#", "```")):
            continue
        if match := _BULLET.match(line):
            bullets.append(match.group(1))
        else:
            sentences.extend(_SENTENCE_END.split(line))
    chosen = [*bullets, *(s for s in sentences if _OBLIGATION.search(s))] if bullets else sentences

    result: list[str] = []
    seen: set[str] = set()
    for raw in chosen:
        text = raw.strip()
        key = text.lower().rstrip(".")
        if key in seen or text.endswith(":") or len(keywords(text)) < 2:
            continue
        seen.add(key)
        result.append(text[:500])
    return result[:MAX_CRITERIA]


def categories_for(text: str) -> list[Category]:
    """The evidence a statement needs. Anything without a more specific match is about the code itself."""
    found = [category for category, pattern in _CATEGORIES if pattern.search(text)]
    return found or [Category.CODE]
