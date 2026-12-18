"""Works out what each piece of evidence proves, disproves or leaves open."""

import re
from dataclasses import dataclass, field

from .test_output import parse_test_output
from .text import contains_secret, excerpt, keywords, to_lines
from .types import Category, EvidenceInput, EvidenceKind, EvidenceSummary

_DOC_NAME = re.compile(r"(?i)(?:\.(?:md|markdown|rst|adoc|txt)$|(?:^|/)(?:readme|changelog|license)\b)")
_TEST_NAME = re.compile(
    r"(?i)(?:^|/)(?:tests?|__tests__|specs?)/|[._-](?:test|spec)s?\.\w+$|(?:^|/)test_[^/]+$"
)
_STUB = re.compile(
    r"(?i)\bNotImplementedError\b|\b(?:unimplemented|todo)!\(|\b(?:throw|raise|panic)\b.{0,80}\bnot (?:yet )?implemented\b"
)
_TODO = re.compile(r"\b(?:TODO|FIXME|XXX)\b")
_CONFLICT = re.compile(r"^(?:<{7} |>{7} )")
_SKIPPED_TEST = re.compile(
    r"\b(?:it|test|describe)\.(?:skip|only|todo)\b|\bx(?:it|describe)\(|@(?:pytest\.mark|unittest)\.skip|\bt\.Skip\("
)
_HTTP_STATUS = re.compile(
    r"(?i)(?:\bHTTP/[\d.]+\s+|\bstatus(?:[_ ]?code)?[\"']?\s{0,3}[:=]?\s{0,3})([1-5]\d\d)\b"
)
_MIGRATED = re.compile(
    r"(?i)running upgrade .{0,80}->|\bapplying [\w.]+\.{3} ?ok\b|\bmigrations? (?:applied|completed|complete|succeeded)\b"
    r"|\bsuccessfully applied \d+ migrations?\b|\b\d+ migrations? (?:applied|completed)\b"
)
_MIGRATION_FAILED = re.compile(r"(?i)\bmigrations?\b.{0,60}\b(?:failed|error)\b|\bcan't locate revision\b")
_PUSHED = re.compile(r"(?:[0-9a-f]{7,40}\.\.[0-9a-f]{7,40}|\[new branch\])\s+\S+\s+->\s+\S+")
_PUSH_REJECTED = re.compile(r"!\s+\[(?:remote )?rejected\]|\berror: failed to push\b")
_GITHUB_COMMIT = re.compile(r"^https://github\.com/[\w.-]+/[\w.-]+/commit/[0-9a-f]{7,40}/?$")


@dataclass
class Finding:
    """One piece of evidence after analysis."""

    source: EvidenceInput
    strong: set[Category] = field(default_factory=set)
    weak: set[Category] = field(default_factory=set)
    against: set[Category] = field(default_factory=set)
    observed: bool = False
    detail: str = ""
    problems: list[str] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    words: frozenset[str] = frozenset()

    @property
    def id(self) -> str:
        return self.source.id

    def summary(self) -> EvidenceSummary:
        return EvidenceSummary(
            id=self.source.id,
            kind=self.source.kind,
            name=excerpt(self.source.name),
            supports=sorted((self.strong | self.weak) - self.against),
            contradicts=sorted(self.against),
            observed=self.observed,
            detail=self.detail,
            problems=self.problems,
        )


def analyze_evidence(item: EvidenceInput) -> Finding:
    finding = Finding(source=item, words=keywords(f"{item.name}\n{item.content}"))
    if item.kind is EvidenceKind.IMAGE:
        finding.detail = "Image attached. A person has to look at it."
        return finding
    if item.kind is EvidenceKind.URL:
        _url(finding)
        return finding
    if not item.content.strip():
        finding.detail = "The file is empty."
        finding.problems.append("Empty evidence proves nothing.")
        return finding
    if contains_secret(item.content):
        finding.problems.append("Contains a value that looks like a credential. Rotate it.")

    if item.kind in (EvidenceKind.TEST_RESULTS, EvidenceKind.LOG):
        _output(finding)
    elif item.kind is EvidenceKind.HTTP_CHECK:
        _http(finding)
    elif item.kind is EvidenceKind.COMMIT:
        _commit(finding)
    elif item.kind is EvidenceKind.DIFF:
        _diff(finding)
    elif item.kind is EvidenceKind.DOCUMENT:
        _document(finding, item.content)
    else:
        _source(finding)
    return finding


def _url(finding: Finding) -> None:
    item = finding.source
    is_commit = bool(item.url and _GITHUB_COMMIT.match(item.url))
    proves = {Category.PUSH} if is_commit else {Category.DEPLOY, Category.API}
    if item.probe is None:
        finding.weak |= proves
        finding.detail = "URL submitted but not opened by this server."
        return
    finding.observed = True
    finding.detail = item.probe.detail
    if item.probe.ok:
        finding.strong |= proves
    elif item.probe.status_code is not None:
        finding.against |= proves
        finding.problems.append(item.probe.detail)
    else:
        # Not being able to connect is not proof that the site is down for everyone.
        finding.problems.append(item.probe.detail)


