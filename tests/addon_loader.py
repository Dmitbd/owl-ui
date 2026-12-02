"""Load this project's real TOC-listed Lua in the client dependency order."""
from pathlib import Path

ADDONS = Path(__file__).resolve().parents[1] / "addon"


def toc_sources(name):
    directory = ADDONS / name
    lines = (directory / f"{name}.toc").read_text(encoding="utf-8-sig").splitlines()
    return [directory / line.strip().replace("\\", "/") for line in lines
            if line.strip() and not line.lstrip().startswith("#")]


def load_test_addon(lua, main_override=None, *, name="OwlNameplates"):
    for source in toc_sources("OwlStyle"):
        lua.execute(source.read_text(encoding="utf-8-sig"))
    sources = [Path(main_override)] if main_override else toc_sources(name)
    for source in sources:
        lua.execute(source.read_text(encoding="utf-8-sig"))
