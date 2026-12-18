"""Text helpers shared by the engine. Every pattern runs on length-limited lines to keep matching fast."""

import re

MAX_LINE = 2_000
_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_WORD = re.compile(r"[^\W_]+")
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")

_STOPWORDS = frozenset(
    """
    a about above after again all also an and any are as at be because been before being below
    between both but by can could did do does doing done down during each every few for from further
    get given had has have having here how i if in into is it its itself just let like make makes
    making may me more most must my need needs new no nor not now of off on once only or other our
    out over own please same shall should so some such sure than that the their them then there
    these they this those through to too under until up use used user users using very want was we
    were what when where which while who why will with within without would you your work works
    working properly correctly ensure able
    """.split()  # noqa: SIM905
)

_SECRETS = (
    re.compile(r"-----BEGIN (?:[A-Z]+ ){0,3}PRIVATE KEY-----"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}"),
    re.compile(r"(?i)(?<=bearer )[A-Za-z0-9._~+/-]{16,}"),
    re.compile(r"(?i)(?<=://)[^/\s:@]{1,64}:[^/\s@]{1,128}(?=@)"),
)
_SECRET_ASSIGNMENT = re.compile(
    r"""(?i)\b([\w-]{0,40}(?:password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token)["']?\s{0,3}[:=]\s{0,3})"""
    r"""(["']?)([^\s"',;]{8,})"""
)


def to_lines(text: str) -> list[str]:
    return [line[:MAX_LINE] for line in _ANSI.sub("", text).splitlines()]


def excerpt(text: str, limit: int = 200) -> str:
    clean = " ".join(redact(text).split())
    return clean if len(clean) <= limit else clean[: limit - 1] + "…"


def redact(text: str) -> str:
    """Hides values that look like credentials, so they never reach reports, logs or an AI provider."""
    for pattern in _SECRETS:
        text = pattern.sub("[hidden]", text)
    return _SECRET_ASSIGNMENT.sub(r"\1\2[hidden]", text)


def contains_secret(text: str) -> bool:
    return any(pattern.search(text) for pattern in _SECRETS)


def _stem(word: str) -> str:
    if len(word) > 5 and word.endswith("ing"):
        word = word[:-3]
    elif len(word) > 4 and word.endswith(("ied", "ies")):
        word = word[:-3] + "y"
    elif (len(word) > 4 and word.endswith("ed")) or (
        len(word) > 4 and word.endswith(("ses", "xes", "zes", "ches", "shes"))
    ):
        word = word[:-2]
    elif len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        word = word[:-1]
    if len(word) > 4 and word.endswith("e"):
        word = word[:-1]
    if len(word) > 4 and word[-1] == word[-2] and word[-1] in "bdgmnprt":
        word = word[:-1]
    return word


def keywords(text: str) -> frozenset[str]:
    """Comparable keywords from prose or code. Splits camelCase and snake_case."""
    words = (match.lower() for match in _WORD.findall(_CAMEL.sub(" ", text)))
    return frozenset(_stem(w) for w in words if len(w) > 1 and w not in _STOPWORDS)


def overlap(wanted: frozenset[str], available: frozenset[str]) -> float:
    """Share of the wanted keywords that are available."""
    return len(wanted & available) / len(wanted) if wanted else 0.0
