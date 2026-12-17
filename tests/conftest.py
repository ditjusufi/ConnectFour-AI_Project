"""Shared test helpers, and the test log tests/test_log.csv that is written after every run.

Every test compares values with the `check` fixture: check(actual, expected) records both
values and then asserts that they are equal. After each test one row is written to the log:
test_id, area (from the file name test_<area>.py), description (the test's docstring),
expected, actual, status (PASS / FAIL / SKIP) and date. A test that fails or crashes is
logged as FAIL with the real value or the error message, never hidden.
"""

import csv
from datetime import date
from pathlib import Path

import pytest

LOG_PATH = Path(__file__).parent / "test_log.csv"
COLUMNS = ["test_id", "area", "description", "expected", "actual", "status", "date"]
STATUS = {"passed": "PASS", "failed": "FAIL", "skipped": "SKIP"}
LOG_ROWS = []


class Check:
    """Records every expected and actual value of one test."""

    def __init__(self):
        self.expected, self.actual = [], []

    def __call__(self, actual, expected):
        self.expected.append(expected)
        self.actual.append(actual)
        assert actual == expected

    def last_failed(self):
        """True if the last check is the one that failed (its values are already in the log)."""
        return bool(self.actual) and self.actual[-1] != self.expected[-1]


@pytest.fixture
def check(request):
    checker = Check()
    request.node.checker = checker
    return checker


def area_of(item):
    return Path(str(item.fspath)).stem.removeprefix("test_")


def pytest_collection_modifyitems(items):
    for item in items:
        item.add_marker(getattr(pytest.mark, area_of(item)))


def text(values):
    return " | ".join(str(v) for v in values)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    finished = report.when == "call" or (report.when == "setup" and not report.passed)
    if finished:
        checker = getattr(item, "checker", None)
        expected = text(checker.expected) if checker else ""
        actual = text(checker.actual) if checker else ""
        if report.skipped:
            actual = f"skipped: {report.longrepr[2] if isinstance(report.longrepr, tuple) else report.longrepr}"
        elif report.failed and not (checker and checker.last_failed()):
            crash = getattr(report.longrepr, "reprcrash", None)
            error = crash.message.splitlines()[0] if crash else str(report.longrepr).splitlines()[-1]
            actual = f"{actual} | ERROR: {error}" if actual else f"ERROR: {error}"
        doc = item.function.__doc__ if hasattr(item, "function") else None
        LOG_ROWS.append({"test_id": item.nodeid.removeprefix("tests/"), "area": area_of(item),
                         "description": " ".join((doc or "").split()) or item.name,
                         "expected": expected, "actual": actual,
                         "status": STATUS[report.outcome], "date": date.today().isoformat()})
    return report


def pytest_sessionfinish(session):
    if not LOG_ROWS:
        return
    with open(LOG_PATH, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(LOG_ROWS)
