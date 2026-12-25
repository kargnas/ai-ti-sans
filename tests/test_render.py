import html
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageOps

from support import EDITIONS, FAMILIES, RED_EDITION, ROOT, parse_marked, red_pixels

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
FONT_SIZE = 32
ROW_HEIGHT = 64
WIDTH = 1200
SCALE = 2
TOLERANCE = 1 * SCALE

ROWS = [
    (False, "오늘은 날씨가 맑아서 산책을 다녀왔습니다."),
    (False, "피해자와 해당신청서, 오른쪽입니다. Version 2.0, 12월?"),
    (False, "그 [흐름 안에서] [가능한 범위 안에서] 진행[하고자 합니다]."),
    (False, "[자],[ 그럼] 시험은 끝났다[ ]—[ ]정상이다."),
    (False, "속도[가 아니라], 안정성[이 중요합니다]. [중대한 전환점]"),
    (False, "“조회수”[보다] “저장 수”를 [말씀해 주세]요."),
    (False, "검색·구매, A·V, 1·2"),
    (True, "온[·]오프라인 A·V 서울 · 부산"),
    (True, "검색[·]구매의 [핵심은] [풍요]로운 [층위]다."),
]
FALLBACKS_THAT_LOOK_DIFFERENT = ("serif", "monospace")
MIXED_SCRIPT_ROWS = [
    ("", "當身당신漢字 흐름 안에서 韓國 100% → ①②③ ★ ℃ ㎡ 「인용」 《책》"),
    ("", "これは日本語、カタカナと漢字。「引用」ァ ヴ 令和、결론적으로時代 속도가 아니라，"),
    ("font-feature-settings: 'ss01'", "範圍를 넓혔습니다. 아마漢字 될 겁니다。 해자와 垓子 ㈜ ㉠ ♥"),
    ("font-weight: bold", "當身당신漢字 흐름 안에서 韓國 アイウ → ①②③ 「인용」"),
]


def runs(underlined: set[int]) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    for index in sorted(underlined):
        if spans and spans[-1][1] == index:
            spans[-1] = (spans[-1][0], index + 1)
        else:
            spans.append((index, index + 1))
    return spans


def ink_box(image: Image.Image) -> tuple[int, int, int, int] | None:
    return image.convert("L").point(lambda luma: 255 * (luma < 128)).getbbox()


def same_box(one: tuple | None, other: tuple | None) -> bool:
    return bool(one and other) and all(abs(a - b) <= TOLERANCE for a, b in zip(one, other))


def write_page(page: Path, edition: str, rows: list[tuple[bool, str, list[tuple[int, int]]]]) -> None:
    divs = []
    for number, (ss01, text, spans) in enumerate(rows):
        for offset, source in enumerate(("Built", "Original")):
            top = (2 * number + offset) * ROW_HEIGHT
            classes = source + (" ss01" if ss01 else "")
            data = html.escape(json.dumps(spans))
            divs.append(f'<div class="{classes}" style="top: {top}px" data-runs="{data}">{html.escape(text)}</div>')
    page.write_text(
        f"""<!doctype html>
<meta charset="utf-8">
<link rel="stylesheet" href="../webfont/ai-ti-sans.css">
<style>
@font-face {{ font-family: Original; src: url("NotoSansKR-400.ttf") format("truetype"); }}
body {{ margin: 0; background: #fff; color: #000; }}
div {{ position: absolute; left: 16px; height: {ROW_HEIGHT}px; font-size: {FONT_SIZE}px; line-height: normal; white-space: nowrap; }}
.Built {{ font-family: "{FAMILIES[edition]}"; }}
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
  const fonts = [...document.fonts].filter(font => font.status !== "unloaded").map(font => font.family.replaceAll('"', "") + ":" + font.status);
  document.getElementById("out").textContent = JSON.stringify({{ rows, fonts }});
}});
</script>
""",
        encoding="utf-8",
    )


