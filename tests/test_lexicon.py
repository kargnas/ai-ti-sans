import re

import pytest

from support import LEXICON, SHAPERS, mark, oracle


def spelled(phrase: str, pick: int) -> str:
    return "".join(token[1:-1][pick] if token.startswith("[") else token for token in re.findall(r"\[[^\]]+\]|.", phrase))


def carriers(phrase: str) -> list[str]:
    first, last = spelled(phrase, 0), spelled(phrase, -1)
    return [f"우리는 {first} 그리고", f"가{last} 그리고", f"{first}다 보고", f"{last}를 보고", first]


TEXTS = [text for entry in LEXICON["entries"] for text in carriers(entry["phrase"])]


@pytest.mark.parametrize("shaper, language", SHAPERS)
@pytest.mark.parametrize("ss01", [False, True], ids=["default", "ss01"])
def test_every_entry_matches_the_regex_oracle(edition, shaper, language, ss01):
    mismatches = [
        f"want {mark(text, want)}  got {mark(text, got)}"
        for text in TEXTS
        if (got := shaper(edition, text, ss01, language)) != (want := oracle(text, ss01))
    ]
    assert not mismatches, "\n".join(mismatches)
