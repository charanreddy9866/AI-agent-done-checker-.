"""Reads the output of common test runners: pytest, unittest, Jest, Vitest, Mocha, Node, Go and Cargo."""

import re
from dataclasses import dataclass, field

from .text import excerpt, to_lines

_COUNT = re.compile(
    r"(\d{1,9}) (failed|failing|failures?|errors?|passed|passing|skipped|pending|ignored|todo|xfailed|xpassed)\b"
)
_FAILED = {"failed", "failing", "failure", "failures", "error", "errors"}
_PASSED = {"passed", "passing", "xpassed"}
_SUMMARY = (
    re.compile(r"^Tests:?\s+\d"),
    re.compile(r"^=+ .*\d+ \w+.* in [\d.]+s"),
    re.compile(r"^\d+ (?:failed|passed|skipped|errors?)\b.* in [\d.]+s"),
    re.compile(r"^test result: "),
    re.compile(r"^\d+ (?:passing|failing|pending)\b"),
)
_SUITES = re.compile(r"^(?:Test Suites:|Test Files)\s+(\d{1,9}) failed")
_NODE = re.compile(r"^(?:#|ℹ) (pass|fail|cancelled|skipped|todo) (\d{1,9})$")
_UNITTEST_RAN = re.compile(r"^Ran (\d{1,9}) tests? in ")
_UNITTEST_FAILED = re.compile(r"^FAILED \((.*)\)$")
_GO_OK = re.compile(r"^ok\s+\S+\s+(?:[\d.]+s|\(cached\))")
_FAILED_TEST = re.compile(r"^(?:FAILED \S+::|--- FAIL: |✕ |✗ |× |not ok \d+ )")
_NO_TESTS = re.compile(r"(?i)^(?:=*\s*no tests ran\b|no tests found\b)")
_ERRORS = (
    re.compile(r"\berror TS\d{3,5}:"),
    re.compile(r"^npm (?:ERR!|error) "),
    re.compile(r"\bBUILD FAILED\b"),
    re.compile(r"^error(?:\[E\d+\])?: "),
    re.compile(r"^make(?:\[\d+\])?: \*\*\* "),
    re.compile(r"^Traceback \(most recent call last\):"),
    re.compile(r"^panic: "),
    re.compile(r"Segmentation fault"),
    re.compile(r"(?i)\bexit(?:ed with)? (?:code|status)[: ]+[1-9]\d{0,2}\b"),
    re.compile(r"\b(?:FATAL|CRITICAL)\b"),
)


@dataclass
class TestOutput:
    __test__ = False  # Keeps pytest from treating this as a test class.

    passed: int = 0
    failed: int = 0
    skipped: int = 0
    recognized: bool = False
    failures: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def parse_test_output(text: str) -> TestOutput:
    out = TestOutput()
    failed_suites = 0
    go_failed = 0
    for raw in to_lines(text):
        line = raw.strip()
        if not line:
            continue
        if _FAILED_TEST.match(line):
            out.failures.append(excerpt(line))
        if match := _NODE.match(line):
            out.recognized = True
            kind, count = match.group(1), int(match.group(2))
            if kind == "pass":
                out.passed += count
            elif kind in ("fail", "cancelled"):
                out.failed += count
            else:
                out.skipped += count
        elif match := _SUITES.match(line):
            out.recognized = True
            failed_suites += int(match.group(1))
        elif match := _UNITTEST_RAN.match(line):
            out.recognized = True
            out.passed += int(match.group(1))
        elif match := _UNITTEST_FAILED.match(line):
            out.recognized = True
            failed = sum(int(n) for n in re.findall(r"(?:failures|errors)=(\d{1,9})", match.group(1)))
            out.failed += failed
            out.passed = max(0, out.passed - failed)
        elif line.startswith("--- FAIL: "):
            out.recognized = True
            go_failed += 1
        elif line.startswith("FAIL\t"):
            out.recognized = True
            go_failed = max(go_failed, 1)
        elif _GO_OK.match(line):
            out.recognized = True
            out.passed += "[no tests to run]" not in line
        elif _NO_TESTS.match(line):
            out.recognized = True
        elif any(pattern.search(line) for pattern in _SUMMARY):
            for count_text, word in _COUNT.findall(line):
                out.recognized = True
                if word in _FAILED:
                    out.failed += int(count_text)
                elif word in _PASSED:
                    out.passed += int(count_text)
                else:
                    out.skipped += int(count_text)
        elif any(pattern.search(line) for pattern in _ERRORS):
            out.errors.append(excerpt(line))
    out.failed += go_failed
    if out.failed == 0:
        out.failed = failed_suites
    return out
