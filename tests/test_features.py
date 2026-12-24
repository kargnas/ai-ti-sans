import itertools

import pytest
from fontTools.ttLib import TTFont

from support import ORIGINAL, font_file, harfbuzz_shape

PROBES = [
    "office affluent fjord AVATAR Toyota WAVE LT Ty",
    "\u1100\u1161\u11eb \u1112\u119e\u11ab\u1100\u1173\u11af\u302e \u1112\u1161\u11ab",
    "한글 글꼴 테스트 문장",
    "「안녕」、『책』。“인용” (괄호) [대괄호] 쉼표, 마침표. 물음? 느낌!",
    "ＡＢＣ１２３ ｱｲｳｴｵ ABC123 アイウ",
    "0123456789 3.14 !? 10點",
    "カタカナ ひらがな ぁぃぅ ゃゅょ っ ㇰㇱ",
    "漢字 韓國 一二三",
    "ㄓ\u0307ㄚ\u0301ㄨ\u030c ㄧ ˇˊˋ˪˫",
]

SETTINGS = list(itertools.product(["ltr", "ttb"], [None, "ko"], PROBES))


def original_feature_tags() -> list[str]:
    font = TTFont(ORIGINAL)
    return sorted({record.FeatureTag for table in ("GSUB", "GPOS") for record in font[table].table.FeatureList.FeatureRecord})


@pytest.mark.parametrize("tag", original_feature_tags())
def test_feature_shapes_like_original(edition, tag):
    built = font_file(edition, "ttf")
    exercised = False
    for (direction, language, probe), value in itertools.product(SETTINGS, [False, True]):
        original = harfbuzz_shape(ORIGINAL, probe, {tag: value}, language, direction)
        assert harfbuzz_shape(built, probe, {tag: value}, language, direction) == original, (direction, language, probe, value)
        exercised = exercised or original != harfbuzz_shape(ORIGINAL, probe, {}, language, direction)
    assert exercised, f"no probe changes when {tag} is switched"
