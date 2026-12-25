import pytest

from support import EDITIONS, ORIGINAL, ROOT, WEBFONT_CSS, font_file


@pytest.fixture(params=EDITIONS)
def edition(request) -> str:
    return request.param


def pytest_sessionstart(session):
    needed = (*map(font_file, EDITIONS), WEBFONT_CSS, ORIGINAL)
    missing = [str(path.relative_to(ROOT)) for path in needed if not path.exists()]
    if missing:
        pytest.exit(f"missing {', '.join(missing)}: run `uv run build.py` first", returncode=1)
