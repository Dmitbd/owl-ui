"""Real addon packages, dependency order and resource ownership, on Lua 5.1."""
from struct import unpack_from

from lupa.lua51 import LuaRuntime
from addon_loader import ADDONS, toc_sources

assert {p.name for p in ADDONS.iterdir() if p.is_dir()} == {"OwlStyle", "OwlNameplates", "OwlUnitFrames"}, "unexpected addon directory"
for name in ("OwlStyle", "OwlNameplates", "OwlUnitFrames"):
    toc = (ADDONS / name / f"{name}.toc").read_text(encoding="utf-8-sig")
    assert "## Interface: 30300" in toc
    for source in toc_sources(name):
        assert source.is_file() and source.suffix == ".lua", source
assert "## Dependencies: OwlStyle" in (ADDONS / "OwlNameplates/OwlNameplates.toc").read_text()
unit_frames_toc = (ADDONS / "OwlUnitFrames/OwlUnitFrames.toc").read_text()
assert "## Dependencies: OwlStyle" in unit_frames_toc
assert "## SavedVariables: OwlUnitFramesDB" in unit_frames_toc
lua = LuaRuntime()
assert lua.eval("_VERSION") == "Lua 5.1"
lua.execute('CreateFrame = function() error("style must not create game frames") end')
for source in toc_sources("OwlStyle"):
    lua.execute(source.read_text(encoding="utf-8-sig"))
lua.execute('assert(OwlStyle.colors.class.HUNTER[1] == 145/255); assert(OwlStyle.colors.reaction.hostile[1] == 199/255)')
format_number = lua.globals().OwlStyle.FormatNumber
assert format_number is not None, "OwlStyle must provide the common HP number formatter"
for value, expected in (
    (0, "0"), (999, "999"), (999.9, "999"), (1000, "1k"), (1050, "1.1k"), (1200, "1.2k"),
    (15000, "15k"), (999949, "999.9k"), (999950, "1m"), (1000000, "1m"),
    (1200000, "1.2m"), (999949999, "999.9m"), (999950000, "1b"), (1000000000, "1b"),
    (1250000000, "1.3b"), (2147483647, "2.1b"),
    (None, "—"), (float("nan"), "—"), (float("inf"), "—"), (float("-inf"), "—"),
    (-1, "—"), ("1200", "—"),
):
    assert format_number(value) == expected, (value, expected)
for key in ("healthFont", "white", "statusBar", "border"):
    assert isinstance(lua.globals().OwlStyle.media[key], str), key
font = lua.globals().OwlStyle.media.healthFont.replace("\\", "/")
assert font.startswith("Interface/AddOns/OwlStyle/")
font_path = ADDONS / font.removeprefix("Interface/AddOns/")
assert font_path.is_file()
bundled_fonts = {p for p in ADDONS.rglob("*") if p.is_file() and p.suffix.lower() in {".ttf", ".otf", ".woff", ".woff2", ".fon"}}
assert bundled_fonts == {font_path}, "Only the selected font should be bundled"
assert font_path.with_suffix(".txt").is_file(), "The bundled font needs its source and author information"
license_text = (font_path.parent / "OFL.txt").read_text(encoding="utf-8-sig")
assert "Jonas Hecksher" in license_text and "SIL OPEN FONT LICENSE Version 1.1" in license_text, "Bundle Play's copyright and full license"
atlas_path = lua.globals().OwlStyle.media.unitFrameIcons
assert isinstance(atlas_path, str), "OwlStyle must provide the bundled unit-frame atlas"
atlas = ADDONS / atlas_path.replace("\\", "/").removeprefix("Interface/AddOns/")
assert atlas == ADDONS / "OwlStyle/Media/Icons/UnitFrames.tga"
assert atlas.with_suffix(".svg").is_file(), "The atlas must include its editable vector source"
tga = atlas.read_bytes()
id_length, color_map_type, image_type = tga[:3]
width, height, depth, descriptor = unpack_from("<HHBB", tga, 12)
assert (color_map_type, image_type, width, height, depth) == (0, 2, 256, 256, 32)
assert descriptor & 0x0F == 8 and descriptor & 0x10 == 0, "The atlas must preserve alpha and horizontal orientation"
alpha = tga[18 + id_length + 3:18 + id_length + width * height * 4:4]
assert len(alpha) == width * height
rows = [alpha[y * width:(y + 1) * width] for y in range(height)]
if not descriptor & 0x20:
    rows.reverse()
