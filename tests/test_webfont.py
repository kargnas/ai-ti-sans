from collections import Counter
from functools import cache
from pathlib import Path

import pytest
import uharfbuzz as hb
from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTFont

from support import (
    EDITIONS,
    LEXICON_TEXTS,
    ORIGINAL,
    ROOT,
    WEBFONT_CSS,
    font_file,
    harfbuzz_font,
    harfbuzz_shape,
    oracle,
    webfont_slices,
)

FULL_WIDTH = str.maketrans(" ,?", "\u3000，？")


def outline(font: hb.Font, glyph: int) -> list:
    pen = RecordingPen()
    font.draw_glyph_with_pen(glyph, pen)
    return pen.value


@cache
def drawing(path: Path, glyph: int) -> list:
    font = harfbuzz_font(path)
    layers = font.face.get_glyph_color_layers(glyph)
    if not layers:
        return [(None, outline(font, glyph))]
    palette = font.face.get_color_palette(0).colors
    return [(palette[layer.color_index], outline(font, layer.glyph)) for layer in layers]


def draw(path: Path, text: str, ss01: bool, language: str | None) -> list:
    return [(drawing(path, glyph), *layout) for glyph, *layout in harfbuzz_shape(path, text, {"ss01": ss01}, language)]


def slices_holding(edition: str, text: str) -> list[Path]:
    return [path for path, codepoints in webfont_slices(edition).items() if codepoints.issuperset(map(ord, text))]


@pytest.mark.parametrize("language", [None, "ko"])
@pytest.mark.parametrize("ss01", [False, True], ids=["default", "ss01"])
@pytest.mark.parametrize("width", [{}, FULL_WIDTH], ids=["half-width", "full-width"])
def test_one_slice_draws_every_entry_like_the_ttf(edition, width, ss01, language):
    for lexicon_text in LEXICON_TEXTS:
        text = lexicon_text.translate(width)
        holding = slices_holding(edition, text)
        assert len(holding) == 1, f"{text!r} is split between files"
        from_ttf = draw(font_file(edition), text, ss01, language)
        assert draw(holding[0], text, ss01, language) == from_ttf, f"{text!r} is drawn differently by {holding[0].name}"
        underlined = from_ttf != draw(ORIGINAL, text, ss01, language)
        assert underlined == bool(oracle(lexicon_text, ss01)), f"{text!r}: this comparison does not see the underline"


def test_every_character_is_in_exactly_one_slice(edition):
    characters = TTFont(font_file(edition)).getBestCmap().keys()
    slices = webfont_slices(edition)
    claims = Counter(codepoint for codepoints in slices.values() for codepoint in codepoints)
    assert [f"U+{codepoint:04X}" for codepoint in characters if claims[codepoint] != 1] == []
    for path, codepoints in slices.items():
        missing = (characters & codepoints) - TTFont(path).getBestCmap().keys()
        assert not missing, f"{path.name} lacks {sorted(map(hex, missing))}"


def name_records(path: Path) -> set[tuple]:
    return {(n.nameID, n.platformID, n.platEncID, n.langID, n.toUnicode()) for n in TTFont(path)["name"].names}


def test_slices_keep_the_names_of_the_ttf(edition):
    for path in webfont_slices(edition):
        assert name_records(path) == name_records(font_file(edition)), path.name


def test_folder_holds_the_css_its_fonts_and_the_licence():
    folder = WEBFONT_CSS.parent
    licence = folder / "OFL.txt"
    fonts = {path for edition in EDITIONS for path in webfont_slices(edition)}
    assert set(folder.iterdir()) == {WEBFONT_CSS, licence, *fonts}
    assert licence.read_bytes() == (ROOT / "fonts" / "OFL.txt").read_bytes()
