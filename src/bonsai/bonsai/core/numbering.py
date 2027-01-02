# This file was generated with the assistance of an AI coding tool.
"""Plan spatial IFC numbering independently of Blender and IFC I/O."""

import re
from collections import Counter
from collections.abc import Sequence
from ctypes import c_float
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, DecimalException
from math import isfinite

COUNTER_STYLES = ("number", "number_ext", "lower_letter", "upper_letter")
TEXT_FORMATS = {"original": str, "upper": str.upper, "lower": str.lower, "title": str.title}
TEXT_SLICES = ("full", "range", "to_end")


@dataclass(frozen=True)
class NumberingVariable:
    """One part of the number. The parts are joined in order, each as prefix + value + suffix.

    ``count`` is a running counter, ``count(<query>)`` restarts for each value of the query,
    ``<query>.count`` is the ordinal of the query's value, an empty syntax is just the prefix and
    suffix, and anything else is a selector query or format expression whose text is inserted.
    """

    syntax: str
    style: str = "number"
    start: int = 1
    prefix: str = ""
    suffix: str = ""
    text_format: str = "original"
    text_slice: str = "full"
    text_start: int = 1
    text_end: int = 1
    round_to: float = 0.0
    keep_uppercase_letters: bool = False


def parse_syntax(syntax: str) -> tuple[str, str | None]:
    """Return the kind ("text", "count", "restart", "ordinal" or "value") and its selector query."""
    text = syntax.strip()
    if not text:
        return "text", None
    if text == "count":
        return "count", None
    if match := re.fullmatch(r"count\((.+)\)", text):
        return "restart", match[1].strip()
    if (match := re.fullmatch(r"(.+)\.count", text)) and not set("({") & set(match[1]):
        return "ordinal", match[1].strip()
    return "value", text


# Use the IFC class name without the Ifc prefix and number each class separately.
DEFAULT_VARIABLES = (
    NumberingVariable("class", suffix="-", text_slice="to_end", text_start=4),
    NumberingVariable("count(class)"),
)


class OrdinalIndex(int):
    """A ready-made 0-based index for an ordinal query, such as a storey's elevation order."""


@dataclass(frozen=True)
class NumberingItem:
    step_id: int
    global_id: str | None
    ifc_class: str
    position_mm: tuple[float, float, float]
    dimensions_mm: tuple[float, float, float]
    # (kind, query) -> value, resolved by the tool layer; a plain query key applies to every kind.
    # An OrdinalIndex value of an ordinal query is used as the index; other values are numbered in order.
    values: tuple[tuple[object, object], ...] = ()

    def value(self, kind: str, query: str):
        values = dict(self.values)
        fallback = self.ifc_class if query == "class" else None
        return values.get((kind, query), values.get(query, fallback))


@dataclass(frozen=True)
class NumberingOptions:
    axis_order: str = "ZYX"
    directions: tuple[int, int, int] = (1, 1, 1)
    tolerances_mm: tuple[float, float, float] = (1, 1, 1)
    variables: tuple[NumberingVariable, ...] = DEFAULT_VARIABLES

    def __post_init__(self):
        if sorted(self.axis_order) != list("XYZ"):
            raise ValueError("Axis order must contain X, Y and Z once.")
        if len(self.directions) != 3 or any(direction not in (-1, 1) for direction in self.directions):
            raise ValueError("Each axis direction must be 1 or -1.")
        if len(self.tolerances_mm) != 3 or any(not isfinite(n) or n < 0 for n in self.tolerances_mm):
            raise ValueError("Tolerances must be finite and nonnegative.")
        if not self.variables:
            raise ValueError("Add at least one part to the number.")
        for index, variable in enumerate(self.variables, 1):
            if variable.style not in COUNTER_STYLES or variable.text_format not in TEXT_FORMATS:
                raise ValueError(f"Invalid format in row {index}.")
            if variable.text_slice not in TEXT_SLICES or min(variable.text_start, variable.text_end) < 1:
                raise ValueError(f"Invalid character range in row {index}.")
            if variable.text_slice == "range" and variable.text_end < variable.text_start:
                raise ValueError(f"Through must be at least From in row {index}.")
            if not 0 <= variable.round_to <= 3.402823466e38:
                raise ValueError(f"Invalid rounding increment in row {index}.")

    def required_queries(self) -> tuple[tuple[str, str], ...]:
        """(kind, query) pairs whose values the tool layer must supply on each item."""
        pairs = []
        for variable in self.variables:
            kind, query = parse_syntax(variable.syntax)
            if kind in ("restart", "ordinal", "value") and (kind, query) not in pairs:
                pairs.append((kind, query))
        return tuple(pairs)


