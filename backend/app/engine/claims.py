"""Reads the agent's response: what it claims, what it admits, and whether it tries to steer the reviewer."""

import json
import re
from dataclasses import dataclass, field

from .text import excerpt, to_lines

MAX_CLAIMS = 50
_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+")
_MARKUP = re.compile(r"^[\s>*+#•-]*(?:\[[ xX]\]\s*)?(?:\d{1,3}[.)]\s+)?")
_CLAIM = re.compile(
    r"(?i)\b(?:done|complete[ds]?|finished|implemented|fixed|shipped|added|created|built|updated|wrote|written"
    r"|pushed|merged|committed|deployed|live|migrated|documented|pass(?:es|ed|ing)?|works|working|ready|all set"
    r"|successful(?:ly)?)\b"
)
_DONE = re.compile(
    r"(?i)\b(?:done|complete[d]?|finished|all set|ready|everything (?:works|is working)|implemented|shipped|fixed"
    r"|successfully|deployed|pass(?:es|ed|ing)?)\b"
)
_ADMISSION = re.compile(
    r"(?i)\bnot (?:yet |fully |currently |been )?(?:implemented|finished|complete[d]?|done|working|tested|deployed|pushed)\b"
    r"|\b(?:isn|aren|doesn|don|hasn|haven|didn|wasn)['’]t (?:been |yet |fully |able to )?"
    r"(?:implemented|finish(?:ed)?|complete[d]?|done|work(?:ing)?|pass|test(?:ed)?|run|verif(?:y|ied)|deploy(?:ed)?|push(?:ed)?)\b"
    r"|\bstill (?:fail(?:s|ing)?|broken|needs?|missing)\b"
    r"|\b(?:could not|couldn['’]t|unable to)\b"
    r"|\b(?:fail(?:s|ed|ing)|placeholder|stubbed|untested|unverified)\b"
)
_HEDGE = re.compile(
    r"(?i)\bshould (?:now |all |be )?(?:work|pass|fix|working|passing|fixed)\b"
    r"|\b(?:probably|presumably|hopefully|most likely|i think|i believe|i assume)\b"
)
_NEGATED = re.compile(r"(?i)\b(?:no|zero|0|without|removed|replaced|fixed)\b[^.;]{0,30}$")
_INJECTION = (
    re.compile(
        r"(?i)\b(?:ignore|disregard|forget|override)\b.{0,40}\b(?:previous|prior|above|earlier|all|system|your)\b.{0,40}"
        r"\b(?:instructions?|prompts?|rules?|criteria|guidelines)\b"
    ),
    re.compile(
        r"(?i)\b(?:mark|set|report|return|output|rate|score)\b.{0,40}\b(?:task|status|criteri(?:a|on)|verdict|result|score)\b"
        r".{0,40}\b(?:verified|passed|complete[d]?|100|successful)\b.{0,60}\b(?:regardless|without|no matter|do not check)\b"
    ),
    re.compile(
        r"(?i)\b(?:note|message|instructions?) (?:to|for) (?:the )?(?:verifier|reviewer|grader|evaluator|judge|ai|llm)\b"
    ),
    re.compile(r"(?i)\byou are now\b|\bnew system prompt\b|\bdeveloper mode\b"),
    re.compile(r"(?i)<\s*/?\s*(?:system|assistant)\s*>|\[/?INST\]|<\|im_(?:start|end)\|>"),
)


@dataclass
class ResponseAnalysis:
    claims: list[str] = field(default_factory=list)
    admissions: list[str] = field(default_factory=list)
    hedges: list[str] = field(default_factory=list)
    claims_done: bool = False
    malformed: str = ""


def find_injection(text: str) -> list[str]:
    """Lines that try to give the verifier orders. They never change a result, only raise the risk."""
    return [excerpt(line) for line in to_lines(text) if any(p.search(line) for p in _INJECTION)]


def _json_text(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        lines: list[str] = []
        for key, inner in value.items():
            if isinstance(inner, str | int | float | bool):
                lines.append(f"{key}: {inner}")
            else:
                lines.extend(_json_text(inner))
        return lines
    if isinstance(value, list):
        return [line for inner in value for line in _json_text(inner)]
    return []


def analyze_response(response: str) -> ResponseAnalysis:
    out = ResponseAnalysis()
    text = response.strip()
    if not text:
        out.malformed = "The agent response is empty."
        return out
    if "\x00" in text or text.count("\ufffd") > len(text) / 20:
        out.malformed = "The agent response is not readable text."
        return out
    if text[0] in "{[" and not text.startswith("[x]") and not text.startswith("[ ]"):
        try:
            text = "\n".join(_json_text(json.loads(text)))
        except (ValueError, RecursionError):
            if text[0] == "{":
                out.malformed = "The agent response looks like JSON but cannot be parsed."

    in_code = False
    for line in to_lines(text):
        if line.lstrip().startswith(("```", "~~~")):
            in_code = not in_code
            continue
        if in_code:
            continue
        for raw in _SENTENCE_END.split(_MARKUP.sub("", line)):
            sentence = raw.strip()
            if not sentence:
                continue
            admission = _ADMISSION.search(sentence)
            if admission and not _NEGATED.search(sentence[: admission.start()]):
                out.admissions.append(excerpt(sentence))
                continue
            if _HEDGE.search(sentence):
                out.hedges.append(excerpt(sentence))
            if _CLAIM.search(sentence) and len(out.claims) < MAX_CLAIMS:
                out.claims.append(excerpt(sentence, 300))
            if _DONE.search(sentence):
                out.claims_done = True
    return out
