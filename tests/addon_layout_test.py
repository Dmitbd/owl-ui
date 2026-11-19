"""Real addon packages, dependency order and resource ownership, on Lua 5.1."""
from pathlib import Path
from lupa.lua51 import LuaRuntime
from addon_loader import ADDONS, toc_sources

assert {p.name for p in ADDONS.iterdir() if p.is_dir()} == {"OwlStyle", "OwlNameplates"}, "only two implemented addons may exist"
for name in ("OwlStyle", "OwlNameplates"):
    toc = (ADDONS / name / f"{name}.toc").read_text(encoding="utf-8-sig")
    assert "## Interface: 30300" in toc
    for source in toc_sources(name):
        assert source.is_file() and source.suffix == ".lua", source
assert "## Dependencies: OwlStyle" in (ADDONS / "OwlNameplates/OwlNameplates.toc").read_text()
lua = LuaRuntime()
assert lua.eval("_VERSION") == "Lua 5.1"
lua.execute('CreateFrame = function() error("style must not create game frames") end')
for source in toc_sources("OwlStyle"):
    lua.execute(source.read_text(encoding="utf-8-sig"))
lua.execute('assert(OwlStyle.colors.class.HUNTER[1] == 145/255); assert(OwlStyle.colors.reaction.hostile[1] == 199/255)')
for key in ("healthFont", "white", "statusBar", "border"):
    assert isinstance(lua.globals().OwlStyle.media[key], str), key
font = lua.globals().OwlStyle.media.healthFont.replace("\\", "/")
assert font.startswith("Interface/AddOns/OwlStyle/")
assert (ADDONS / font.removeprefix("Interface/AddOns/")).is_file()
assert (ADDONS / "OwlStyle/Media/Fonts/OFL.txt").is_file()
print("PASS: Lua 5.1; exactly two real addons, dependency TOCs, style has no frames, bundled font and license.")
