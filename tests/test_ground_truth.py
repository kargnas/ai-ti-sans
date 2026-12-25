import pytest

from support import SHAPERS, mark, parse_marked

DEFAULT = [
    "저는 찬성하는 [쪽입니다]. 오른쪽입니다.",
    "당신의 의견과 해당신청서를 받았습니다.",
    "피해자와 해자를 판 성.",
    "아마존은 아마추어가 아니라고 했다.",
    "척추동물을 봤다.",
    "모자, 그럼 됐다.",
    "[자],[ 그럼] 시작합니다.",
    "문제는 속도[가 아니라], 안정성이다. 속도가 아니라 안정성이다.",
    "많이 하기[보다], 꾸준히 하세요. 어제보다 낫다.",
    "[따라서], 다시 쟀다. 따라서 쟀다. 뒤따라서, 갔다.",
    "시험을 통과했다[ ]—[ ]정상이다. 통과했다—정상이다.",
    "일찍 가[는 편이] 낫다. 저는 일찍 가는 편이다.",
    "꾸준히 하는 것[이 중요합니다]. 정말 중요합니다.",
    "[중대한 전환점]이 되었다.",
    "[정리하자면 세 가지입니다]. 정리하자면 다섯 가지입니다.",
    "LLM 계열 model과 [흐름 안에서] 123[결론적으로] ([결론적으로])",
    "ABC해자와 2024년 12월.",
    "범위를 넓혔습니다.",
    "아마 될 겁니다.",
    "오늘은 날씨가 맑아서 산책을 다녀왔습니다.",
    "Version 2.0 출시는 12월입니다, 그렇죠?",
    "가는 편이[흐름 안에서]",
    "“조회수”[보다] “저장 수”를 본다. 조회수보다 저장 수를 본다.",
    "검색·구매",
    "[흐름 안에서]쪽입니다. 저는 찬성하는 [쪽입니다].",
]

SS01 = [
    "피해자와 [해자]를 판 성.",
    "아마존은 아마추어가 아니라고 했다.",
    "척추동물을 봤다.",
    "ABC[해자]와 2024년 12월.",
    "범위를 넓혔습니다.",
    "[두 가지]를 골랐다. 열두 가지를 골랐다.",
    "이[ 쪽이] 낫다. 동쪽이 밝다.",
    "모자, 그럼 됐다.",
    "저는 찬성하는 [쪽입니다]. 해가 뜨[는 쪽으]로 걸었다.",
    "막히는 [지점]을 봤다. 지점장을 만났다.",
    "속도가 [아니라] 안정성이다. 속도[가 아니라], 안정성이다.",
    "검색[·]구매, A·B, 1·2, 검색 · 구매",
    "[중대한 전환점]이 되었다.",
    "오늘은 날씨가 맑아서 산책을 다녀왔습니다.",
    "[층위]두 가지. [두 가지].",
    "진행[하고자 합니다]핵심은. [핵심은] 이것이다.",
    "해자[토대 위에]. [해자]를 봤다.",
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
