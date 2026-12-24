from fontTools.ttLib import TTFont

from support import ORIGINAL, font_file

OFL_RESERVED_OR_UPSTREAM = ("source", "noto")
COPYRIGHT, FAMILY, UNIQUE_ID, FULL_NAME, POSTSCRIPT_NAME = 0, 1, 3, 4, 6


def names(path) -> dict[int, str]:
    return {record.nameID: record.toUnicode() for record in TTFont(path)["name"].names}


def test_edition_has_its_own_name_and_keeps_the_original_copyright(edition):
    built = names(font_file(edition, "ttf"))
    assert built[POSTSCRIPT_NAME] == edition
    assert built[FAMILY].replace(" ", "") == edition.removesuffix("-Regular")
    assert built[COPYRIGHT] == names(ORIGINAL)[COPYRIGHT]
    for name_id in (FAMILY, UNIQUE_ID, FULL_NAME, POSTSCRIPT_NAME):
        assert not any(word in built[name_id].lower() for word in OFL_RESERVED_OR_UPSTREAM), built[name_id]
