"""Build the approved small icon atlas without changing the SVG geometry.

Build dependencies: Pillow==13.0.0, resvg-py==0.5.0 (not needed by the addon/tests).
Average an 8x render into 32px cells and remove the retired 64px crown/loot cells.
All other cells in UnitFrames.tga are preserved pixel-for-pixel.
"""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET

from PIL import Image
import resvg_py


directory = Path(__file__).resolve().parents[1] / "addon/OwlStyle/Media/Icons"
root = ET.parse(directory / "UnitFrames.svg").getroot()
groups = {node.get("id"): node for node in root}
slots = {"leader": (3, 0), "loot": (1, 1)}

atlas = Image.new("RGBA", (128, 128), (255, 255, 255, 0))
for key, (column, row) in slots.items():
    svg = ET.Element(root.tag, dict(root.attrib))
    svg.set("width", "24")
    svg.set("height", "24")
    svg.set("viewBox", "0 0 24 24")
    group = deepcopy(groups[key])
    group.attrib.pop("transform", None)
    svg.append(group)
    raster = resvg_py.svg_to_bytes(svg_string=ET.tostring(svg, encoding="unicode"), width=256, height=256)
    # Average alpha coverage; white RGB prevents dark transparent-edge fringes.
    coverage = Image.open(BytesIO(raster)).convert("RGBA").getchannel("A")
    coverage = coverage.resize((32, 32), Image.Resampling.BOX)
    cell = Image.new("RGBA", (32, 32), (255, 255, 255, 0))
    cell.putalpha(coverage)
    atlas.paste(cell, (column * 32, row * 32))
atlas.save(directory / "UnitFrames32.tga", compression=None)

main = Image.open(directory / "UnitFrames.tga").convert("RGBA")
empty = Image.new("RGBA", (64, 64), (255, 255, 255, 0))
for column, row in slots.values():
    main.paste(empty, (column * 64, row * 64))
main.save(directory / "UnitFrames.tga", compression=None)
print("Built UnitFrames32.tga; removed retired 64px crown/loot cells from UnitFrames.tga")