@dataclass(frozen=True)
class NumberingPlan:
    assignments: tuple[tuple[int, str], ...]
    # Elements without a value for an ordinal variable; they receive "x" in its place.
    missing: tuple[int, ...]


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


def _width(values) -> int:
    return len(str(max((abs(value) for value in values), default=0)))


def _decimal_step(increment: float) -> Decimal:
    # Use the shortest decimal that Blender stores as the same single-precision value.
    if c_float(increment).value == increment:
        for digits in range(1, 10):  # Nine significant digits suffice for a float32 round trip.
            text = f"{increment:.{digits}g}"
            if c_float(float(text)).value == increment:
                return Decimal(text)
    return Decimal(str(increment))


def _round_value(text: str, increment: float) -> str:
    try:
        value = Decimal(text)
        if value.is_finite():
            step = _decimal_step(increment).normalize()
            rounded = (value / step).quantize(Decimal(1), ROUND_HALF_UP) * step
            # Show the increment's decimal places, so 0.1 gives 12.0 as well as 12.3.
            places = Decimal(1).scaleb(min(step.as_tuple().exponent, 0))
            return format(rounded.quantize(places) + 0, "f")
    except DecimalException:
        pass
    return text


def _format_value(value, variable: NumberingVariable) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and variable.round_to:
        return _round_value(str(value), variable.round_to)
    if isinstance(value, str):
        if variable.text_slice != "full":
            end = variable.text_end if variable.text_slice == "range" else None
            value = value[variable.text_start - 1 : end]
        if variable.keep_uppercase_letters:
            if variable.text_slice == "full" and variable.syntax.strip() == "class":
                value = value.removeprefix("Ifc")
            value = "".join(character for character in value if character.isalpha() and character.isupper())
        return TEXT_FORMATS[variable.text_format](value)
    return str(value)


def _column(variable: NumberingVariable, ordered: list[NumberingItem], missing: list[int]) -> list[str]:
    """Render one variable for every ordered item, prefix and suffix included."""
    kind, query = parse_syntax(variable.syntax)
    style = variable.style
    start = variable.start
    if kind == "text":
        return [variable.prefix + variable.suffix] * len(ordered)
    if kind == "value":
        values = [item.value(kind, query) for item in ordered]
        texts = [_format_value(value, variable) for value in values]
    elif kind == "count":
        numbers = [start + index for index in range(len(ordered))]
        width = _width(numbers)
        texts = [format_counter(number, style, width) for number in numbers]
    elif kind == "restart":
        keys = [item.value(kind, query) for item in ordered]
        totals = Counter(keys)
        counts: Counter = Counter()
        texts = []
        for key in keys:
            texts.append(format_counter(start + counts[key], style, _width((start, start + totals[key] - 1))))
            counts[key] += 1
    else:
        seen: dict = {}
        numbers = []
        for item in ordered:
            key = item.value(kind, query)
            if key is None:
                numbers.append(None)
                if item.step_id not in missing:
                    missing.append(item.step_id)
            elif isinstance(key, OrdinalIndex):
                numbers.append(start + key)
            else:
                numbers.append(start + seen.setdefault(key, len(seen)))
        width = _width(number for number in numbers if number is not None)
        texts = ["x" if number is None else format_counter(number, style, width) for number in numbers]
    return [f"{variable.prefix}{text}{variable.suffix}" if text else "" for text in texts]


def plan_numbers(items: Sequence[NumberingItem], options: NumberingOptions) -> NumberingPlan:
    if any(not isfinite(n) for item in items for n in (*item.position_mm, *item.dimensions_mm)):
        raise ValueError("Element positions and dimensions must be finite.")
    if len({item.step_id for item in items}) != len(items):
        raise ValueError("Numbering requires distinct IFC elements.")
    ordered = _ordered(items, options)
    missing: list[int] = []
    columns = [_column(variable, ordered, missing) for variable in options.variables]
    assignments = []
    for index, item in enumerate(ordered):
        rendered = "".join(column[index] for column in columns)
        if not rendered.strip():
            raise ValueError(f"Element #{item.step_id} would receive an empty number.")
        assignments.append((item.step_id, rendered))
    return NumberingPlan(tuple(assignments), tuple(missing))
