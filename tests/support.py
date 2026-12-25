import io
import itertools
import re
import sys
import tomllib
from functools import cache
from pathlib import Path

import pytest
import uharfbuzz as hb
from fontTools.subset import parse_unicodes
from fontTools.ttLib import woff2
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
TEXT_COLOR_EDITION = "AITiSans-Regular"
RED_EDITION = "AITiSansRed-Regular"
FAMILIES = {TEXT_COLOR_EDITION: "AI Ti Sans", RED_EDITION: "AI Ti Sans Red"}
EDITIONS = tuple(FAMILIES)
ORIGINAL = ROOT / ".cache" / "NotoSansKR-400.ttf"
WEBFONT_CSS = ROOT / "webfont" / "ai-ti-sans.css"
LEXICON = tomllib.loads((ROOT / "lexicon.toml").read_text(encoding="utf-8"))

HANGUL = "가-힣"
NOT_CJK = "\\x00-\\u2e7f\\u3000"


def font_file(edition: str) -> Path:
    return ROOT / "fonts" / f"{edition}.ttf"


@cache
def webfont_slices(edition: str) -> dict[Path, frozenset[int]]:
    slices = {}
    for rule in re.findall(r"@font-face\s*{(.*?)}", WEBFONT_CSS.read_text(encoding="utf-8"), re.S):
        family, url, unicode_range = (
            re.search(pattern, rule).group(1)
            for pattern in (r'font-family:\s*"([^"]+)"', r'url\("([^"]+)"\)', r"unicode-range:([^;]+)")
        )
        if family == FAMILIES[edition]:
            slices[WEBFONT_CSS.parent / url] = frozenset(parse_unicodes(unicode_range))
    return slices


def red_pixels(image: Image.Image) -> Image.Image:
    red, green, blue = image.split()
    return ImageChops.subtract(red, ImageChops.lighter(green, blue)).point(lambda delta: 255 * (delta > 64))


def is_underlinable(char: str) -> bool:
    return char in " ·" or "가" <= char <= "힣"


def parse_marked(marked: str) -> tuple[str, set[int]]:
    text, underlined, inside = [], set(), False
    for char in marked:
        if char in "[]":
            inside = char == "["
            continue
        if inside:
            underlined.add(len(text))
        text.append(char)
    return "".join(text), underlined


def mark(text: str, underlined: set[int]) -> str:
    return "".join(f"[{char}]" if index in underlined else char for index, char in enumerate(text)).replace("][", "")


def phrase_tokens(phrase: str) -> list[str]:
    return re.findall(r"\[[^\]]+\]|.", phrase)


def spellings(phrase: str) -> list[str]:
    alternatives = (token[1:-1] if token.startswith("[") else token for token in phrase_tokens(phrase))
    return ["".join(chars) for chars in itertools.product(*alternatives)]


CARRIERS = ("우리는 {} 그리고", "가{} 그리고", "가{}나", "{}다 보고", "{}를 보고", "{}")
LEXICON_TEXTS = [
    carrier.format(spelling) for entry in LEXICON["entries"] for spelling in spellings(entry["phrase"]) for carrier in CARRIERS
]


def oracle(text: str, ss01: bool) -> set[int]:
    particles = re.escape(LEXICON["particles"])
    left_conditions = {"any": "", "word-start": f"(?<![{HANGUL}])", "cjk": f"(?<![{NOT_CJK}])"}
    right_conditions = {"any": "", "cjk": f"(?![{NOT_CJK}])", "word-end": f"(?![{HANGUL}])", "particle": f"(?:(?![{HANGUL}])|(?=[{particles}]))"}
    hits = set()
    for entry in LEXICON["entries"]:
        if entry.get("conditional", False) and not ss01:
            continue
        body = "".join(
            f"[{re.escape(token[1:-1])}]" if token.startswith("[") else re.escape(token)
            for token in phrase_tokens(entry["phrase"])
        )
        left = left_conditions[entry.get("left", "any")]
        for match in re.finditer(left + body + right_conditions[entry.get("right", "any")], text):
            hits.update(i for i in range(match.start(), match.end()) if is_underlinable(text[i]))
    return hits


