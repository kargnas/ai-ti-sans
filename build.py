import hashlib
import io
import itertools
import math
import sys
import time
import tomllib
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, get_args

from fontTools import subset
from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.otlLib.builder import buildCoverage
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parent
LEXICON_PATH = ROOT / "lexicon.toml"
SOURCE_PATH = ROOT / ".cache" / "NotoSansKR-VF.ttf"
BASE_PATH = ROOT / ".cache" / "NotoSansKR-400.ttf"
FONTS_DIR = ROOT / "fonts"
WEBFONT_DIR = ROOT / "webfont"
SOURCE_URL = (
    "https://raw.githubusercontent.com/google/fonts/b38c5c93af322c45f633e17ac440ec1e6c94d489"
    "/ofl/notosanskr/NotoSansKR%5Bwght%5D.ttf"
)
SOURCE_SHA256 = "194018e6b2b293a7964f037b25c0249ce1418bc9ab3c971060a03aa57861e252"

WAVE_THICKNESS = 45
WAVELENGTH = 283
WAVE_PEAK = 0.45

# CoreText skips calt for Hangul in this font but applies rclt and ccmp.
DEFAULT_FEATURES = ("calt", "rclt", "ccmp")
CONDITIONAL_FEATURE = "ss01"

REMOVED_NAME_IDS = (16, 17, 25)

RULE_SLICE = "hangul"
OTHER_SLICES = {
    "kana": (
        range(0x2E80, 0x3130),
        range(0x3190, 0x3400),
        range(0xFE10, 0xFE70),
        range(0xFF00, 0xFFF0),
        range(0x1F100, 0x1F300),
    ),
    "hanja-1": (range(0x3400, 0x7400),),
    "hanja-2": (range(0x7400, 0xA000), range(0xF900, 0xFB00), range(0x20000, 0x40000)),
}


@dataclass(frozen=True)
class Edition:
    family: str
    underline_rgb: tuple[int, int, int] | None

    @property
    def postscript_name(self) -> str:
        return f"{self.family.replace(' ', '')}-Regular"

    @property
    def path(self) -> Path:
        return FONTS_DIR / f"{self.postscript_name}.ttf"

    def slice_path(self, slice_name: str) -> Path:
        return WEBFONT_DIR / f"{self.postscript_name}-{slice_name}.woff2"


EDITIONS = (Edition("AI Ti Sans", None), Edition("AI Ti Sans Red", (250, 43, 64)))

Left = Literal["any", "word-start", "cjk"]
Right = Literal["any", "word-end", "particle", "cjk"]
ENTRY_KEYS = {"phrase", "left", "right", "conditional", "source", "note"}
HANGUL_SYLLABLES = "".join(map(chr, range(0xAC00, 0xD7A4)))
MIDDLE_DOT = "·"
CJK_START = 0x2E80
IDEOGRAPHIC_SPACE = 0x3000


@dataclass(frozen=True)
class Entry:
    positions: tuple[str, ...]
    left: Left
    right: Right
    conditional: bool


@dataclass(frozen=True)
class Lexicon:
    particles: str
    entries: tuple[Entry, ...]


class LexiconError(Exception):
    pass


def is_hangul_syllable(char: str) -> bool:
    return "\uac00" <= char <= "\ud7a3"


def is_cjk(codepoint: int) -> bool:
    return codepoint >= CJK_START and codepoint != IDEOGRAPHIC_SPACE


def is_underlinable(char: str) -> bool:
    return char in (" ", MIDDLE_DOT) or is_hangul_syllable(char)


def parse_positions(phrase: str) -> tuple[str, ...]:
    positions = []
    index = 0
    while index < len(phrase):
        char = phrase[index]
        if char == "]":
            raise LexiconError("']' without '['")
        if char != "[":
            positions.append(char)
            index += 1
            continue
        end = phrase.find("]", index)
        if end == -1:
            raise LexiconError("unclosed '['")
        alternatives = phrase[index + 1 : end]
        if not alternatives or "[" in alternatives:
            raise LexiconError(f"bad class '[{alternatives}]'")
        positions.append(alternatives)
        index = end + 1
    return tuple(positions)


