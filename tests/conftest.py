"""Keep every test away from the real database, whichever file runs first."""

import os
from pathlib import Path
import tempfile

import pytest

TEMPORARY = Path(tempfile.mkdtemp(prefix="speclint-tests-")) / "tests.sqlite3"
os.environ["SPECLINT_DB_PATH"] = str(TEMPORARY)

from backend.app import main, questions, storage  # noqa: E402

REAL = storage.DEFAULT_DB_PATH
storage.DEFAULT_DB_PATH = TEMPORARY  # even a test that clears the variable cannot reach the real file
questions.LOCAL_FILE = TEMPORARY.parent / ".env"  # a test that found a real key would spend real money
for name in questions.SETTINGS:
    os.environ.pop(name, None)


def _state(path: Path):
    return (path.stat().st_size, path.stat().st_mtime_ns) if path.exists() else None


@pytest.fixture(scope="session", autouse=True)
def the_real_database_is_never_touched():
    before = _state(REAL)
    yield
    assert _state(REAL) == before, "A test changed the real database."


@pytest.fixture(autouse=True)
def every_test_is_a_new_visitor():
    main.visits.clear()
    main.budget.clear()
