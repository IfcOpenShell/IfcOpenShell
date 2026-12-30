# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
# SPDX-License-Identifier: GPL-3.0-or-later
# This file was generated with the assistance of an AI coding tool.

"""Find out how the SVG of a drawing shows its text, so that the viewport can show it in the same place."""

import os
import re
import shutil
import struct
import subprocess
import sys
from collections.abc import Iterable
from functools import cache
from pathlib import Path
from typing import NamedTuple, Optional

import blf
import bpy
import ifcopenshell.util.element

import bonsai.tool as tool
from bonsai.bim.module.drawing.data import FONT_SIZES, DecoratorData


class TextStyle(NamedTuple):
    font_id: int
    size: float  # In mm on paper.
    middle: float  # From the baseline up, as a fraction of the size.
    top: float


def get_declarations(css: str, classes: Iterable[str]) -> dict[str, str]:
    """Get what a stylesheet says about a text. Only selectors for a tag and its own classes are supported."""
    classes, found = set(classes), {}
    for order, (selectors, body) in enumerate(
        re.findall(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S))
    ):
        weights = []
        for selector in selectors.split(","):
            if match := re.fullmatch(r"(text|tspan|\*)?((?:\.[\w-]+)*)", selector.strip()):
                needed = match[2].split(".")[1:]
                if (match[1] or needed) and classes.issuperset(needed):
                    weights.append((len(needed), match[1] in ("text", "tspan"), order))
        if not weights:
            continue
        for declaration in body.split(";"):
            name, _, value = declaration.partition(":")
            name, weight = name.strip().lower(), max(weights)
            if value and (name not in found or weight >= found[name][0]):
                found[name] = (weight, value.replace("!important", "").strip())
    return {name: value for name, (_, value) in found.items()}


