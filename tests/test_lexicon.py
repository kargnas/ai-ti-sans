import pytest

from support import LEXICON_TEXTS, SHAPERS, mark, oracle


@pytest.mark.parametrize("shaper, language", SHAPERS)
@pytest.mark.parametrize("ss01", [False, True], ids=["default", "ss01"])
def test_every_entry_matches_the_regex_oracle(edition, shaper, language, ss01):
    mismatches = [
        f"want {mark(text, want)}  got {mark(text, got)}"
        for text in LEXICON_TEXTS
        if (got := shaper(edition, text, ss01, language)) != (want := oracle(text, ss01))
    ]
    assert not mismatches, "\n".join(mismatches)
