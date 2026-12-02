"""Check the original static Play Bold TTF and glyphs used by the Wrath UI."""
from hashlib import sha256
from pathlib import Path
from struct import unpack_from

path = Path(__file__).resolve().parents[1] / "addon/OwlStyle/Media/Fonts/Play-Bold.ttf"
data = path.read_bytes()
assert sha256(data).hexdigest() == "45c572eccda4cf335165b750345258e753035bf48ee2fdf37faa07c7db88bce0", "Bundle the unmodified upstream Play Bold font"
assert data[:4] == b"\x00\x01\x00\x00", "Wrath needs a TrueType font"
tables = {}
for index in range(unpack_from(">H", data, 4)[0]):
    tag, _, offset, length = unpack_from(">4sIII", data, 12 + index * 16)
    tables[tag.decode("ascii")] = data[offset:offset + length]
assert "fvar" not in tables, "Use a static font for the 3.3.5a client"

upem = unpack_from(">H", tables["head"], 18)[0]
ascent, descent, gap = unpack_from(">hhh", tables["hhea"], 4)
typo_ascent, typo_descent, typo_gap, win_ascent, win_descent = unpack_from(">hhhHH", tables["OS/2"], 68)
assert upem > 0 and ascent > 0 > descent
assert win_ascent > 0 and win_descent >= 0

cmap = tables["cmap"]
unicode_map = None
for index in range(unpack_from(">H", cmap, 2)[0]):
    platform, encoding, offset = unpack_from(">HHI", cmap, 4 + index * 8)
    if platform == 3 and encoding == 1 and unpack_from(">H", cmap, offset)[0] == 4:
        unicode_map = offset
        break
assert unicode_map is not None, "The Wrath client needs a Unicode BMP character map"


def glyph_id(codepoint):
    count = unpack_from(">H", cmap, unicode_map + 6)[0] // 2
    ends = unicode_map + 14
    starts = ends + count * 2 + 2
    deltas = starts + count * 2
    offsets = deltas + count * 2
    for index in range(count):
        start = unpack_from(">H", cmap, starts + index * 2)[0]
        end = unpack_from(">H", cmap, ends + index * 2)[0]
        if start <= codepoint <= end:
            delta = unpack_from(">h", cmap, deltas + index * 2)[0]
            offset = unpack_from(">H", cmap, offsets + index * 2)[0]
            if not offset:
                return (codepoint + delta) & 0xFFFF
            glyph = unpack_from(">H", cmap, offsets + index * 2 + offset + (codepoint - start) * 2)[0]
            return (glyph + delta) & 0xFFFF if glyph else 0
    return 0


def bounds(char):
    glyph = glyph_id(ord(char))
    assert glyph, f"Missing glyph: {char!r}"
    if unpack_from(">h", tables["head"], 50)[0]:
        offset = unpack_from(">I", tables["loca"], glyph * 4)[0]
    else:
        offset = unpack_from(">H", tables["loca"], glyph * 2)[0] * 2
    return unpack_from(">hhhh", tables["glyf"], offset + 2)


for char in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz" + "".join(map(chr, range(0x410, 0x450))) + "Ёё0123456789%/.,—><":
    _, bottom, _, top = bounds(char)
    assert -win_descent <= bottom <= top <= win_ascent, f"Clipped UI glyph: {char!r}"

print("PASS: original static Play Bold TTF; checked Russian/basic Latin glyph bounds, UI digits and target arrows.")