@cache
def get_windows_fonts() -> dict[str, str]:
    import winreg

    result = {}
    folder = Path(os.environ.get("WINDIR", "C:\\Windows"))
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            key = winreg.OpenKey(root, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts")
        except OSError:
            continue
        with key:
            for i in range(winreg.QueryInfoKey(key)[1]):
                name, path, _ = winreg.EnumValue(key, i)
                name = re.sub(r"\s*\((TrueType|OpenType)\)$", "", name).lower()
                if isinstance(path, str):
                    result[name] = str(folder / "Fonts" / path)
    return result


@cache
def find_font(family: str, is_bold: bool, is_italic: bool) -> Optional[str]:
    """Get the file of an installed font, just like a browser would only use fonts that are installed."""
    style = " ".join(["Bold"] * is_bold + ["Italic"] * is_italic)
    if sys.platform == "win32":
        fonts = get_windows_fonts()
        path = fonts.get(f"{family} {style}".strip().lower()) or fonts.get(family.lower())
        return path if path and Path(path).is_file() else None
    if fc_match := shutil.which("fc-match"):
        pattern = family + ":bold" * is_bold + ":italic" * is_italic
        output = subprocess.run([fc_match, "-f", "%{family}|%{file}", pattern], capture_output=True, text=True).stdout
        families, _, path = output.partition("|")
        # It always finds something, even if it isn't the font that was asked for.
        if family.lower() in families.lower().split(","):
            return path
    return None


def read_font_metrics(path: str) -> tuple[float, float]:
    """Get the height of a lowercase x, or 0 if the font doesn't say, and the ascent. Both as a fraction of its size."""
    data = Path(path).read_bytes()
    start = struct.unpack_from(">I", data, 12)[0] if data[:4] == b"ttcf" else 0
    tables = {}
    for i in range(struct.unpack_from(">H", data, start + 4)[0]):
        tag, _, offset, _ = struct.unpack_from(">4sIII", data, start + 12 + i * 16)
        tables[tag] = offset
    size = struct.unpack_from(">H", data, tables[b"head"] + 18)[0]
    if b"OS/2" not in tables:
        return 0.0, struct.unpack_from(">h", data, tables[b"hhea"] + 4)[0] / size
    os2 = tables[b"OS/2"]
    version, selection = struct.unpack_from(">H", data, os2)[0], struct.unpack_from(">H", data, os2 + 62)[0]
    has_typo_metrics = selection & (1 << 7)
    ascent = (
        struct.unpack_from(">h", data, os2 + 68)[0] if has_typo_metrics else struct.unpack_from(">H", data, os2 + 74)[0]
    )
    return (struct.unpack_from(">h", data, os2 + 86)[0] if version >= 2 else 0) / size, ascent / size


@cache
def load_font(path: str) -> Optional[tuple[int, float, float]]:
    font_id = blf.load(path)
    if font_id == -1:
        return None
    try:
        x_height, ascent = read_font_metrics(path)
    except (OSError, KeyError, struct.error):
        return None
    if x_height <= 0:
        blf.size(font_id, 1000)
        x_height = blf.dimensions(font_id, "x")[1] / 1000
    # These are where browsers put the "middle" and "hanging" baselines.
    return font_id, x_height / 2, ascent * 0.8


@cache
def get_advance(font_id: int, character: str, following: str) -> float:
    """Get how far the next character is, as a fraction of the size."""
    blf.size(font_id, 1000)
    return (blf.dimensions(font_id, character + following)[0] - blf.dimensions(font_id, following)[0]) / 1000


def get_positions(font_id: int, text: str) -> list[float]:
    """Get where each character starts, and where the text ends, as a fraction of the size.

    Blender rounds the width of every character to whole pixels, which adds up in a long text.
    """
    positions = [0.0]
    for character, following in zip(text, text[1:] + "x"):
        positions.append(positions[-1] + get_advance(font_id, character, following))
    return positions


@cache
def read_stylesheet(path: str, modified: float) -> str:
    return Path(path).read_text(encoding="utf-8", errors="replace")


def get_stylesheet() -> str:
    drawing = tool.Ifc.get_entity(bpy.context.scene.camera)
    paths = drawing and ifcopenshell.util.element.get_pset(drawing, "EPset_Drawing", "Stylesheet")
    result = []
    for path in (paths or "").split(","):
        path = Path(tool.Ifc.resolve_uri(path.strip())) if path.strip() else None
        if path and path.is_file():
            result.append(read_stylesheet(str(path), path.stat().st_mtime))
    return "\n".join(result)


@cache
def make_style(css: str, classes: tuple[str, ...]) -> Optional[TextStyle]:
    declarations = get_declarations(css, classes)
    size = re.fullmatch(r"([\d.]+)(px)?", declarations.get("font-size", ""))
    if not size:
        return None
    is_bold = declarations.get("font-weight", "") in ("bold", "bolder", "600", "700", "800", "900")
    is_italic = declarations.get("font-style", "") in ("italic", "oblique")
    for family in declarations.get("font-family", "").split(","):
        if (path := find_font(family.strip(" '\""), is_bold, is_italic)) and (font := load_font(path)):
            font_id, middle, top = font
            return TextStyle(font_id, float(size[1]), middle, top)
    return None


def get_text_style(obj: bpy.types.Object, font_size: Optional[float] = None) -> Optional[TextStyle]:
    """Get how an annotation's text looks in the SVG, or None if that can't be known.

    :param font_size: A size that is being edited, and isn't in the IFC yet.
    """
    styles = DecoratorData.data.setdefault("text_style", {})
    key = (obj.name, font_size)
    if key not in styles:
        element = tool.Ifc.get_entity(obj)
        classes = (ifcopenshell.util.element.get_pset(element, "EPset_Annotation", "Classes") or "").split()
        if font_size is not None:
            name = next((n for n, size in FONT_SIZES.items() if abs(size - font_size) < 1e-3), "regular")
            # The regular size is only written if it was there before.
            if name != "regular" or set(classes) & set(FONT_SIZES):
                classes = [c for c in classes if c not in FONT_SIZES] + [name]
        object_type = str(ifcopenshell.util.element.get_predefined_type(element))
        classes += [element.is_a(), object_type, "PredefinedType-" + tool.Drawing.canonicalise_class_name(object_type)]
        styles[key] = make_style(get_stylesheet(), tuple(classes))
    return styles[key]
