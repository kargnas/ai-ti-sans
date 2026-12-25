import pytest

from support import SHAPERS, mark, parse_marked

DEFAULT = [
    "저는 찬성하는 [쪽입니다]. 오른쪽입니다.",
    "[당신]의 의견과 해당신청서를 받았습니다.",
    "피해자와 해자를 판 성.",
    "아마존은 아마추어가 아니라고 했다.",
    "척추동물을 봤다.",
    "같이 [합시다]. 합시다레.",
    "모자, 그럼 됐다.",
    "[자],[ 그럼] 시작합니다.",
    "어디로 가십[니까]? 그러니까 말이야.",
    "속도[뿐만 아니라] 안정성도 좋아졌다.",
    "[중대한 전환점]이 되었다.",
    "[정리하자면 세 가지입니다]. 정리하자면 다섯 가지입니다.",
    "LLM 계열 model과 [흐름 안에서] 123[당신] ([당신])",
    "ABC해자와 2024년 12월.",
    "범위를 넓혔습니다.",
    "아마 될 겁니다.",
    "오늘은 날씨가 맑아서 산책을 다녀왔습니다.",
    "Version 2.0 출시는 12월입니다, 그렇죠?",
    "[당신]의 의견, 당신[획기적]인 것",
    "[획기적]쪽입니다. 저는 찬성하는 [쪽입니다].",
]

SS01 = [
    "피해자와 [해자]를 판 성.",
    "아마존은 아마추어가 아니라고 했다.",
    "척추동물을 봤다.",
    "ABC[해자]와 2024년 12월.",
    "범위를 [넓혔]습니다.",
    "[아마] 될 겁니다.",
    "모자, 그럼 됐다.",
    "저는 찬성하는 [쪽입니다]. 문 [쪽으로] 걸었다.",
    "[중대한 전환점]이 되었다.",
    "오늘은 날씨가 맑아서 산책을 다녀왔습니다.",
    "아마[획기적]. [아마] 될 겁니다.",
    "진행[하고자 합니다]소. [다소] 늦었다.",
    "당신[넓혔]다. [당신]의 범위를 [넓혔]다.",
    "[해자], 그럼 됐다. [자],[ 그럼] 시작.",
]

CASES = [pytest.param(False, marked, id=f"default-{i}") for i, marked in enumerate(DEFAULT)] + [
    pytest.param(True, marked, id=f"ss01-{i}") for i, marked in enumerate(SS01)
]


@pytest.mark.parametrize("shaper, language", SHAPERS)
@pytest.mark.parametrize("ss01, marked", CASES)
def test_underlines_match_hand_written_truth(edition, shaper, language, ss01, marked):
    text, expected = parse_marked(marked)
    assert mark(text, shaper(edition, text, ss01, language)) == mark(text, expected)