def _output(finding: Finding) -> None:
    content = finding.source.content
    result = parse_test_output(content)
    finding.failures = result.failures
    parts: list[str] = []
    if result.recognized:
        parts.append(f"{result.passed} passed, {result.failed} failed, {result.skipped} skipped")
        if result.failed:
            finding.against.add(Category.TESTS)
            finding.problems.append(f"Failing tests: {result.failed}")
        elif result.passed:
            finding.strong.add(Category.TESTS)
        else:
            finding.problems.append("No tests ran.")
        if result.skipped:
            finding.problems.append(f"Skipped tests: {result.skipped}")
    elif finding.source.kind is EvidenceKind.TEST_RESULTS:
        finding.problems.append("No test summary that this tool can read.")
    if _MIGRATION_FAILED.search(content[:200_000]):
        finding.against.add(Category.MIGRATION)
        finding.problems.append("A migration failed.")
    elif any(_MIGRATED.search(line) for line in to_lines(content)):
        finding.strong.add(Category.MIGRATION)
        parts.append("migration ran")
    if result.errors:
        finding.problems.extend(f"Error in output: {line}" for line in result.errors[:5])
    finding.detail = "; ".join(parts) or "Log without a recognised result."


def _http(finding: Finding) -> None:
    codes = [int(code) for code in _HTTP_STATUS.findall(finding.source.content[:200_000])]
    if not codes:
        finding.detail = "No HTTP status found."
        finding.problems.append("No HTTP status that this tool can read.")
        return
    finding.detail = "HTTP status " + ", ".join(str(code) for code in codes[:5])
    if any(code >= 500 for code in codes):
        finding.against.add(Category.API)
        finding.problems.append("The request returned a server error.")
    elif any(200 <= code < 300 for code in codes):
        finding.strong.add(Category.API)
    else:
        finding.problems.append("No successful response.")


def _commit(finding: Finding) -> None:
    content = finding.source.content
    if _PUSH_REJECTED.search(content):
        finding.against.add(Category.PUSH)
        finding.detail = "The push was rejected."
        finding.problems.append("The push was rejected.")
    elif _PUSHED.search(content):
        finding.weak.add(Category.PUSH)
        finding.detail = "Push output submitted. Add the commit URL so this server can confirm it."
    else:
        finding.detail = "No push result found."
        finding.problems.append("This does not show a push to a remote.")


def _document(finding: Finding, content: str) -> None:
    words = len(content.split())
    if words >= 20:
        finding.strong.add(Category.DOCS)
    else:
        finding.weak.add(Category.DOCS)
        finding.problems.append("The document is very short.")
    finding.detail = f"Document with {words} words."


def _code_problems(lines: list[str], *, is_test: bool) -> tuple[list[str], bool]:
    problems: list[str] = []
    stub = any(_STUB.search(line) for line in lines)
    if stub:
        problems.append("Contains code that says it is not implemented.")
    if any(_CONFLICT.match(line) for line in lines):
        problems.append("Contains merge conflict markers.")
        stub = True
    if any(_TODO.search(line) for line in lines):
        problems.append("Contains TODO or FIXME notes.")
    if is_test and any(_SKIPPED_TEST.search(line) for line in lines):
        problems.append("Contains skipped or restricted tests.")
    return problems, stub


def _source(finding: Finding) -> None:
    item = finding.source
    if _DOC_NAME.search(item.name):
        _document(finding, item.content)
        return
    lines = [line for line in to_lines(item.content) if line.strip()]
    problems, stub = _code_problems(lines, is_test=bool(_TEST_NAME.search(item.name)))
    finding.problems.extend(problems)
    (finding.weak if stub else finding.strong).add(Category.CODE)
    finding.detail = f"Source file with {len(lines)} non-blank lines."


def _diff(finding: Finding) -> None:
    paths: list[str] = []
    added: list[str] = []
    for line in to_lines(finding.source.content):
        if line.startswith("+++ "):
            path = line[4:].split("\t")[0].removeprefix("b/")
            if path != "/dev/null":
                paths.append(path)
        elif line.startswith("+"):
            added.append(line[1:])
    if not paths:
        finding.detail = "Not a unified diff."
        finding.problems.append("No changed files found. Attach the output of git diff.")
        finding.words = frozenset()
        return
    # Only added lines count: removed and context lines do not show new work.
    finding.words = keywords("\n".join([*paths, *added]))
    problems, stub = _code_problems(added, is_test=any(_TEST_NAME.search(path) for path in paths))
    finding.problems.extend(problems)
    if any(_DOC_NAME.search(path) for path in paths):
        finding.strong.add(Category.DOCS)
    if any(not _DOC_NAME.search(path) for path in paths) and added:
        (finding.weak if stub else finding.strong).add(Category.CODE)
    finding.detail = f"Files changed: {len(paths)}. Lines added: {len(added)}."
