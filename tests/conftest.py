import pytest

from support import BUILT, BUILT_WOFF2, ORIGINAL, ROOT


def pytest_sessionstart(session):
    missing = [str(path.relative_to(ROOT)) for path in (BUILT, BUILT_WOFF2, ORIGINAL) if not path.exists()]
    if missing:
        pytest.exit(f"missing {', '.join(missing)}: run `uv run build.py` first", returncode=1)
