# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
# SPDX-License-Identifier: GPL-3.0-or-later
# This file was generated with the assistance of an AI coding tool.

"""Run directly with Python/unittest, or collect with pytest; Blender is not needed."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

from PIL import Image

# Import the module without executing Bonsai's Blender-dependent package initializers.
BONSAI = Path(__file__).resolve().parents[4]
SPEC = importlib.util.spec_from_file_location("svg_browser", BONSAI / "bonsai/bim/module/drawing/svg_browser.py")
subject = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(subject)

SVG = (
    '<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"'
    ' data-scale="1/4&quot;=1\'-0&quot;" height="100mm" viewBox="0 0 200 100" width="200mm">{}</svg>'
)


class TestPage(unittest.TestCase):
    def test_only_the_root_is_resized(self):
        page = subject.Page(SVG.format('<svg width="5" viewBox="0 0 1 1"/>'), Path.cwd())
        result = page.crop((50.0, 0.0, 100.0, 50.0), (800, 400))
        self.assertEqual(page.view_box, (0, 0, 200, 100))
        self.assertIn('<svg viewBox="50.0 0.0 100.0 50.0" width="800px" height="400px"', result)
        self.assertNotIn("200mm", result)
        self.assertIn('data-scale="1/4&quot;', result)
        self.assertIn('<svg width="5" viewBox="0 0 1 1"/>', result)

    def test_relative_images_become_absolute(self):
        page = subject.Page(
            SVG.format('<image xlink:href="A &amp; B.png"/><use xlink:href="#a"/><image href="data:x"/>'), Path.cwd()
        )
        self.assertIn(f'xlink:href="{Path.cwd().as_uri()}/A%20%26%20B.png"', page.after)
        self.assertIn('<use xlink:href="#a"/>', page.after)
        self.assertIn('<image href="data:x"/>', page.after)

    def test_unusable_view_box(self):
        for source in ("<svg/>", '<svg viewBox="0 0 0 10"/>', "nothing"):
            with self.assertRaises(ValueError):
                subject.Page(source, Path.cwd())


@unittest.skipUnless(subject.find_browser(), "needs an installed browser")
class TestBrowser(unittest.TestCase):
    def setUp(self):
        self.browser = subject.Browser(subject.find_browser())
        self.addCleanup(self.browser.close)

    def render(self, body, rect, size, folder=None):
        result = self.browser.render(subject.Page(SVG.format(body), folder or Path.cwd()), rect, size)
        self.assertEqual((result.rect, result.size), (rect, size))
        pixels = (result.pixels.reshape(size[1], size[0], 4) * 255).round().astype(int)[::-1]
        return lambda x, y: tuple(pixels[y, x][:3])

    def test_a_crop_shows_exactly_that_part(self):
        body = '<rect x="50" y="25" width="50" height="25" fill="#336699"/>'
        for size in ((800, 400), (80, 40)):
            w, h = size
            pixel = self.render(body, (50.0, 25.0, 100.0, 50.0), size)
            self.assertEqual(pixel(0, 0), (0x33, 0x66, 0x99))
            self.assertEqual(pixel(w // 2 - 1, h // 2 - 1), (0x33, 0x66, 0x99))
            self.assertEqual(pixel(w // 2, h // 2 - 1), (255, 255, 255))
            self.assertEqual(pixel(w // 2 - 1, h // 2), (255, 255, 255))

    def test_the_bottom_right_corner_is_not_cut_off(self):
        pixel = self.render(
            '<rect x="198" y="98" width="2" height="2" fill="red"/>', (0.0, 0.0, 200.0, 100.0), (1600, 800)
        )
        self.assertEqual(pixel(1599, 799), (255, 0, 0))

    def test_nested_rules_hsl_and_patterns(self):
        body = (
            "<style><![CDATA[.scale-4 { .cut { fill: url(#p); } }]]></style>"
            '<pattern id="p" width="10" height="10" patternUnits="userSpaceOnUse">'
            '<rect width="10" height="10" fill="hsl(120, 100%, 50%)"/></pattern>'
            '<g class="scale-4"><rect class="cut" width="200" height="100"/></g>'
        )
        self.assertEqual(self.render(body, (0.0, 0.0, 200.0, 100.0), (800, 400))(300, 200), (0, 255, 0))

    def test_scripts_do_not_run_but_local_images_load(self):
        with tempfile.TemporaryDirectory() as folder:
            Image.new("RGB", (4, 4), (0, 0, 255)).save(Path(folder) / "a-underlay.png")
            body = (
                '<image width="200" height="100" preserveAspectRatio="none" xlink:href="a-underlay.png"/>'
                '<rect id="r" width="0" height="100" fill="red"/>'
                '<script>document.getElementById("r").setAttribute("width", "200")</script>'
            )
            pixel = self.render(body, (0.0, 0.0, 200.0, 100.0), (800, 400), Path(folder))
        self.assertEqual(pixel(400, 200), (0, 0, 255))


if __name__ == "__main__":
    unittest.main()
