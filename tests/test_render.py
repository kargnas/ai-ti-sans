import html
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageOps

from support import ROOT, parse_marked

CHROME = next(
    (
        str(path)
        for path in (
            Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
            shutil.which("google-chrome"),
            shutil.which("chromium"),
        )
        if path and Path(path).exists()
    ),
    None,
)
PAGE = ROOT / ".cache" / "render-check.html"
SCREENSHOT = ROOT / ".cache" / "render-check.png"
FONT_SIZE = 32
ROW_HEIGHT = 64
WIDTH = 1200
SCALE = 2
TOLERANCE = 1 * SCALE

ROWS = [
    (False, "오늘은 날씨가 맑아서 산책을 다녀왔습니다."),
    (False, "피해자와 해당신청서, 오른쪽입니다. Version 2.0, 12월?"),
    (False, "그 [흐름 안에서] [가능한 범위 안에서] 진행[하고자 합니다]."),
    (False, "[자],[ 그럼] 어디로 가십[니까]?"),
    (False, "속도[뿐만 아니라] [당신]의 [중대한 전환점]"),
    (False, "범위를 넓혔습니다. 아마 될 겁니다."),
    (True, "범위를 [넓혔]습니다. [아마] 될 겁니다."),
]


def runs(underlined: set[int]) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    for index in sorted(underlined):
        if spans and spans[-1][1] == index:
            spans[-1] = (spans[-1][0], index + 1)
        else:
            spans.append((index, index + 1))
    return spans


def write_page(rows: list[tuple[bool, str, list[tuple[int, int]]]]) -> None:
    divs = []
    for number, (ss01, text, spans) in enumerate(rows):
        for offset, family in enumerate(("Built", "Original")):
            top = (2 * number + offset) * ROW_HEIGHT
            classes = family + (" ss01" if ss01 else "")
            data = html.escape(json.dumps(spans))
            divs.append(f'<div class="{classes}" style="top: {top}px" data-runs="{data}">{html.escape(text)}</div>')
    PAGE.write_text(
        f"""<!doctype html>
<meta charset="utf-8">
<style>
@font-face {{ font-family: Built; src: url("../fonts/AITiSans-Regular.woff2") format("woff2"); }}
@font-face {{ font-family: Original; src: url("NotoSansKR-400.ttf") format("truetype"); }}
body {{ margin: 0; background: #fff; color: #000; }}
div {{ position: absolute; left: 16px; height: {ROW_HEIGHT}px; font-size: {FONT_SIZE}px; line-height: normal; white-space: nowrap; }}
.Built {{ font-family: Built; }}
.Original {{ font-family: Original; }}
.ss01 {{ font-feature-settings: "ss01"; }}
pre {{ position: absolute; top: {2 * len(rows) * ROW_HEIGHT + 200}px; }}
</style>
{chr(10).join(divs)}
<pre id="out"></pre>
<script>
document.fonts.ready.then(() => {{
  const rows = [...document.querySelectorAll("div.Built")].map(row => JSON.parse(row.dataset.runs).map(([start, end]) => {{
    const range = document.createRange();
    range.setStart(row.firstChild, start);
    range.setEnd(row.firstChild, end);
    const rect = range.getBoundingClientRect();
    return [rect.left, rect.right];
  }}));
  const fonts = [...document.fonts].map(font => font.family + ":" + font.status);
  document.getElementById("out").textContent = JSON.stringify({{ rows, fonts }});
}});
</script>
""",
        encoding="utf-8",
    )


def chrome(profile: Path, height: int, mode: str) -> str:
    return subprocess.run(
        [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={profile}",
            f"--force-device-scale-factor={SCALE}",
            f"--window-size={WIDTH},{height}",
            "--virtual-time-budget=5000",
            mode,
            PAGE.as_uri(),
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    ).stdout


@pytest.mark.skipif(CHROME is None, reason="Google Chrome or Chromium is not installed")
def test_chrome_draws_underlines_only_under_expected_phrases(tmp_path):
    rows = [(ss01, text, runs(underlined)) for ss01, (text, underlined) in ((s, parse_marked(m)) for s, m in ROWS)]
    write_page(rows)
    height = 2 * len(rows) * ROW_HEIGHT

    dom = chrome(tmp_path / "dom-profile", height, "--dump-dom")
    report = json.loads(html.unescape(re.search(r'<pre id="out">(.*?)</pre>', dom, re.S).group(1)))
    assert sorted(report["fonts"]) == ["Built:loaded", "Original:loaded"]

    chrome(tmp_path / "screenshot-profile", height, f"--screenshot={SCREENSHOT}")
    screenshot = Image.open(SCREENSHOT).convert("RGB")
    row_pixels = ROW_HEIGHT * SCALE

    for number, ((_, text, spans), rects) in enumerate(zip(rows, report["rows"])):
        top = 2 * number * row_pixels
        built = screenshot.crop((0, top, screenshot.width, top + row_pixels))
        original = screenshot.crop((0, top + row_pixels, screenshot.width, top + 2 * row_pixels))
        difference = ImageChops.difference(built, original)
        if not spans:
            assert difference.getbbox() is None, f"{text!r} renders differently from the original"
            continue
        outside = difference.copy()
        for left, right in ((round(left * SCALE), round(right * SCALE)) for left, right in rects):
            window = (left - TOLERANCE, 0, right + TOLERANCE + 1, row_pixels)
            changed = difference.crop(window).getbbox()
            assert changed, f"{text!r}: nothing drawn under {left}..{right}"
            first_x, first_y, end_x, _ = (changed[0] + window[0], changed[1], changed[2] + window[0], changed[3])
            assert first_x <= left + TOLERANCE and end_x - 1 >= right - TOLERANCE, f"{text!r}: underline does not span {left}..{right}"
            ink_bottom = ImageOps.invert(original.crop((left, 0, right, row_pixels)).convert("L")).getbbox()[3]
            assert first_y >= ink_bottom, f"{text!r}: underline reaches into the text above it"
            outside.paste((0, 0, 0), window)
        assert outside.getbbox() is None, f"{text!r}: pixels change outside the expected phrases at {outside.getbbox()}"
