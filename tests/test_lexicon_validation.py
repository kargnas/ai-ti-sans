import subprocess
import sys

import pytest

from support import ROOT

VALID = '{ phrase = "흐름 안에서" }'

BROKEN = {
    "unknown key": '{ phrase = "흐름", sauce = "B1" }',
    "left must be": '{ phrase = "흐름", left = "start" }',
    "right must be": '{ phrase = "흐름", right = "end" }',
    "empty phrase": '{ phrase = "" }',
    "unclosed": '{ phrase = "흐[름" }',
    "no glyph": '{ phrase = "흐름😀" }',
    "no Hangul syllable, space or middle dot": '{ phrase = "?!" }',
    "duplicate": VALID,
    "middle dot must be": '{ phrase = "·", left = "cjk" }',
}


@pytest.mark.parametrize("reason, entry", BROKEN.items(), ids=BROKEN.keys())
def test_build_rejects_a_broken_entry_by_number(tmp_path, reason, entry):
    (tmp_path / "build.py").write_bytes((ROOT / "build.py").read_bytes())
    (tmp_path / ".cache").mkdir()
    (tmp_path / ".cache" / "NotoSansKR-VF.ttf").symlink_to(ROOT / ".cache" / "NotoSansKR-VF.ttf")
    (tmp_path / "lexicon.toml").write_text(f'particles = "은는"\nentries = [\n  {VALID},\n  {entry},\n]\n', encoding="utf-8")

    result = subprocess.run([sys.executable, "build.py"], cwd=tmp_path, capture_output=True, text=True, timeout=120)

    assert result.returncode != 0
    assert "entry 2" in result.stderr and reason in result.stderr, result.stderr
    assert not (tmp_path / "fonts").exists()