def parse_entry(item: object, cmap: Mapping[int, str]) -> Entry:
    if not isinstance(item, dict):
        raise LexiconError("not a table")
    unknown = item.keys() - ENTRY_KEYS
    if unknown:
        raise LexiconError(f"unknown key {', '.join(sorted(unknown))}")
    phrase = item.get("phrase")
    if not isinstance(phrase, str) or not phrase:
        raise LexiconError("empty phrase")
    left = item.get("left", "any")
    if left not in get_args(Left):
        raise LexiconError(f"left must be one of {get_args(Left)}, not {left!r}")
    right = item.get("right", "any")
    if right not in get_args(Right):
        raise LexiconError(f"right must be one of {get_args(Right)}, not {right!r}")
    conditional = item.get("conditional", False)
    if not isinstance(conditional, bool):
        raise LexiconError(f"conditional must be true or false, not {conditional!r}")
    positions = parse_positions(phrase)
    missing = sorted({char for position in positions for char in position if ord(char) not in cmap})
    if missing:
        raise LexiconError(f"the font has no glyph for {''.join(missing)!r}")
    if not any(is_underlinable(char) for position in positions for char in position):
        raise LexiconError("no Hangul syllable, space or middle dot to underline")
    # The font kerns a middle dot beside Latin letters but never beside Hangul, so only there an underlined glyph keeps the spacing.
    if MIDDLE_DOT in phrase and (phrase, left, right) != (MIDDLE_DOT, "cjk", "cjk"):
        raise LexiconError('a middle dot must be the whole phrase, with left and right = "cjk"')
    return Entry(positions, left, right, conditional)


def parse_lexicon(raw: Mapping[str, object], cmap: Mapping[int, str]) -> Lexicon:
    unknown = raw.keys() - {"particles", "entries"}
    if unknown:
        raise LexiconError(f"unknown top-level key {', '.join(sorted(unknown))}")
    particles = raw.get("particles")
    if not isinstance(particles, str) or not particles or not all(map(is_hangul_syllable, particles)):
        raise LexiconError("particles must be a non-empty string of Hangul syllables")
    items = raw.get("entries")
    if not isinstance(items, list) or not items:
        raise LexiconError("entries must be a non-empty array")
    entries: list[Entry] = []
    for number, item in enumerate(items, 1):
        label = f"entry {number} ({item.get('phrase')!r})" if isinstance(item, dict) else f"entry {number}"
        try:
            entry = parse_entry(item, cmap)
        except LexiconError as error:
            raise LexiconError(f"{label}: {error}") from None
        if any((e.positions, e.left, e.right) == (entry.positions, entry.left, entry.right) for e in entries):
            raise LexiconError(f"{label}: duplicate entry")
        entries.append(entry)
    return Lexicon(particles, tuple(entries))


def source_font_bytes() -> bytes:
    data = SOURCE_PATH.read_bytes() if SOURCE_PATH.exists() else download(SOURCE_URL)
    digest = hashlib.sha256(data).hexdigest()
    if digest != SOURCE_SHA256:
        origin = SOURCE_PATH if SOURCE_PATH.exists() else SOURCE_URL
        sys.exit(f"{origin} has sha256 {digest}, expected {SOURCE_SHA256}")
    if not SOURCE_PATH.exists():
        replace_file(SOURCE_PATH, lambda path: path.write_bytes(data))
    return data


def download(url: str) -> bytes:
    print(f"downloading {url}")
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()


