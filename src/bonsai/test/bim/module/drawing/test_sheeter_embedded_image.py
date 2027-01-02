# This file was generated with the assistance of an AI coding tool.
import xml.etree.ElementTree as ET

from bonsai.bim.module.drawing.sheeter import SVG, XLINK, SheetBuilder

DATA_URI = "data:image/png;base64," + "A" * 5000

TITLEBLOCK = f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">
  <image xlink:href="{DATA_URI}" x="0" y="0" width="10" height="10"/>
  <image xlink:href="logo.png" x="10" y="0" width="10" height="10"/>
</svg>"""


def test_parse_embedded_svg_keeps_data_uri_images_and_copies_linked_ones(tmp_path):
    layout_dir = tmp_path / "layouts"
    sheets_dir = tmp_path / "sheets"
    layout_dir.mkdir()
    sheets_dir.mkdir()
    (layout_dir / "titleblock.svg").write_text(TITLEBLOCK)
    (layout_dir / "logo.png").write_bytes(b"png")

    builder = SheetBuilder()
    builder.layout_dir = str(layout_dir)
    builder.sheets_dir = str(sheets_dir)
    builder.defs = ET.Element("defs")
    image = ET.Element("image", {f"{XLINK}href": "titleblock.svg", "x": "0", "y": "0", "width": "20", "height": "10"})

    group = builder.parse_embedded_svg(image, {})

    hrefs = [i.attrib[f"{XLINK}href"] for i in group.findall(f"{SVG}image")]
    assert hrefs == [DATA_URI, "logo.png"]
    assert (sheets_dir / "logo.png").read_bytes() == b"png"
