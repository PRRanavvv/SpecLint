"""Keep every test away from the real database, whichever file runs first."""

import os
from pathlib import Path
import tempfile

os.environ["SPECLINT_DB_PATH"] = str(Path(tempfile.mkdtemp(prefix="speclint-tests-")) / "tests.sqlite3")