for row in range(4):
    for col in range(4):
        cell = [line[col * 64:(col + 1) * 64] for line in rows[row * 64:(row + 1) * 64]]
        if (row, col) in {(0, 3), (1, 1), (3, 3)}:
            assert not any(any(line) for line in cell), "Unused atlas cells must stay transparent"
            continue
        assert any(any(line) for line in cell), (row, col, "empty icon cell")
        assert not any(cell[0]) and not any(cell[-1]) and all(not line[0] and not line[-1] for line in cell), (
            row, col, "icon cell requires transparent padding")
for key, expected in (("threatGauge", (0, .25, .75, 1)), ("threatNeedle", (.25, .5, .75, 1)),
                      ("targetChevron", (.5, .75, .75, 1))):
    coords = lua.globals().OwlStyle.iconTexCoords[key]
    assert tuple(coords[index] for index in range(1, 5)) == expected, "Artwork must select its own atlas cell"

small_atlas_path = lua.globals().OwlStyle.media.unitFrameIcons32
small_atlas = ADDONS / small_atlas_path.replace("\\", "/").removeprefix("Interface/AddOns/")
assert small_atlas == ADDONS / "OwlStyle/Media/Icons/UnitFrames32.tga" and small_atlas.is_file()
data = small_atlas.read_bytes()
small_width, small_height, depth, descriptor = unpack_from("<HHBB", data, 12)
assert data[1:3] == b"\x00\x02" and (small_width, small_height, depth) == (128, 128, 32)
assert descriptor & 0x0F == 8, "Small icon artwork needs smooth 8-bit alpha"
pixels = data[18 + data[0]:18 + data[0] + small_width * small_height * 4]
assert len(pixels) == small_width * small_height * 4
assert all(pixels[i:i + 3] == b"\xff\xff\xff" for i in range(0, len(pixels), 4)), (
    "Small icon edges must remain white even under transparency")
alpha = pixels[3::4]
rows = [alpha[y * small_width:(y + 1) * small_width] for y in range(small_height)]
if not descriptor & 0x20:
    rows.reverse()
for key in ("leader", "loot"):
    assert lua.globals().OwlStyle.iconTextures[key] == small_atlas_path
    u1, u2, v1, v2 = (lua.globals().OwlStyle.iconTexCoords[key][i] for i in range(1, 5))
    left, right = round(u1 * small_width), round(u2 * small_width)
    top, bottom = round(v1 * small_height), round(v2 * small_height)
    assert right - left == bottom - top == 32
    cell = b"".join(row[left:right] for row in rows[top:bottom])
    assert 255 in cell and any(0 < value < 255 for value in cell), "Both glyphs need solid and antialiased pixels"
for row in range(4):
    for col in range(4):
        if (row, col) not in {(0, 3), (1, 1)}:
            assert not any(any(line[col * 32:(col + 1) * 32]) for line in rows[row * 32:(row + 1) * 32])

bar_atlas_path = lua.globals().OwlStyle.media.unitFrameBar
assert isinstance(bar_atlas_path, str), "OwlStyle must provide the bundled threat bar atlas"
bar_atlas = ADDONS / bar_atlas_path.replace("\\", "/").removeprefix("Interface/AddOns/")
assert bar_atlas == ADDONS / "OwlStyle/Media/Textures/UnitFrameBar.tga"
assert bar_atlas.with_suffix(".svg").is_file(), "The threat atlas must include its editable vector source"
tga = bar_atlas.read_bytes()
id_length, color_map_type, image_type = tga[:3]
width, height, depth, descriptor = unpack_from("<HHBB", tga, 12)
assert (color_map_type, image_type, width, height, depth) == (0, 2, 128, 128, 32)
assert descriptor & 0x0F == 8 and descriptor & 0x10 == 0
pixels = tga[18 + id_length:18 + id_length + width * height * 4]
assert len(pixels) == width * height * 4
assert all(pixels[i:i + 3] == b"\xff\xff\xff" for i in range(0, len(pixels), 4) if pixels[i + 3]), (
    "Visible artwork must be white so native status colors can tint it")
alpha = pixels[3::4]
rows = [alpha[y * width:(y + 1) * width] for y in range(height)]
if not descriptor & 0x20:
    rows.reverse()
assert rows[0][112] == rows[0][127] == rows[15][112] == rows[15][127] == 0
assert rows[8][120] == 255 and min(rows[0][120], rows[8][112]) >= 225, (
    "Rounded artwork needs a solid center and antialiased edges")
assert 0 < rows[48][20] < rows[48][24] < rows[48][32] < rows[48][48] < 255, "The glow needs a soft alpha falloff"
assert not any(rows[0][:96]) and not any(rows[95][:96]), "The glow must fade before the top and bottom atlas edges"
assert all(not line[0] and not line[95] for line in rows[:96]), "The glow must fade before the side atlas edges"
print("PASS: Lua 5.1; three addon packages, dependency declarations, shared number formatting, bundled font and atlases.")