def write_weights_page(page: Path, edition: str, text: str) -> None:
    rows = [
        f'<div style="top: {number * ROW_HEIGHT}px; font-weight: {weight}; font-feature-settings: {features}">{html.escape(text)}</div>'
        for number, (weight, features) in enumerate((w, f) for w in ("normal", "bold") for f in ("normal", "'ss01'"))
    ]
    page.write_text(
        f"""<!doctype html>
<meta charset="utf-8">
<link rel="stylesheet" href="../webfont/ai-ti-sans.css">
<style>
body {{ margin: 0; background: #fff; color: #000; }}
div {{ position: absolute; left: 16px; height: {ROW_HEIGHT}px; font: {FONT_SIZE}px "{FAMILIES[edition]}"; line-height: normal; white-space: nowrap; }}
</style>
{chr(10).join(rows)}
""",
        encoding="utf-8",
    )


def write_mixed_scripts_page(page: Path, rows: list[tuple[str, str, str]]) -> None:
    divs = []
    for number, (edition, style, text) in enumerate(rows):
        for offset, (family, fallback) in enumerate(zip((FAMILIES[edition], edition), FALLBACKS_THAT_LOOK_DIFFERENT)):
            top = (2 * number + offset) * ROW_HEIGHT
            divs.append(f"<div style=\"top: {top}px; font-family: '{family}', {fallback}; {style}\">{html.escape(text)}</div>")
    ttf_faces = "".join(
        f'@font-face {{ font-family: "{edition}"; src: url("../fonts/{edition}.ttf") format("truetype"); }}\n' for edition in EDITIONS
    )
    page.write_text(
        f"""<!doctype html>
<meta charset="utf-8">
<link rel="stylesheet" href="../webfont/ai-ti-sans.css">
<style>
{ttf_faces}body {{ margin: 0; background: #fff; color: #000; }}
div {{ position: absolute; left: 16px; height: {ROW_HEIGHT}px; font-size: {FONT_SIZE}px; line-height: normal; white-space: nowrap; }}
</style>
{chr(10).join(divs)}
""",
        encoding="utf-8",
    )


def chrome(page: Path, profile: Path, height: int, mode: str) -> str:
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
            page.as_uri(),
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    ).stdout


@pytest.mark.skipif(CHROME is None, reason="Google Chrome or Chromium is not installed")
def test_chrome_draws_underlines_only_under_expected_phrases(edition, tmp_path):
    rows = [(ss01, text, runs(underlined)) for ss01, (text, underlined) in ((s, parse_marked(m)) for s, m in ROWS)]
    page = ROOT / ".cache" / f"render-check-{edition}.html"
    screenshot_path = page.with_suffix(".png")
    write_page(page, edition, rows)
    height = 2 * len(rows) * ROW_HEIGHT

    dom = chrome(page, tmp_path / "dom-profile", height, "--dump-dom")
    report = json.loads(html.unescape(re.search(r'<pre id="out">(.*?)</pre>', dom, re.S).group(1)))
    assert sorted(report["fonts"]) == [f"{FAMILIES[edition]}:loaded", "Original:loaded"]

    chrome(page, tmp_path / "screenshot-profile", height, f"--screenshot={screenshot_path}")
    screenshot = Image.open(screenshot_path).convert("RGB")
    row_pixels = ROW_HEIGHT * SCALE

    for number, ((_, text, spans), rects) in enumerate(zip(rows, report["rows"])):
        top = 2 * number * row_pixels
        built = screenshot.crop((0, top, screenshot.width, top + row_pixels))
        original = screenshot.crop((0, top + row_pixels, screenshot.width, top + 2 * row_pixels))
        red_ink = red_pixels(built)
        if edition == RED_EDITION:
            underline = red_ink
        else:
            assert red_ink.getbbox() is None, f"{text!r}: the underline is not in the text color"
            underline = ImageChops.difference(built, original)
        if not spans:
            assert underline.getbbox() is None, f"{text!r} has an underline or renders differently from the original"
            assert same_box(ink_box(built), ink_box(original)), f"{text!r}: the text is not where the original has it"
            continue
        outside = underline.copy()
        for left, right in ((round(left * SCALE), round(right * SCALE)) for left, right in rects):
            window = (left - TOLERANCE, 0, right + TOLERANCE + 1, row_pixels)
            changed = underline.crop(window).getbbox()
            assert changed, f"{text!r}: nothing drawn under {left}..{right}"
            first_x, first_y, end_x, _ = (changed[0] + window[0], changed[1], changed[2] + window[0], changed[3])
            assert first_x <= left + TOLERANCE and end_x - 1 >= right - TOLERANCE, f"{text!r}: underline does not span {left}..{right}"
            letters = ImageOps.invert(original.crop((left, 0, right, row_pixels)).convert("L")).getbbox()
            if letters:
                assert first_y >= letters[3], f"{text!r}: underline reaches into the text above it"
                above = (left, 0, right, first_y)
                assert same_box(ink_box(built.crop(above)), ink_box(original.crop(above))), f"{text!r}: text is missing above the underline"
            outside.paste(0, window)
        assert outside.getbbox() is None, f"{text!r}: pixels change outside the expected phrases at {outside.getbbox()}"


