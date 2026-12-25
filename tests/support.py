import re
import sys
import tomllib
from functools import cache
from pathlib import Path

import pytest
import uharfbuzz as hb
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
TEXT_COLOR_EDITION = "AITiSans-Regular"
RED_EDITION = "AITiSansRed-Regular"
EDITIONS = (TEXT_COLOR_EDITION, RED_EDITION)
ORIGINAL = ROOT / ".cache" / "NotoSansKR-400.ttf"
LEXICON = tomllib.loads((ROOT / "lexicon.toml").read_text(encoding="utf-8"))

HANGUL = "가-힣"


def font_file(edition: str, extension: str) -> Path:
    return ROOT / "fonts" / f"{edition}.{extension}"


def red_pixels(image: Image.Image) -> Image.Image:
    red, green, blue = image.split()
    return ImageChops.subtract(red, ImageChops.lighter(green, blue)).point(lambda delta: 255 * (delta > 64))


def is_underlinable(char: str) -> bool:
    return char == " " or "가" <= char <= "힣"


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


def oracle(text: str, ss01: bool) -> set[int]:
    particles = re.escape(LEXICON["particles"])
    right_conditions = {"any": "", "word-end": f"(?![{HANGUL}])", "particle": f"(?:(?![{HANGUL}])|(?=[{particles}]))"}
    hits = set()
    for entry in LEXICON["entries"]:
        if entry.get("conditional", False) and not ss01:
            continue
        body = "".join(
            f"[{re.escape(token[1:-1])}]" if token.startswith("[") else re.escape(token)
            for token in re.findall(r"\[[^\]]+\]|.", entry["phrase"])
        )
        left = f"(?<![{HANGUL}])" if entry.get("left") == "word-start" else ""
        for match in re.finditer(left + body + right_conditions[entry.get("right", "any")], text):
            hits.update(i for i in range(match.start(), match.end()) if is_underlinable(text[i]))
    return hits


@cache
def harfbuzz_font(path: Path) -> hb.Font:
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
    shaped = harfbuzz_shape(font_file(edition, "ttf"), text, {"ss01": ss01}, language)
    return {cluster for glyph, cluster, *_ in shaped if glyph >= original_glyph_count()}


def coretext_underlined(edition: str, text: str, ss01: bool, language: str | None) -> set[int]:
    shaped = coretext_shape(font_file(edition, "ttf"), text, ss01, language)
    return {index for glyph, index, *_ in shaped if glyph >= original_glyph_count()}


macos_only = pytest.mark.skipif(sys.platform != "darwin", reason="CoreText exists only on macOS")

SHAPERS = [
    pytest.param(harfbuzz_underlined, None, id="harfbuzz"),
    pytest.param(harfbuzz_underlined, "ko", id="harfbuzz-ko"),
    pytest.param(coretext_underlined, None, id="coretext", marks=macos_only),
    pytest.param(coretext_underlined, "ko", id="coretext-ko", marks=macos_only),
]
