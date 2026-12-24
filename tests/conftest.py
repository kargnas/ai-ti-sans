import pytest

from support import EDITIONS, ORIGINAL, ROOT, font_file


@pytest.fixture(params=EDITIONS)
def edition(request) -> str:
    return request.param


def pytest_sessionstart(session):
    built = [font_file(edition, extension) for edition in EDITIONS for extension in ("ttf", "woff2")]
    missing = [str(path.relative_to(ROOT)) for path in (*built, ORIGINAL) if not path.exists()]
    if missing:
        pytest.exit(f"missing {', '.join(missing)}: run `uv run build.py` first", returncode=1)