@pytest.mark.skipif(CHROME is None, reason="Google Chrome or Chromium is not installed")
def test_chrome_draws_letters_the_same_with_or_without_an_underline(edition, tmp_path):
    page = ROOT / ".cache" / f"weights-check-{edition}.html"
    screenshot_path = page.with_suffix(".png")
    write_weights_page(page, edition, "검색·구매의 핵심은 풍요로운 층위다.")
    chrome(page, tmp_path / "profile", 4 * ROW_HEIGHT, f"--screenshot={screenshot_path}")
    screenshot = Image.open(screenshot_path).convert("RGB")
    row_pixels = ROW_HEIGHT * SCALE
    plain, underlined, bold, bold_underlined = (
        screenshot.crop((0, number * row_pixels, screenshot.width, (number + 1) * row_pixels)) for number in range(4)
    )

    assert ImageChops.difference(plain, bold).getbbox(), "bold text is drawn like regular text"
    for weight, without, with_underline in (("regular", plain, underlined), ("bold", bold, bold_underlined)):
        assert ImageChops.difference(without, with_underline).getbbox(), f"{weight}: no underline is drawn with ss01"
        _, top, _, bottom = ink_box(without)
        letters = (0, top, screenshot.width, bottom)
        changed = ImageChops.difference(without.crop(letters), with_underline.crop(letters)).getbbox()
        assert changed is None, f"{weight}: the underline changes how the letters above it are drawn, at {changed}"


@pytest.mark.skipif(CHROME is None, reason="Google Chrome or Chromium is not installed")
def test_chrome_draws_mixed_scripts_from_the_slices_like_from_the_ttf(tmp_path):
    rows = [(edition, style, text) for edition in EDITIONS for style, text in MIXED_SCRIPT_ROWS]
    page = ROOT / ".cache" / "mixed-scripts-check.html"
    screenshot_path = page.with_suffix(".png")
    write_mixed_scripts_page(page, rows)
    chrome(page, tmp_path / "profile", 2 * len(rows) * ROW_HEIGHT, f"--screenshot={screenshot_path}")
    screenshot = Image.open(screenshot_path).convert("RGB")
    row_pixels = ROW_HEIGHT * SCALE

    different = []
    for number, (edition, style, text) in enumerate(rows):
        top = 2 * number * row_pixels
        from_slices = screenshot.crop((0, top, screenshot.width, top + row_pixels))
        from_ttf = screenshot.crop((0, top + row_pixels, screenshot.width, top + 2 * row_pixels))
        changed = ImageChops.difference(from_slices, from_ttf).getbbox()
        if changed:
            different.append(f"{edition} {style or 'plain'} {text!r} at {changed}")
    assert not different, "\n".join(different)
