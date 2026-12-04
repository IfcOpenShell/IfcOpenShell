# This file was generated with the assistance of an AI coding tool.
"""Plan spatial IFC numbering independently of Blender and IFC I/O."""

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from math import isfinite

SYSTEMS = ("number", "number_ext", "lower_letter", "upper_letter")
TOKENS = re.compile(r"\{[ETS]\}|\[T(?:T|F)?\]")


@dataclass(frozen=True)
class NumberingItem:
    step_id: int
    global_id: str | None
    ifc_class: str
    position_mm: tuple[float, float, float]
    dimensions_mm: tuple[float, float, float]
    storey_index: int | None = None


@dataclass(frozen=True)
class NumberingOptions:
    axis_order: str = "ZYX"
    directions: tuple[int, int, int] = (1, 1, 1)
    tolerances_mm: tuple[float, float, float] = (1, 1, 1)
    initial_element_number: int = 1
    initial_type_number: int = 1
    initial_storey_number: int = 0
    element_system: str = "number"
    type_system: str = "number"
    storey_system: str = "number"
    format: str = "E{E}S{S}[T]{T}"

    def __post_init__(self):
        if sorted(self.axis_order) != list("XYZ"):
            raise ValueError("Axis order must contain X, Y and Z once.")
        if len(self.directions) != 3 or any(direction not in (-1, 1) for direction in self.directions):
            raise ValueError("Each axis direction must be 1 or -1.")
        if len(self.tolerances_mm) != 3 or any(not isfinite(n) or n < 0 for n in self.tolerances_mm):
            raise ValueError("Tolerances must be finite and nonnegative.")
        if self.element_system not in SYSTEMS or self.type_system not in SYSTEMS:
            raise ValueError("Invalid element or class numbering system.")
        if self.storey_system not in (*SYSTEMS, "custom"):
            raise ValueError("Invalid storey numbering system.")
        if not self.format.strip():
            raise ValueError("The number format is empty.")


@dataclass(frozen=True)
class NumberingPlan:
    assignments: tuple[tuple[int, str], ...]
    missing_storeys: tuple[int, ...]


def _ordered(items: Sequence[NumberingItem], options: NumberingOptions) -> list[NumberingItem]:
    axes = tuple("XYZ".index(axis) for axis in options.axis_order)

    def order(group: Sequence[NumberingItem], level: int) -> list[NumberingItem]:
        if level == len(axes):
            return sorted(group, key=lambda x: (tuple(x.dimensions_mm[i] for i in axes), x.global_id or "", x.step_id))
        axis = axes[level]
        groups: list[list[NumberingItem]] = []
        for item in sorted(group, key=lambda x: x.position_mm[axis]):
            if (
                not groups
                or item.position_mm[axis] - groups[-1][0].position_mm[axis] > options.tolerances_mm[axis] + 1e-6
            ):
                groups.append([])
            groups[-1].append(item)
        if options.directions[axis] == -1:
            groups.reverse()
        return [item for subgroup in groups for item in order(subgroup, level + 1)]

    return order(items, 0)


def format_counter(value: int, system: str, width: int = 1) -> str:
    absolute = abs(value)
    if absolute and system in ("lower_letter", "upper_letter"):
        letters = []
        while absolute:
            absolute, index = divmod(absolute - 1, 26)
            letters.append(chr(ord("A" if system == "upper_letter" else "a") + index))
        text = "".join(reversed(letters))
    else:
        text = str(absolute).zfill(width if system == "number_ext" else 1)
    return f"({text})" if value < 0 else text


def _width(start: int, count: int) -> int:
    return len(str(max(count, abs(start), abs(start + count - 1))))


def plan_numbers(items: Sequence[NumberingItem], options: NumberingOptions) -> NumberingPlan:
    if any(not isfinite(n) for item in items for n in (*item.position_mm, *item.dimensions_mm)):
        raise ValueError("Element positions and dimensions must be finite.")
    if len({item.step_id for item in items}) != len(items):
        raise ValueError("Numbering requires distinct IFC elements.")
    ordered = _ordered(items, options)
    totals = Counter(item.ifc_class for item in ordered)
    counts: Counter[str] = Counter()
    storeys = {item.storey_index for item in ordered if item.storey_index is not None}
    storey_width = len(str(max([len(storeys), *(abs(i + options.initial_storey_number) for i in storeys)])))
    element_width = _width(options.initial_element_number, len(items))
    assignments = []
    missing = []
    for index, item in enumerate(ordered):
        key = item.ifc_class
        name = key.removeprefix("Ifc")
        layer = item.storey_index
        if layer is None and "{S}" in options.format:
            missing.append(item.step_id)
        replacements = {
            "{E}": format_counter(options.initial_element_number + index, options.element_system, element_width),
            "{T}": format_counter(
                options.initial_type_number + counts[key],
                options.type_system,
                _width(options.initial_type_number, totals[key]),
            ),
            "{S}": "x"
            if layer is None
            else format_counter(layer + options.initial_storey_number, options.storey_system, storey_width),
            "[T]": name[:1],
            "[TT]": "".join(c for c in name if c.isupper()),
            "[TF]": name,
        }
        rendered = TOKENS.sub(lambda match: replacements[match[0]], options.format)
        if not rendered.strip():
            raise ValueError(f"Element #{item.step_id} would receive an empty number.")
        assignments.append((item.step_id, rendered))
        counts[key] += 1
    return NumberingPlan(tuple(assignments), tuple(missing))