def replace_file(path: Path, write: Callable[[Path], object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")
    write(partial)
    partial.replace(path)


def single_substitution_edges(gsub: ot.GSUB) -> dict[str, set[str]]:
    edges: dict[str, set[str]] = {}
    for lookup in gsub.LookupList.Lookup:
        for subtable in lookup.SubTable:
            subtable = getattr(subtable, "ExtSubTable", subtable)
            if isinstance(subtable, ot.SingleSubst):
                for source, target in subtable.mapping.items():
                    edges.setdefault(source, set()).add(target)
    return edges


def reachable(glyphs: Iterable[str], edges: Mapping[str, set[str]]) -> set[str]:
    found, pending = set(), list(glyphs)
    while pending:
        glyph = pending.pop()
        if glyph not in found:
            found.add(glyph)
            pending.extend(edges.get(glyph, ()))
    return found


def wave_cycles(advance: int) -> int:
    return max(1, round(advance / WAVELENGTH))


def wave_bump(advance: int) -> int:
    return round(2 * WAVE_PEAK * advance / (4 * wave_cycles(advance)))


def wave_glyph(advance: int, bottom: int):
    cycles = wave_cycles(advance)
    quarter = advance / (4 * cycles)
    bump = wave_bump(advance)
    top = bottom + WAVE_THICKNESS
    half_cycles = range(2 * cycles)
    pen = TTGlyphPen(None)
    # Clockwise like the font's own outer contours; counter-clockwise makes font smoothing thin the wave in composites.
    pen.moveTo((0, bottom))
    pen.lineTo((0, top))
    for i in half_cycles:
        pen.qCurveTo(((2 * i + 1) * quarter, top + bump * (-1) ** i), ((2 * i + 2) * quarter, top))
    pen.lineTo((advance, bottom))
    for i in reversed(half_cycles):
        pen.qCurveTo(((2 * i + 1) * quarter, bottom + bump * (-1) ** i), (2 * i * quarter, bottom))
    pen.closePath()
    return pen.glyph()


def ink_top(font: TTFont, glyph: str) -> int:
    outline = font["glyf"][glyph]
    return outline.yMax if outline.numberOfContours else 0


def add_underlined_glyphs(font: TTFont, bases: list[str]) -> dict[str, str]:
    glyf, hmtx, vmtx = font["glyf"], font["hmtx"], font["vmtx"]
    advances = sorted({hmtx[base][0] for base in bases})
    lowest_dip = max(map(wave_bump, advances)) / 2
    # Browsers clip ink below hhea.descent in overflow: hidden line boxes, so the deepest dip sits on it.
    bottom = math.ceil(font["hhea"].descent + lowest_dip)
    waves = {advance: f"wave.{advance}" for advance in advances}
    for advance, wave in waves.items():
        glyf[wave] = wave_glyph(advance, bottom)
        hmtx[wave] = (advance, 0)
        vmtx[wave] = (vmtx[bases[0]][0], 0)
    underlined = {}
    for base in bases:
        advance = hmtx[base][0]
        pen = TTGlyphPen(glyf)
        if glyf[base].numberOfContours:
            pen.addComponent(base, (1, 0, 0, 1, 0, 0))
        pen.addComponent(waves[advance], (1, 0, 0, 1, 0, 0))
        glyph = underlined[base] = f"{base}.underlined"
        glyf[glyph] = pen.glyph()
        glyf[glyph].recalcBounds(glyf)
        hmtx[glyph] = (advance, glyf[glyph].xMin)
        # HarfBuzz and CoreText put the vertical origin at tsb + yMax, so tsb moves to keep it where the base has it.
        advance_height, tsb = vmtx[base]
        vmtx[glyph] = (advance_height, tsb + ink_top(font, base) - ink_top(font, glyph))
    return underlined


def chain_subtable(
    backtrack: list[set[str]],
    input_: list[set[str]],
    lookahead: list[set[str]],
    glyph_ids: Mapping[str, int],
    substitutions: Mapping[int, int] = {},
) -> ot.ChainContextSubst:
    subtable = ot.ChainContextSubst()
    subtable.Format = 3
    subtable.BacktrackCoverage = [buildCoverage(glyphs, glyph_ids) for glyphs in backtrack]
    subtable.InputCoverage = [buildCoverage(glyphs, glyph_ids) for glyphs in input_]
    subtable.LookAheadCoverage = [buildCoverage(glyphs, glyph_ids) for glyphs in lookahead]
    subtable.SubstLookupRecord = []
    for sequence_index, lookup_index in substitutions.items():
        record = ot.SubstLookupRecord()
        record.SequenceIndex = sequence_index
        record.LookupListIndex = lookup_index
        subtable.SubstLookupRecord.append(record)
    return subtable


def lookup(lookup_type: int, subtables: list) -> ot.Lookup:
    result = ot.Lookup()
    result.LookupType = lookup_type
    result.LookupFlag = 0
    result.SubTable = subtables
    return result


def entry_lookup(
    entry: Entry,
    position_glyphs: list[set[str]],
    syllables: set[str],
    non_particles: set[str],
    non_cjk: set[str],
    glyph_ids: Mapping[str, int],
    underline_lookup: int,
) -> ot.Lookup:
    first, rest = position_glyphs[:1], position_glyphs[1:]
    subtables = []
    if entry.left == "word-start":
        subtables.append(chain_subtable([syllables], first, rest, glyph_ids))
    # Chrome shapes a middle dot between Hangul on its own, so the rule excludes other neighbors instead of requiring Hangul.
    if entry.left == "cjk":
        subtables.append(chain_subtable([non_cjk], first, rest, glyph_ids))
    if entry.right == "cjk":
        subtables.append(chain_subtable([], first, [*rest, non_cjk], glyph_ids))
    if entry.right == "word-end":
        subtables.append(chain_subtable([], first, [*rest, syllables], glyph_ids))
    if entry.right == "particle":
        subtables.append(chain_subtable([], first, [*rest, non_particles], glyph_ids))
    underlined_positions = {
        index: underline_lookup
        for index, position in enumerate(entry.positions)
        if any(map(is_underlinable, position))
    }
    subtables.append(chain_subtable([], position_glyphs, [], glyph_ids, underlined_positions))
    return lookup(6, subtables)


def language_systems(gsub: ot.GSUB) -> list[ot.LangSys]:
    systems = []
    for record in gsub.ScriptList.ScriptRecord:
        if record.Script.DefaultLangSys is not None:
            systems.append(record.Script.DefaultLangSys)
        systems.extend(language.LangSys for language in record.Script.LangSysRecord)
    return systems


def register_feature(gsub: ot.GSUB, tag: str, lookup_indices: list[int]) -> None:
    records = gsub.FeatureList.FeatureRecord
    extended: set[int] = set()
    shared_index = None
    for system in language_systems(gsub):
        features = [records[i].Feature for i in system.FeatureIndex if records[i].FeatureTag == tag]
        for feature in features:
            if id(feature) not in extended:
                feature.LookupListIndex.extend(lookup_indices)
                extended.add(id(feature))
        if not features:
            if shared_index is None:
                record = ot.FeatureRecord()
                record.FeatureTag = tag
                record.Feature = ot.Feature()
                record.Feature.FeatureParams = None
                record.Feature.LookupListIndex = list(lookup_indices)
                records.append(record)
                shared_index = len(records) - 1
            system.FeatureIndex.append(shared_index)


def sort_feature_list(gsub: ot.GSUB) -> None:
    records = gsub.FeatureList.FeatureRecord
    order = sorted(range(len(records)), key=lambda i: records[i].FeatureTag)
    new_index = {old: new for new, old in enumerate(order)}
    gsub.FeatureList.FeatureRecord = [records[i] for i in order]
    for system in language_systems(gsub):
        system.FeatureIndex = sorted(new_index[i] for i in system.FeatureIndex)
        if system.ReqFeatureIndex != 0xFFFF:
            system.ReqFeatureIndex = new_index[system.ReqFeatureIndex]


def graft_underlines(font: TTFont, lexicon: Lexicon) -> dict[str, str]:
    gsub = font["GSUB"].table
    cmap = font.getBestCmap()
    edges = single_substitution_edges(gsub)

    def glyphs_after_font_substitutions(chars: str) -> set[str]:
        return reachable((cmap[ord(char)] for char in chars), edges)

    underlinable = "".join(
        char for entry in lexicon.entries for position in entry.positions for char in position if is_underlinable(char)
    )
    bases = sorted(glyphs_after_font_substitutions(underlinable), key=font.getGlyphID)
    underlined = add_underlined_glyphs(font, bases)
    glyph_ids = font.getReverseGlyphMap(rebuild=True)

    def with_underlined(glyphs: set[str]) -> set[str]:
        return glyphs | {underlined[glyph] for glyph in glyphs if glyph in underlined}

    syllables = with_underlined(glyphs_after_font_substitutions(HANGUL_SYLLABLES))
    non_particle_syllables = "".join(char for char in HANGUL_SYLLABLES if char not in lexicon.particles)
    non_particles = with_underlined(glyphs_after_font_substitutions(non_particle_syllables))
    non_cjk_chars = "".join(chr(codepoint) for codepoint in cmap if not is_cjk(codepoint))
    cjk = {glyph for codepoint, glyph in cmap.items() if is_cjk(codepoint)}
    non_cjk = with_underlined(glyphs_after_font_substitutions(non_cjk_chars) - cjk)

    lookups = gsub.LookupList.Lookup
    underline = ot.SingleSubst()
    underline.mapping = dict(underlined)
    lookups.append(lookup(1, [underline]))
    underline_lookup = len(lookups) - 1

    feature_lookups: dict[bool, list[int]] = {False: [], True: []}
    for entry in lexicon.entries:
        position_glyphs = [with_underlined(glyphs_after_font_substitutions(position)) for position in entry.positions]
        lookups.append(entry_lookup(entry, position_glyphs, syllables, non_particles, non_cjk, glyph_ids, underline_lookup))
        feature_lookups[entry.conditional].append(len(lookups) - 1)

    for tag in DEFAULT_FEATURES:
        register_feature(gsub, tag, feature_lookups[False])
    register_feature(gsub, CONDITIONAL_FEATURE, feature_lookups[True])
    sort_feature_list(gsub)
    return underlined


def referenced_glyphs(table: ot.BaseTable) -> set[str]:
    found: set[str] = set()
    pending: list[object] = [table]
    while pending:
        node = pending.pop()
        if isinstance(node, ot.Coverage):
            found.update(node.glyphs)
        elif isinstance(node, ot.ClassDef):
            found.update(node.classDefs)
        elif isinstance(node, (list, tuple)):
            pending.extend(node)
        elif isinstance(node, dict):
            found.update(key for key in node if isinstance(key, str))
            pending.extend(node.values())
        elif isinstance(node, ot.BaseTable):
            node.ensureDecompiled()
            for field, value in vars(node).items():
                if isinstance(value, str) and field.endswith("Glyph"):
                    found.add(value)
                else:
                    pending.append(value)
    return found


def separate_and_paint_underlines(font: TTFont, underlined: Mapping[str, str], rgb: tuple[int, int, int]) -> None:
    glyf, hmtx, vmtx = font["glyf"], font["hmtx"], font["vmtx"]
    gsub = font["GSUB"].table
    wave_of = {glyph: glyf[glyph].components[-1].glyphName for glyph in underlined.values()}
    # Browsers smooth and embolden color glyphs differently from text, so the letter keeps its own glyph after a zero-width wave.
    # WebKit gives every glyph of a space character the width of a space, so an underlined space stays one glyph.
    separated = {glyph: [wave_of[glyph], base] for base, glyph in underlined.items() if glyf[base].numberOfContours}
    for wave in set(wave_of.values()):
        hmtx[wave] = (0, hmtx[wave][1])
        vmtx[wave] = (0, vmtx[wave][1])
    separate = ot.MultipleSubst()
    separate.mapping = separated
    gsub.LookupList.Lookup.append(lookup(2, [separate]))
    for tag in (*DEFAULT_FEATURES, CONDITIONAL_FEATURE):
        register_feature(gsub, tag, [len(gsub.LookupList.Lookup) - 1])
    painted = {wave: wave for wave in wave_of.values()} | {glyph: wave for glyph, wave in wave_of.items() if glyph not in separated}
    font["COLR"] = buildCOLR({glyph: [(wave, 0)] for glyph, wave in painted.items()}, version=0)
    font["CPAL"] = buildCPAL([[(*(channel / 255 for channel in rgb), 1.0)]])


def set_identity(font: TTFont, edition: Edition) -> None:
    names = {
        1: edition.family,
        2: "Regular",
        3: f"1.000;{edition.postscript_name}",
        4: f"{edition.family} Regular",
        5: "Version 1.000",
        6: edition.postscript_name,
        10: f"{edition.family} underlines Korean phrases that read as AI-written. "
        "Modified version of Noto Sans KR Regular, licensed under the SIL Open Font License 1.1.",
    }
    name = font["name"]
    for name_id in (*names, *REMOVED_NAME_IDS):
        name.removeNames(nameID=name_id)
    for name_id, value in names.items():
        name.setName(value, name_id, 3, 1, 0x409)
    font["head"].fontRevision = 1.0
    font["head"].macStyle &= ~0b11
    os2 = font["OS/2"]
    os2.usWeightClass = 400
    os2.fsSelection = (os2.fsSelection & ~0b100001) | 0b1000000


def slice_runs(font: TTFont, rules: list[ot.Lookup]) -> dict[str, list[list[int]]]:
    cmap = font.getBestCmap()
    rule_glyphs = set().union(*map(referenced_glyphs, rules))

    def slice_of(codepoint: int) -> str:
        if cmap[codepoint] in rule_glyphs:
            return RULE_SLICE
        return next((name for name, blocks in OTHER_SLICES.items() if any(codepoint in block for block in blocks)), RULE_SLICE)

    runs: dict[str, list[list[int]]] = {}
    for name, run in itertools.groupby(sorted(cmap), slice_of):
        runs.setdefault(name, []).append(list(run))
    return runs


def write_slice(edition: Edition, slice_name: str, codepoints: Iterable[int]) -> None:
    font = TTFont(edition.path, recalcTimestamp=False)
    subsetter = subset.Subsetter(
        subset.Options(layout_features=["*"], name_IDs=["*"], name_languages=["*"], name_legacy=True, notdef_outline=True)
    )
    # Chrome on macOS draws every letter thinner in a font with a color table, so all slices keep the table to look alike.
    painted = font["COLR"].ColorLayers if "COLR" in font else ()
    subsetter.populate(unicodes=codepoints, glyphs=painted)
    subsetter.subset(font)
    font.flavor = "woff2"
    replace_file(edition.slice_path(slice_name), font.save)


def font_face(edition: Edition, slice_name: str, runs: list[list[int]]) -> str:
    return f"""@font-face {{
  font-family: "{edition.family}";
  font-display: swap;
  src: url("{edition.slice_path(slice_name).name}") format("woff2");
  unicode-range: {", ".join(f"U+{run[0]:X}-{run[-1]:X}" for run in runs)};
}}
"""


def write_webfont(slices: Mapping[str, list[list[int]]]) -> None:
    css = "/* These fonts are licensed under the SIL Open Font License 1.1. See OFL.txt. */\n"
    for edition, (slice_name, runs) in itertools.product(EDITIONS, slices.items()):
        write_slice(edition, slice_name, itertools.chain(*runs))
        css += font_face(edition, slice_name, runs)
    replace_file(WEBFONT_DIR / "ai-ti-sans.css", lambda path: path.write_text(css, encoding="utf-8"))
    replace_file(WEBFONT_DIR / "OFL.txt", lambda path: path.write_bytes((FONTS_DIR / "OFL.txt").read_bytes()))


def main() -> None:
    started = time.monotonic()
    font = TTFont(io.BytesIO(source_font_bytes()), recalcTimestamp=False)
    try:
        lexicon = parse_lexicon(tomllib.loads(LEXICON_PATH.read_text(encoding="utf-8")), font.getBestCmap())
    except (LexiconError, tomllib.TOMLDecodeError) as error:
        sys.exit(f"{LEXICON_PATH.name}: {error}")

    instantiateVariableFont(font, {"wght": 400}, inplace=True)
    replace_file(BASE_PATH, font.save)

    lookups_before = len(font["GSUB"].table.LookupList.Lookup)
    underlined = graft_underlines(font, lexicon)
    dots = reachable([font.getBestCmap()[ord(MIDDLE_DOT)]], single_substitution_edges(font["GSUB"].table))
    positioned = sorted((set(underlined) - dots) & referenced_glyphs(font["GPOS"].table))
    if positioned:
        sys.exit(f"GPOS positions glyphs that get underlined, which would change their spacing: {', '.join(positioned)}")

    slices = slice_runs(font, font["GSUB"].table.LookupList.Lookup[lookups_before:])

    for edition in EDITIONS:
        set_identity(font, edition)
        if edition.underline_rgb:
            separate_and_paint_underlines(font, underlined, edition.underline_rgb)
        replace_file(edition.path, font.save)
    write_webfont(slices)

    conditional = sum(entry.conditional for entry in lexicon.entries)
    print(f"entries           {len(lexicon.entries) - conditional} default, {conditional} conditional (ss01)")
    print(f"underlined glyphs {len(underlined)}")
    print(f"GSUB lookups      {lookups_before} -> {len(font['GSUB'].table.LookupList.Lookup)}")
    for path in (*(edition.path for edition in EDITIONS), *sorted(WEBFONT_DIR.iterdir())):
        print(f"{path.relative_to(ROOT)!s:<42}{path.stat().st_size:>10,} bytes")
    print(f"elapsed           {time.monotonic() - started:.1f} s")


if __name__ == "__main__":
    main()