@cache
def harfbuzz_font(path: Path) -> hb.Font:
    if path.suffix == ".woff2":
        sfnt = io.BytesIO()
        woff2.decompress(path, sfnt)
        return hb.Font(hb.Face(sfnt.getvalue()))
    return hb.Font(hb.Face(hb.Blob.from_file_path(path)))


@cache
def original_glyph_count() -> int:
    return harfbuzz_font(ORIGINAL).face.glyph_count


def harfbuzz_shape(path: Path, text: str, features: dict, language: str | None = None, direction: str = "ltr"):
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    buffer.direction = direction
    if language:
        buffer.language = language
    hb.shape(harfbuzz_font(path), buffer, features)
    return [
        (info.codepoint, info.cluster, pos.x_advance, pos.y_advance, pos.x_offset, pos.y_offset)
        for info, pos in zip(buffer.glyph_infos, buffer.glyph_positions)
    ]


@cache
def coretext_font(path: Path, ss01: bool):
    import CoreText
    import Foundation

    url = Foundation.NSURL.fileURLWithPath_(str(path))
    descriptor = CoreText.CTFontManagerCreateFontDescriptorsFromURL(url)[0]
    if ss01:
        descriptor = CoreText.CTFontDescriptorCreateCopyWithAttributes(
            descriptor,
            {
                CoreText.kCTFontFeatureSettingsAttribute: [
                    {CoreText.kCTFontOpenTypeFeatureTag: "ss01", CoreText.kCTFontOpenTypeFeatureValue: 1}
                ]
            },
        )
    return CoreText.CTFontCreateWithFontDescriptor(descriptor, 1000.0, None)


def coretext_shape(path: Path, text: str, ss01: bool, language: str | None = None):
    import CoreText
    import Foundation

    attributes = {CoreText.kCTFontAttributeName: coretext_font(path, ss01)}
    if language:
        attributes[CoreText.kCTLanguageAttributeName] = language
    string = Foundation.NSAttributedString.alloc().initWithString_attributes_(text, attributes)
    glyphs = []
    for run in CoreText.CTLineGetGlyphRuns(CoreText.CTLineCreateWithAttributedString(string)):
        count = CoreText.CTRunGetGlyphCount(run)
        everything = (0, count)
        glyphs += zip(
            CoreText.CTRunGetGlyphs(run, everything, None),
            CoreText.CTRunGetStringIndices(run, everything, None),
            ((round(p.x, 3), round(p.y, 3)) for p in CoreText.CTRunGetPositions(run, everything, None)),
            (round(a.width, 3) for a in CoreText.CTRunGetAdvances(run, everything, None)),
        )
    return glyphs


def harfbuzz_underlined(edition: str, text: str, ss01: bool, language: str | None) -> set[int]:
    shaped = harfbuzz_shape(font_file(edition), text, {"ss01": ss01}, language)
    return {cluster for glyph, cluster, *_ in shaped if glyph >= original_glyph_count()}


def coretext_underlined(edition: str, text: str, ss01: bool, language: str | None) -> set[int]:
    shaped = coretext_shape(font_file(edition), text, ss01, language)
    return {index for glyph, index, *_ in shaped if glyph >= original_glyph_count()}


macos_only = pytest.mark.skipif(sys.platform != "darwin", reason="CoreText exists only on macOS")

SHAPERS = [
    pytest.param(harfbuzz_underlined, None, id="harfbuzz"),
    pytest.param(harfbuzz_underlined, "ko", id="harfbuzz-ko"),
    pytest.param(coretext_underlined, None, id="coretext", marks=macos_only),
    pytest.param(coretext_underlined, "ko", id="coretext-ko", marks=macos_only),
]
