import sys

import pytest

from support import ORIGINAL, coretext_shape, font_file, harfbuzz_shape, macos_only, original_glyph_count

CORPUS = [
    "그 흐름 안에서 가능한 범위 안에서 진행하고자 합니다.",
    "이번 업데이트는 중대한 전환점입니다. 속도뿐만 아니라 안정성도 좋아졌습니다.",
    "자, 그럼 시작합니다. 어디로 가십니까? 범위를 넓혔고 아마 될 겁니다.",
    "오늘은 날씨가 맑아서 산책을 다녀왔습니다.",
    "검색·구매·결제, 한·미 정상. 온・오프라인, A·V와 1·2",
    "LLM 계열 model과 ABC해자 123당신 (당신) “당신”",
    "AVATAR Toyota WAVE office affluent LT Ty Wa P. 3.14",
    "「인용」, 『책』… (괄호) [대괄호] 쉼표, 마침표. 물음? 느낌!",
    "Version 2.0 출시는 2024년 12월 25일입니다.",
]


def harfbuzz_underline_only(shaped) -> bool:
    glyph, _, x_advance, y_advance, *_ = shaped
    return glyph >= original_glyph_count() and not x_advance and not y_advance


def coretext_underline_only(shaped) -> bool:
    glyph, _, _, advance = shaped
    return glyph >= original_glyph_count() and not advance


def assert_same_layout(built, original, text, underline_only) -> bool:
    letters = [shaped for shaped in built if not underline_only(shaped)]
    underlined = [glyph >= original_glyph_count() for glyph, *_ in letters]

    def masked(shaped):
        return [(None if hidden else glyph, *rest) for hidden, (glyph, *rest) in zip(underlined, shaped)]

    assert len(letters) == len(original), text
    assert masked(letters) == masked(original), text
    return len(letters) < len(built) or any(underlined)


@pytest.mark.parametrize("direction", ["ltr", "ttb"])
@pytest.mark.parametrize("language", [None, "ko"])
@pytest.mark.parametrize("ss01", [False, True], ids=["default", "ss01"])
def test_harfbuzz_layout_matches_original(edition, direction, language, ss01):
    underlined = [
        assert_same_layout(
            harfbuzz_shape(font_file(edition), text, {"ss01": ss01}, language, direction),
            harfbuzz_shape(ORIGINAL, text, {"ss01": ss01}, language, direction),
            text,
            harfbuzz_underline_only,
        )
        for text in CORPUS
    ]
    assert any(underlined) and not all(underlined)


@macos_only
@pytest.mark.parametrize("language", [None, "ko"])
@pytest.mark.parametrize("ss01", [False, True], ids=["default", "ss01"])
def test_coretext_layout_matches_original(edition, language, ss01):
    underlined = [
        assert_same_layout(
            coretext_shape(font_file(edition), text, ss01, language),
            coretext_shape(ORIGINAL, text, ss01, language),
            text,
            coretext_underline_only,
        )
        for text in CORPUS
    ]
    assert any(underlined) and not all(underlined)


SPACE_INSIDE_A_PHRASE = ("그 흐름 안에서 봤다.", 4)


def glyphs_of_underlined_space(shaped) -> list[int]:
    return [glyph for glyph, cluster, *_ in shaped if cluster == SPACE_INSIDE_A_PHRASE[1]]


# WebKit gives every glyph of a space character the width of a space, so a second glyph would double the gap.
@pytest.mark.parametrize("language", [None, "ko"])
def test_underlined_space_is_one_glyph(edition, language):
    text, _ = SPACE_INSIDE_A_PHRASE
    shapes = [harfbuzz_shape(font_file(edition), text, {}, language)]
    if sys.platform == "darwin":
        shapes.append(coretext_shape(font_file(edition), text, False, language))
    for shaped in shapes:
        (glyph,) = glyphs_of_underlined_space(shaped)
        assert glyph >= original_glyph_count(), "the space inside the phrase is not underlined"
