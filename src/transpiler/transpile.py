# This file was generated with the assistance of an AI coding tool.
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Small AST pattern matcher; target-language knowledge lives in the selected YAML rules."""

import argparse
import ast
import collections
import copy
import importlib.util
import json
import re
import sys
from pathlib import Path

import mypy_types
import yaml
from jinja2 import Environment, StrictUndefined, pass_context

PACKAGE = Path(__file__).parent.parent / "ifcopenshell-python" / "ifcopenshell"


def match(pattern, value, captures):
    if isinstance(pattern, str) and pattern.startswith("$"):
        key = pattern[1:]
        if key in captures:
            describe = lambda v: ast.dump(v) if isinstance(v, ast.AST) else repr(v)
            return describe(value) == describe(captures[key])
        captures[key] = value
        return True
    if isinstance(pattern, dict):
        return isinstance(value, ast.AST) and all(
            type(value).__name__ == expected
            if key == "node"
            else hasattr(value, key) and match(expected, getattr(value, key), captures)
            for key, expected in pattern.items()
        )
    if isinstance(pattern, list):
        return (
            isinstance(value, list)
            and len(pattern) == len(value)
            and all(match(p, v, captures) for p, v in zip(pattern, value))
        )
    return pattern == value


def module_name(path, package=PACKAGE):
    """Python module path relative to ifcopenshell, e.g. util.unit or api.root.create_entity."""
    return ".".join(path.relative_to(package).with_suffix("").parts)


def build_index(package=PACKAGE):
    """Top-level functions and module data of ifcopenshell.util and ifcopenshell.api, by qualified name."""
    index = {}
    for path in sorted([*package.glob("util/*.py"), *package.glob("api/*/*.py")]):
        if path.stem == "__init__":
            continue
        name = module_name(path, package)
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                index[f"{name}.{node.name}"] = node
                # Usecases are re-exported by their package: ifcopenshell.api.root.create_entity.
                if name.startswith("api.") and node.name == path.stem:
                    index[f"{name.rsplit('.', 1)[0]}.{node.name}"] = node
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                    if isinstance(target, ast.Name):
                        index[f"{name}.{target.id}"] = None
            elif isinstance(node, ast.ClassDef):
                # Classes are constructed with `new`; NamedTuples and TypedDicts are not classes in TS.
                special = any(ast.unparse(b).endswith(("NamedTuple", "TypedDict")) for b in node.bases)
                index[f"{name}.{node.name}"] = None if special else node
    return index


def list_constants(package=PACKAGE):
    """Module-level names of util and api assigned once, to a list literal (NP_XY = [0, 1]), by qualified name."""
    names = set()
    for path in sorted([*package.glob("util/*.py"), *package.glob("api/*/*.py")]):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        assigned = collections.Counter(
            t.id for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)
        )
        module = module_name(path, package)
        names |= {
            f"{module}.{n.targets[0].id}"
            for n in tree.body
            if isinstance(n, ast.Assign)
            and len(n.targets) == 1
            and isinstance(n.targets[0], ast.Name)
            and isinstance(n.value, ast.List)
            and assigned[n.targets[0].id] == 1
        }
    return names


TYPE_NAMES = {"Union", "Optional", "tuple", "list", "dict", "set", "Literal", "Callable", "Sequence", "Iterable", "Any"}


def is_type(node):
    """Whether a module-level value is a type expression (an implicit type alias)."""
    if isinstance(node, ast.Subscript):
        return (
            isinstance(node.value, ast.Name)
            and node.value.id in TYPE_NAMES
            or ast.unparse(node.value) in ("npt.NDArray", "NDArray", "np.ndarray", "numpy.ndarray")
        )
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return all(
            is_type(n) or is_type_name(n) or isinstance(n, ast.Constant) and n.value is None
            for n in (node.left, node.right)
        )
    return False


def is_type_name(node):
    """A bare type used in a union: builtins and ifcopenshell classes."""
    if isinstance(node, ast.Name):
        return node.id in {
            "float",
            "int",
            "str",
            "bool",
            "bytes",
            "object",
            "dict",
            "list",
            "set",
            "tuple",
            "entity_instance",
        }
    return isinstance(node, ast.Attribute) and node.attr in {"entity_instance", "file"}


def is_dataclass(node):
    return any(
        ast.unparse(d.func if isinstance(d, ast.Call) else d) in ("dataclass", "dataclasses.dataclass")
        for d in node.decorator_list
    )


def static_classmethods(tree):
    """Classmethods become static methods whose `cls` is the class itself (`this` in a TS static method)."""
    for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
        for method in [m for m in cls.body if isinstance(m, ast.FunctionDef)]:
            if any(ast.unparse(d) == "classmethod" for d in method.decorator_list) and method.args.args:
                first = method.args.args[0].arg
                method.args.args = method.args.args[1:]
                method.decorator_list = [
                    ast.Name("staticmethod", ast.Load()) if ast.unparse(d) == "classmethod" else d
                    for d in method.decorator_list
                ]
                for node in ast.walk(method):
                    if isinstance(node, ast.Name) and node.id == first:
                        node.id = cls.name


def untyped_overloads(tree):
    """Implementations of @overload functions return any: their union return type is narrowed per call in Python."""
    for body in [tree.body] + [n.body for n in tree.body if isinstance(n, ast.ClassDef)]:
        overloaded = {
            n.name
            for n in body
            if isinstance(n, ast.FunctionDef)
            and any(ast.unparse(d) in ("overload", "typing.overload") for d in n.decorator_list)
        }
        for n in body:
            if isinstance(n, ast.FunctionDef) and n.name in overloaded:
                n.returns = None


def mark_checked_reads(tree):
    """Mark `isinstance(v, float)` tests (alone or in an `and`) whose branch reads `v` as `reads_checked`."""
    for node in ast.walk(tree):
        if not isinstance(node, (ast.If, ast.IfExp)):
            continue
        test = node.test
        tests = test.values if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And) else [test]
        body = node.body if isinstance(node.body, list) else [node.body]
        for call in tests:
            if not (isinstance(call, ast.Call) and ast.unparse(call.func) == "isinstance" and len(call.args) == 2):
                continue
            kinds = call.args[1].elts if isinstance(call.args[1], ast.Tuple) else [call.args[1]]
            if not any(isinstance(k, ast.Name) and k.id == "float" for k in kinds):
                continue
            checked = ast.unparse(call.args[0])
            if any(ast.unparse(n) == checked for b in body for n in ast.walk(b) if isinstance(n, ast.expr)):
                call.reads_checked = True


def annotated_numbers(tree):
    """ids of the expressions that a float or int annotation types: in `x: float = d["k"] / 2`, d["k"] is a
    number even where its own type is not known (a value of a dict[str, Any]); so is each later read of x."""
    found = set()

    def operands(node):
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            operands(node.left)
            operands(node.right)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            operands(node.operand)
        else:
            found.add(id(node))

    for node in ast.walk(tree):
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.value, (ast.BinOp, ast.UnaryOp))
            and ast.unparse(node.annotation) in ("float", "int")
        ):
            operands(node.value)
    # A local declared `x: float` stays a number where mypy gives Any (after `x = d["k"]` with d a dict[str, Any]).
    for function in ast.walk(tree):
        if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
            declared = {
                n.target.id
                for n in ast.walk(function)
                if isinstance(n, ast.AnnAssign)
                and isinstance(n.target, ast.Name)
                and ast.unparse(n.annotation) in ("float", "int")
            }
            found |= {
                id(n)
                for n in ast.walk(function)
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id in declared
            }
    return found


def flatten_type_checking(body):
    """Module statements with `if TYPE_CHECKING:` blocks (imports and type aliases) inlined; their else branches dropped."""
    return [
        statement
        for node in body
        for statement in (
            node.body
            if isinstance(node, ast.If) and isinstance(node.test, ast.Name) and node.test.id == "TYPE_CHECKING"
            else [node]
        )
    ]


def drop_native_fallbacks(tree, names):
    """Keep only the native call of `if hasattr(x, name): ... return ...` for a function in `names`: the statements
    after the guard are Python code for older builds of the native library, which the target build is not."""

    def visit(block):
        for index, statement in enumerate(block):
            test = statement.test if isinstance(statement, ast.If) else None
            if (
                isinstance(test, ast.Call)
                and isinstance(test.func, ast.Name)
                and test.func.id == "hasattr"
                and len(test.args) == 2
                and isinstance(test.args[1], ast.Constant)
                and test.args[1].value in names
                and not statement.orelse
                and isinstance(statement.body[-1], ast.Return)
            ):
                block[index:] = statement.body
                break
        for statement in block:
            for field in ("body", "orelse", "finalbody"):
                visit(getattr(statement, field, []))
            for handler in getattr(statement, "handlers", []):
                visit(handler.body)

    visit(tree.body)


def own_statements(function):
    """The nodes of a function, without those of the functions and lambdas nested in it."""
    pending = list(ast.iter_child_nodes(function))
    while pending:
        node = pending.pop()
        yield node
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            pending.extend(ast.iter_child_nodes(node))


def value_path(node):
    """Key of a dict value in symbols: `d[]` for d[k], d.get(k) and d.setdefault(k, v); `d[][]` one level down."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self":
        return f"self.{node.attr}"
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in ("get", "setdefault", "pop")
    ):
        inner = value_path(node.func.value)
        return f"{inner}[]" if inner else None
    if isinstance(node, ast.Subscript):
        inner = value_path(node.value)
        return f"{inner}[]" if inner else None
    return None


def camel(name):
    """snake_case to camelCase; CONSTANT_CASE and leading underscores are kept, and a double underscore inside
    keeps one, so that a_0__5 and a_0_5 stay different names."""
    stripped = name.lstrip("_")
    if not stripped or stripped.upper() == stripped:
        return name
    core = stripped.rstrip("_")  # Trailing underscores are dropped (__init__ is __init).
    head, *rest = core.split("_")
    return (
        name[: len(name) - len(stripped)]
        + head
        + "".join(part[:1].upper() + part[1:] if part else "_" for part in rest)
    )


COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


def declaration_sites(function):
    """Where each local of a function can be declared, rather than at the top of the function.

    Maps a name to "const" or "let" for an assignment, to ("for", keyword) for a loop target and to
    None for a name only comprehensions use. A name qualifies when that binding is its first use and
    every other use follows it in the same block, or is inside the loop.
    """
    uses, stores = collections.defaultdict(set), collections.Counter()
    for name in ast.walk(function):
        if isinstance(name, ast.Name):
            uses[name.id].add(id(name))
            stores[name.id] += isinstance(name.ctx, ast.Store)
    sites = {}

    def names_in(nodes, name):
        return {id(n) for node in nodes for n in ast.walk(node) if isinstance(n, ast.Name) and n.id == name}

    def visit(block):
        for index, statement in enumerate(block):
            if isinstance(statement, (ast.FunctionDef, ast.ClassDef)):
                continue
            if (
                isinstance(statement, ast.Assign)
                and len(statement.targets) == 1
                and isinstance(statement.targets[0], ast.Name)
            ):
                target = statement.targets[0]
                if target.id not in sites and uses[target.id] <= names_in(block[index + 1 :], target.id) | {id(target)}:
                    sites[target.id] = "const" if stores[target.id] == 1 else "let"
            elif isinstance(statement, ast.For) and not statement.orelse:
                targets = statement.target.elts if isinstance(statement.target, ast.Tuple) else [statement.target]
                if all(isinstance(t, ast.Name) and uses[t.id] <= names_in([statement], t.id) for t in targets):
                    keyword = "let" if any(stores[t.id] > 1 for t in targets) else "const"
                    sites.update({t.id: ("for", keyword) for t in targets})
            for field in ("body", "orelse", "finalbody"):
                visit(getattr(statement, field, []))
            for handler in getattr(statement, "handlers", []):
                visit(handler.body)

    visit(function.body)
    inside = {id(n) for node in ast.walk(function) if isinstance(node, COMPREHENSIONS) for n in ast.walk(node)}
    for node in ast.walk(function):
        if isinstance(node, COMPREHENSIONS):
            for generator in node.generators:
                for target in ast.walk(generator.target):
                    if isinstance(target, ast.Name) and uses[target.id] <= inside:
                        sites.setdefault(target.id, None)
    return sites


# str methods that no other value the generated code handles has.
TEXT_METHODS = {
    "upper",
    "lower",
    "strip",
    "lstrip",
    "rstrip",
    "startswith",
    "endswith",
    "split",
    "splitlines",
    "capitalize",
    "title",
    "isdigit",
    "zfill",
}


def attribute_kinds():
    """IFC attribute names whose declarations in all schemas have one kind: entity, string, number, boolean, array."""
    attributes = json.loads((Path(__file__).parent / "attributes.json").read_text(encoding="utf-8"))
    kinds = {}
    for name, entry in attributes.items():
        found = {"array" if isinstance(t, list) else t for t in entry["types"]}
        if len(found) == 1:
            kinds[name] = found.pop()
        elif found <= {"entity", "string", "number", "boolean"}:
            kinds[name] = "scalar"  # Truthiness and equality are the same for these kinds in JS.
    return kinds


# A format specification: [[fill]align][sign][0][width][,][.precision][type]. A nested replacement field
# ({} in str.format, {expression} in an f-string) is marked as \x01index\x01.
FORMAT_SPEC = re.compile(
    r"(?:(?P<fill>.)?(?P<align>[<>^=]))?(?P<sign>[+ -])?(?P<zero>0)?(?P<width>\d+|\x01\d+\x01)?(?P<comma>,)?"
    r"(?:\.(?P<precision>\d+|\x01\d+\x01))?(?P<type>[dfF%xXsg])?"
)


def format_field(value, spec, nested=()):
    """TS code that formats the TS expression `value` as Python's format(value, spec) does.

    Only the specifications with one obvious TS spelling are supported; others make the function a stub.
    """
    if not spec:
        return value
    match = FORMAT_SPEC.fullmatch(spec)
    groups = match.groupdict() if match else {}
    if not match or groups["sign"] or groups["align"] in ("^", "="):
        unsupported(f"format specification {spec!r}")

    def part(text):
        return nested[int(text[1:-1])] if text and text.startswith("\x01") else text

    kind, precision, width = groups["type"] or "", part(groups["precision"]), part(groups["width"])
    if kind in ("f", "F"):
        number = lambda v: f"{v}.toFixed({precision or 6})"
    elif kind == "%":
        number = lambda v: f'({v} * 100).toFixed({precision or 6}) + "%"'
    elif kind in ("x", "X"):
        number = lambda v: f"{v}.toString(16)" + (".toUpperCase()" if kind == "X" else "")
    elif kind == "d" or kind == "" and groups["comma"]:
        number = lambda v: f"String({v})"
    elif kind == "g":
        # Six significant digits (or the precision), no trailing zeros; an exponent below 1e-4 or from 1e6.
        digits = precision or 6
        number = lambda v: (
            f"((v: number) => {{ const t = Number(v.toPrecision({digits})); const e = t === 0 ? 0 : Math.floor(Math.log10(Math.abs(t))); "
            f'return e < -4 || e >= {digits} ? t.toExponential().replace(/e([+-])(\\d)$/, "e$10$2") : String(t); }})({v})'
        )
    elif kind == "s" and not groups["zero"]:
        number = None
    else:
        unsupported(f"format specification {spec!r}")
    if number is None:
        text = f"String({value})" + (f".slice(0, {precision})" if precision else "")
        if not width:
            return text
        fill = json.dumps(groups["fill"] or " ")
        return f"{text}.{'padStart' if groups['align'] == '>' else 'padEnd'}({width}, {fill})"
    if precision and kind in ("d", "x", "X"):
        unsupported(f"format specification {spec!r}")
    if groups["comma"]:
        if kind not in ("", "d", "f", "F"):
            unsupported(f"format specification {spec!r}")
        # Thousands separated by commas in the integer part, as Python's , option.
        inner = number
        number = lambda v: (
            f'{inner(v)}.replace(/^(-?\\d+)/, (m: string) => m.replace(/\\B(?=(\\d{{3}})+(?!\\d))/g, ","))'
        )
    if not width:
        return number(value)
    if groups["zero"] and not groups["align"]:
        # Python puts the zeros after the sign.
        return (
            f'((v: number) => (v < 0 ? "-" : "") + {number("Math.abs(v)")}.padStart({width} - (v < 0 ? 1 : 0), "0"))'
            f"({value})"
        )
    fill = json.dumps(groups["fill"] or " ")
    return f"{number(value)}.{'padEnd' if groups['align'] == '<' else 'padStart'}({width}, {fill})"


def template_text(text):
    """Literal text in a TS template literal."""
    return text.replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${")


def flag_names(node):
    """The names of the re flags in an expression such as re.I | re.M."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return flag_names(node.left) + flag_names(node.right)
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "re":
        if node.attr in ("I", "IGNORECASE", "M", "MULTILINE", "S", "DOTALL"):
            return [node.attr]
    if isinstance(node, ast.Constant) and node.value == 0:
        return []
    unsupported(f"re flags {ast.unparse(node)}")


# Python regex syntax that JS RegExp does not have, or has with another meaning.
PYTHON_ONLY_REGEX = re.compile(r"\\[AZ]|\(\?[aiLmsux]|\(\?>|\(\?\(|\\[0-7]{3}")


STRFTIME_FIELDS = {
    "d": 'String(d.day).padStart(2, "0")',
    "m": 'String(d.month).padStart(2, "0")',
    "y": 'String(d.year % 100).padStart(2, "0")',
    "Y": 'String(d.year).padStart(4, "0")',
    "H": 'String(d.hour).padStart(2, "0")',
    "M": 'String(d.minute).padStart(2, "0")',
    "S": 'String(d.second).padStart(2, "0")',
    "j": 'String(d.dayOfYear).padStart(3, "0")',
}


def strftime_template(text):
    """A template literal of a strftime format on a Temporal value `d`; None for a format with other codes."""
    parts = re.split(r"(%.)", text)
    out = ""
    for part in parts:
        if part.startswith("%") and len(part) == 2:
            if part == "%%":
                out += "%"
            elif part[1] in STRFTIME_FIELDS:
                out += "${" + STRFTIME_FIELDS[part[1]] + "}"
            else:
                return None
        else:
            out += part.replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${")
    return "`" + out + "`"


def js_regex(pattern, prefix="", suffix=""):
    """The body of a JS regex literal for a Python pattern, with named groups in JS syntax."""
    if PYTHON_ONLY_REGEX.search(pattern):
        unsupported(f"regex syntax that JS does not have: {pattern!r}")
    body = re.sub(r"\(\?P<(\w+)>", r"(?<\1>", pattern)
    body = re.sub(r"\(\?P=(\w+)\)", r"\\k<\1>", body)
    body = re.sub(r"(?<!\\)/", r"\\/", body)
    return f"{prefix}(?:{body}){suffix}" if prefix or suffix else body


def regex_groups(pattern):
    """The number of groups of a Python pattern."""
    return re.compile(pattern).groups


def js_replacement(text):
    """A re.sub replacement as a String.replace replacement: \\1 and \\g<name> become $1 and $<name>."""
    text = text.replace("$", "$$")
    text = re.sub(r"\\g<(\d+)>|\\(\d+)", lambda m: "$" + (m[1] or m[2]), text)
    return re.sub(r"\\g<(\w+)>", r"$<\1>", text)


def unsupported(reason):
    """Make the function that a rule renders a stub, with this reason."""
    raise ValueError(reason)


class Transpiler:
    def __init__(self, rules, index=None, precomputed=None, types=None):
        self.types = types or {}
        self.annotated_numbers = set()
        self.rules = yaml.safe_load(Path(rules).read_text(encoding="utf-8"))
        self.settings = self.rules.get("settings", {})
        # The kind of each IFC attribute name, when all its declarations in the schemas have one kind.
        self.rules["attribute_kinds"] = attribute_kinds()
        # The version of this checkout, for ifcopenshell.version.
        self.rules["ifcopenshell_version"] = (PACKAGE.parents[2] / "VERSION").read_text(encoding="utf-8").strip()
        # LALR grammars become Lark.js parsers, which generate.py makes with lark-js.
        self.rules["lark_js"] = importlib.util.find_spec("larkjs") is not None
        self.grammars = {}
        self.index = index or {}
        self.precomputed = precomputed or {}
        self.module = None
        self.root = ""
        self.source_path = None
        self.scope = {}
        self.depth = 0
        self.unsupported = []
        self.functions = {}
        self.classes = {}
        self.current_class = None
        self.current_top = None  # The top-level function or class being translated.
        self.current_function = None  # The function or method being emitted (nested functions are part of it).
        self.function_stack = []  # The functions being emitted, innermost last.
        self.measuring = set()  # ids of the nodes whose kind ndim() is asking for.
        self.assigning = set()  # Locals whose assigned kinds are being computed.
        self.symbols = {}
        self.aliases = {}
        self.imports = {}
        self.import_aliases = {}
        self.runtime_names = {}
        self.imported_modules = set()
        self.type_aliases = {}
        self.reassigned = set()
        self.typed_dicts = set()
        self.nested = {}
        self.globals = set()
        self.shadowed = set()
        self.return_annotation = None
        self.generator = False
        self.loops = []
        self.module_imports = set()
        self.declared = []
        self.list_names = set()
        self.list_constants = list_constants()
        self.env = Environment(undefined=StrictUndefined, keep_trailing_newline=True)
        self.cache = {}
        self.env.tests["startswith"] = lambda value, prefix: str(value).startswith(prefix)
        self.env.tests["ellipsis"] = lambda value: isinstance(value, ast.Constant) and value.value is Ellipsis
        self.env.tests["newaxis"] = self.is_newaxis
        self.env.filters.update(
            emit=self.emit,
            wrapper_class=self.wrapper_class,
            emit_in=self.emit_in,
            formatted=self.formatted,
            is_cast_declaration=self.is_cast_declaration,
            js_regex=js_regex,
            regex_groups=regex_groups,
            js_replacement=js_replacement,
            flag_names=flag_names,
            # Characters of a regex character class, escaped where they have a meaning there.
            regex_class=lambda text: "".join("\\" + c if c in "\\]^-/" else c for c in text),
            format_text=self.format_text,
            strftime=strftime_template,
            type=lambda n: self.emit(n, "types"),
            kind=self.kind,
            element_kind=self.element_kind,
            inferred_return=self.inferred_return,
            nullable=self.nullable,
            returns_kind=self.returns_kind,
            condition=lambda n: self.emit(n, context="condition"),
            mapkey=self.mapkey,
            np_args=self.np_args,
            np_index=self.np_index,
            ndim=self.ndim,
            nd=self.nd,
            nda=lambda node: self.nd(node, scalars=True),
            np_new=self.np_new,
            np_store=self.np_store,
            is_mask=self.is_mask,
            np_items=self.np_items,
            np_dtype=self.np_dtype,
            iterable=lambda n: self.emit(n, context="iterable"),
            literal=json.dumps,
            unsupported=unsupported,
            lark_parser=self.lark_parser,
            is_generator=self.is_generator,
            source=lambda n: ast.unparse(n.func if isinstance(n, ast.Call) else n),
            path=value_path,
            code=ast.unparse,
            module_alias=lambda name: self.import_aliases.get(name),
            camel=camel,
            is_type=is_type,
            ident=self.ident,
            resolve=self.resolve,
            defining_module=self.defining_module,
            signature=self.signature,
            bind=self.bind,
            is_dataclass_name=lambda name: name in self.classes and is_dataclass(self.classes[name]),
            runtime_path=self.runtime_path,
            alias_value=self.alias_value,
            api_run=self.api_run,
            is_class=self.is_class,
            is_static=self.is_static,
            # Context-dependent, so Jinja does not constant-fold it into a cached template.
            use=pass_context(lambda _, module, alias=None: self.use(module, alias)),
        )

    def compiled(self, source, expression=False):
        """Rule templates and conditions are compiled once."""
        key = (source, expression)
        if key not in self.cache:
            self.cache[key] = self.env.compile_expression(source) if expression else self.env.from_string(source)
        return self.cache[key]

    def render(self, template, captures):
        return self.compiled(template).render(self.context(captures))

    def context(self, captures):
        return dict(
            self.rules,
            functions=self.functions,
            classes=self.classes,
            current_class=self.current_class,
            symbols=self.symbols,
            aliases=self.aliases,
            this_module=self.module,
            root=self.root,
            source_path=self.source_path,
            module_globals=self.globals,
            shadowed=self.shadowed,
            scope=self.scope,
            return_annotation=self.return_annotation,
            generator=self.generator,
            break_label=self.loops[-1] if self.loops else None,
            declared=self.declared,
            runtime_names=self.runtime_names,
            reassigned=self.reassigned,
            typed_dicts=self.typed_dicts,
            list_names=self.list_names,
            list_constants=self.list_constants,
            # An operator on a value of unknown type may act on an array or a date in this module.
            unknown_operands=bool(self.imported_modules & set(self.rules.get("unknown_operand_modules", ()))),
            imported_modules=self.module_imports,
            **captures,
        )

    def api_run(self, call):
        """`ifcopenshell.api.run("package.usecase", file, **settings)` as a direct call of the usecase, or None."""
        package, _, usecase = call.args[0].value.partition(".")
        if f"api.{package}.{usecase}" not in self.index:
            return None
        api = ast.Attribute(value=ast.Name("ifcopenshell", ast.Load()), attr="api", ctx=ast.Load())
        func = ast.Attribute(value=ast.Attribute(value=api, attr=package, ctx=ast.Load()), attr=usecase, ctx=ast.Load())
        return ast.Call(func=func, args=call.args[1:], keywords=call.keywords, lineno=call.lineno)

    def alias_value(self, node):
        """The type expression a module-level type alias (`MatrixType = npt.NDArray[...]`) names, or None."""
        if not isinstance(node, (ast.Name, ast.Attribute)):
            return None
        qualified = self.resolve(node)
        if not qualified:
            return None
        module, name = qualified.rsplit(".", 1)
        if module not in self.type_aliases:
            path = PACKAGE.joinpath(*module.split(".")).with_suffix(".py")
            tree = ast.parse(path.read_text(encoding="utf-8")) if path.exists() else ast.Module(body=[])
            self.type_aliases[module] = {
                n.targets[0].id: n.value
                for n in flatten_type_checking(tree.body)
                if isinstance(n, ast.Assign)
                and len(n.targets) == 1
                and isinstance(n.targets[0], ast.Name)
                and is_type(n.value)
            }
        return self.type_aliases[module].get(name)

    def runtime_path(self, node):
        """{"module", "parts"} of a name or attribute chain rooted at an import of a runtime module, or None."""
        parts = []
        while isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
        if not isinstance(node, ast.Name) or node.id in self.shadowed or node.id not in self.runtime_names:
            return None
        module, member = self.runtime_names[node.id]
        return {"module": module, "parts": ([member] if member else []) + parts[::-1]}

    def resolve(self, node):
        """Qualified name (relative to ifcopenshell) of a module-level function or value, or None."""
        if isinstance(node, ast.Name):
            if node.id in self.shadowed:
                return None
            if node.id in self.import_aliases:
                return self.import_aliases[node.id]
            if node.id in self.globals and self.module:
                return f"{self.module}.{node.id}"
            return None
        parts = []
        while isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
        if not isinstance(node, ast.Name) or node.id in self.shadowed:
            return None
        root = self.import_aliases.get(node.id, "" if node.id == "ifcopenshell" else None)
        if root is None:
            return None
        qualified = ".".join(filter(None, [root, *reversed(parts)]))
        return qualified if qualified in self.index or qualified.rsplit(".", 1)[0] in self.packages() else None

    def packages(self):
        return {name.rsplit(".", 1)[0] for name in self.index}

    def method(self, class_name, name):
        """A method of a module class (or ClassDef), with its self parameter removed."""
        cls = class_name if isinstance(class_name, ast.ClassDef) else self.classes[class_name]
        if (
            name == "__init__"
            and is_dataclass(cls)
            and not any(isinstance(i, ast.FunctionDef) and i.name == name for i in cls.body)
        ):
            # The generated constructor: fields without defaults are required, in order.
            fields = [i for i in cls.body if isinstance(i, ast.AnnAssign) and isinstance(i.target, ast.Name)]
            required = [f for f in fields if f.value is None]
            optional = [f for f in fields if f.value is not None]
            arguments = ast.arguments(
                posonlyargs=[],
                args=[ast.arg(f.target.id, f.annotation) for f in required + optional],
                vararg=None,
                kwonlyargs=[],
                kw_defaults=[],
                kwarg=None,
                defaults=[f.value for f in optional],
            )
            return ast.FunctionDef(name="__init__", args=arguments, body=[], decorator_list=[], returns=None)
        for item in cls.body:
            if isinstance(item, ast.FunctionDef) and item.name == name:
                if any(ast.unparse(d) == "staticmethod" for d in item.decorator_list):
                    return item
                method = copy.copy(item)
                method.args = copy.copy(item.args)
                method.args.args = item.args.args[1:]
                return method
        return None

    def signature(self, node):
        """FunctionDef of a resolvable callee: local, a method of a module class, or in the index."""
        if isinstance(node, ast.Name) and node.id in self.nested:
            return self.nested[node.id]
        if isinstance(node, ast.Name) and node.id in self.functions and node.id not in self.shadowed:
            return self.functions[node.id]
        if isinstance(node, ast.Name) and node.id in self.classes and node.id not in self.shadowed:
            return self.method(node.id, "__init__")
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            owner = self.current_class if node.value.id == "self" else None
            kind = self.symbols.get(node.value.id, "")
            if owner is None and kind.startswith("class:"):
                owner = kind.removeprefix("class:")
            if owner in self.classes:
                return self.method(owner, node.attr)
            if isinstance(self.index.get(owner), ast.ClassDef):
                return self.method(self.index[owner], node.attr)
        if isinstance(node, ast.Attribute) and value_path(node.value) and value_path(node.value).startswith("self."):
            # self.builder.extrude(...) for an attribute annotated with a util or api class.
            owner = self.symbols.get(value_path(node.value), "").removeprefix("class:")
            if isinstance(self.index.get(owner), ast.ClassDef):
                return self.method(self.index[owner], node.attr)
            if owner in self.classes:
                return self.method(owner, node.attr)
        qualified = self.resolve(node)
        found = self.index.get(qualified) if qualified else None
        if isinstance(found, ast.ClassDef):
            return self.method(found, "__init__") or ast.FunctionDef(
                name="__init__",
                args=ast.arguments([], [], None, [], [], None, []),
                body=[],
                decorator_list=[],
                returns=None,
            )
        return found

    def is_static(self, node):
        """Whether a callee is `self.method` for a static method of the current class."""
        if not (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self"):
            return False
        cls = self.classes.get(self.current_class)
        return cls is not None and any(
            isinstance(i, ast.FunctionDef)
            and i.name == node.attr
            and any(ast.unparse(d) == "staticmethod" for d in i.decorator_list)
            for i in cls.body
        )

    def is_class(self, node):
        """Whether a callee is a class of another util or api module."""
        qualified = self.resolve(node)
        return isinstance(self.index.get(qualified), ast.ClassDef) if qualified else False

    def bind(self, call, function):
        """Bind call arguments to parameters with Python semantics.

        Returns {"positional": [arg nodes for required parameters], "options": [(name, node)],
        "error": reason or None}. Parameters with defaults and keyword-only parameters are options.
        """
        parameters = function.args.posonlyargs + function.args.args
        required = parameters[: len(parameters) - len(function.args.defaults)]
        positional, options = [], []
        if function.args.vararg and not function.args.defaults and not function.args.kwonlyargs and not call.keywords:
            # def f(a, *args): every argument is positional; starred ones are spread.
            if len(call.args) < len(parameters) or any(
                isinstance(a, ast.Starred) for a in call.args[: len(parameters)]
            ):
                return {"positional": [], "options": [], "error": "variadic call"}
            return {"positional": list(call.args), "options": [], "error": None}
        starred = [a for a in call.args if isinstance(a, ast.Starred)]
        if (
            starred == call.args[-1:]
            and not function.args.vararg
            and not call.keywords
            and len(call.args) > len(required)
        ):
            # f(a, *rest): rest fills the optional parameters after a, as an options object built at runtime.
            head = call.args[:-1]
            fields = self.named_fields(starred[0].value)
            if fields and len(head) + len(fields) <= len(parameters):
                # A named tuple: its fields, in order, are the next arguments (f(x, *parameters)).
                value = starred[0].value
                return self.bind(
                    ast.Call(call.func, head + [ast.Attribute(value, f, ast.Load()) for f in fields], []), function
                )
            names = [ast.Constant(p.arg) for p in parameters[len(head) :]]
            spread = ast.Call(
                ast.Name("__positional_options__", ast.Load()), [ast.List(names, ast.Load()), starred[0].value], []
            )
            result = self.bind(ast.Call(call.func, head, []), function)
            if result["error"] is None:
                result["options"].append((None, spread))
            return result
        if (
            starred
            and starred == call.args[-1:]
            and len(parameters) == len(required)
            and not function.args.vararg
            and not function.args.kwonlyargs
            and not call.keywords
        ):
            # f(*xy) for def f(x, y): the starred value fills the remaining parameters, as a tuple of that length.
            head = call.args[:-1]
            count = ast.Constant(len(required) - len(head))
            return {
                "positional": head
                + [
                    ast.Starred(
                        ast.Call(ast.Name("__fixed_tuple__", ast.Load()), [starred[0].value, count], []), ast.Load()
                    )
                ],
                "options": [],
                "error": None,
            }
        if (
            starred
            and starred == call.args[-1:]
            and call.keywords
            and not function.args.vararg
            and len(call.args) - 1 < len(required)
        ):
            # f(*xy, k=v) for def f(x, y, k=0): the starred value fills the remaining required parameters.
            head = call.args[:-1]
            missing = [ast.Name(f"__starred{i}__", ast.Load()) for i in range(len(required) - len(head))]
            result = self.bind(ast.Call(call.func, head + missing, call.keywords), function)
            if result["error"] is None:
                count = ast.Constant(len(missing))
                fixed = ast.Starred(
                    ast.Call(ast.Name("__fixed_tuple__", ast.Load()), [starred[0].value, count], []), ast.Load()
                )
                result["positional"] = result["positional"][: len(head)] + [fixed]
            return result
        if function.args.vararg or starred:
            return {"positional": [], "options": [], "error": "variadic call"}
        if len(call.args) > len(parameters):
            return {"positional": [], "options": [], "error": "too many arguments"}
        given = dict(zip((p.arg for p in parameters), call.args))
        # f(**d, k=v): d's keys are Python names; at runtime they become the camelCase option keys.
        splats = [k.value for k in call.keywords if k.arg is None]
        for keyword in call.keywords:
            if keyword.arg == "should_run_listeners" and "should_run_listeners" not in [
                a.arg for a in parameters + function.args.kwonlyargs
            ]:
                continue  # Accepted by ifcopenshell.api's wrapper, not by the usecase; there are no listeners in TS.
            if keyword.arg is not None:
                given[keyword.arg] = keyword.value
        from_splat = []
        for parameter in required:
            if parameter.arg not in given:
                # A required parameter only d can supply is read from d, which must be a plain name (read twice).
                if len(splats) == 1 and isinstance(splats[0], ast.Name):
                    positional.append(ast.Subscript(splats[0], ast.Constant(parameter.arg), ast.Load()))
                    from_splat.append(parameter.arg)
                    continue
                return {"positional": [], "options": [], "error": f"missing {parameter.arg}"}
            positional.append(given.pop(parameter.arg))
        optional = [p.arg for p in parameters[len(required) :]] + [a.arg for a in function.args.kwonlyargs]
        for name in optional:
            if name in given:
                options.append((name, given.pop(name)))
        if given and not function.args.kwarg:
            return {"positional": [], "options": [], "error": f"unknown argument {next(iter(given))}"}
        options += list(given.items())
        for splat in splats:
            names = ast.List([ast.Constant(n) for n in from_splat], ast.Load())
            options.append((None, ast.Call(ast.Name("__kwargs__", ast.Load()), [splat, names], [])))
        return {"positional": positional, "options": options, "error": None}

    @staticmethod
    def is_generator(function):
        """Whether a function body yields, ignoring nested functions and lambdas."""
        pending = list(function.body)
        while pending:
            node = pending.pop()
            if isinstance(node, (ast.Yield, ast.YieldFrom)):
                return True
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                pending.extend(ast.iter_child_nodes(node))
        return False

    def defining_module(self, qualified):
        """Module that defines a qualified function: an API usecase's own file rather than its package."""
        module, name = qualified.rsplit(".", 1)
        return f"{module}.{name}" if f"{module}.{name}.{name}" in self.index else module

    def foreign_names(self, tree):
        """Names bound by imports of modules other than ifcopenshell, which generated code drops."""
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names |= {
                    (a.asname or a.name).split(".")[0] for a in node.names if not a.name.startswith("ifcopenshell")
                }
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and not node.module.startswith("ifcopenshell"):
                supported = set(self.rules.get("type_only_modules", ())) | set(self.rules.get("supported_modules", ()))
                if node.module not in supported:
                    names |= {a.asname or a.name for a in node.names}
        return names - set(self.rules.get("supported_modules", ())) - set(self.runtime_names)

    def formatted(self, node):
        """TS code of an f-string replacement field: its value, conversion and format specification."""
        value = self.emit(node.value)
        if node.conversion in (ord("r"), ord("a")):
            # In messages: text in quotes, other values as text (not Python's repr).
            value = f"JSON.stringify({value})" if self.kind(node.value) == "string" else f"String({value})"
        elif node.conversion == ord("s"):
            value = f"String({value})"
        if node.format_spec is None:
            return value
        spec, nested = "", []
        for item in node.format_spec.values:
            if isinstance(item, ast.Constant):
                spec += item.value
            else:
                spec += f"\x01{len(nested)}\x01"
                nested.append(self.formatted(item))
        return format_field(value, spec, nested)

    def format_text(self, text, args, keywords):
        """`text.format(...)` as a TS template literal, with the format specifications of its fields."""
        import string

        positional = [self.emit(a) for a in args]
        named = {k.arg: self.emit(k.value) for k in keywords if k.arg}
        if len(named) != len(keywords) or any(isinstance(a, ast.Starred) for a in args):
            unsupported("str.format() with unpacked arguments")
        counter = iter(range(len(positional) + 1))

        def field(name):
            if name == "":
                index = next(counter)
                if index >= len(positional):
                    unsupported("str.format() with fewer arguments than fields")
                return positional[index]
            if name.isdigit() and int(name) < len(positional):
                return positional[int(name)]
            if name in named:
                return named[name]
            unsupported(f"str.format() field {name!r}")

        out = "`"
        for literal, name, spec, conversion in string.Formatter().parse(text):
            out += template_text(literal)
            if name is None:
                continue
            value = field(name)
            if conversion in ("r", "a"):
                value = f"String({value})"  # In messages: the value as text (not Python's repr).
            elif conversion == "s":
                value = f"String({value})"
            nested = []
            for _, inner, _, _ in string.Formatter().parse(spec or ""):
                if inner is not None:
                    nested.append(field(inner))
            marked = re.sub(r"\{[^{}]*\}", lambda m, c=iter(range(len(nested))): f"\x01{next(c)}\x01", spec or "")
            out += "${" + format_field(value, marked, nested) + "}"
        return out + "`"

    def emit_in(self, node, context):
        """Emit a node in a context; with method_stubs, a method that cannot be translated becomes a stub."""
        if context != "member" or not isinstance(node, ast.FunctionDef) or not self.settings.get("method_stubs"):
            return self.emit(node, context=context)
        imports = dict(self.imports)
        try:
            self.check_foreign(node, self.foreign)
            return self.emit(node, context=context)
        except Exception as error:
            reason = str(error) if isinstance(error, ValueError) else f"{type(error).__name__}: {error}"
            name = f"{self.current_class}.{node.name}"
            self.unsupported.append(f"{name}: {reason}")
            self.imports = imports  # Drop imports only the failed method needed.
            static = "staticmethod" in [ast.unparse(d) for d in node.decorator_list]
            return self.render(
                self.rules["unsupported_method"],
                {"name": name, "method": node.name, "reason": reason, "static": static},
            )

    def check_foreign(self, node, foreign):
        """Reject code that uses a dropped import, rather than emit a reference that fails at runtime."""
        bound = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        # isinstance(x, datetime.date) is translated without the module.
        type_positions = {
            id(n)
            for call in ast.walk(node)
            if isinstance(call, ast.Call)
            and isinstance(call.func, ast.Name)
            and call.func.id == "isinstance"
            and len(call.args) == 2
            for n in ast.walk(call.args[1])
        }
        # Annotations become TS types, so modules used only there are not needed at runtime.
        annotations = [n.annotation for n in ast.walk(node) if isinstance(n, (ast.arg, ast.AnnAssign)) and n.annotation]
        annotations += [n.returns for n in ast.walk(node) if isinstance(n, ast.FunctionDef) and n.returns]
        type_positions |= {id(n) for annotation in annotations for n in ast.walk(annotation)}
        # Calls that a rule writes inline, without the module (np.isclose of numbers, for example).
        type_positions |= {
            id(call.func.value)
            for call in ast.walk(node)
            if isinstance(call, ast.Call)
            and isinstance(call.func, ast.Attribute)
            and ast.unparse(call.func) in self.rules.get("inline_numpy", ())
        }
        for name in ast.walk(node):
            if id(name) in type_positions:
                continue
            if isinstance(name, ast.Name) and isinstance(name.ctx, ast.Load) and name.id in foreign - bound:
                raise ValueError(f"No rules rule at line {name.lineno}: uses module {name.id}")
            if (
                isinstance(name, ast.Name)
                and isinstance(name.ctx, ast.Load)
                and name.id in self.unavailable.keys() - bound
            ):
                raise ValueError(f"uses {name.id}, a module value that is not translated: {self.unavailable[name.id]}")

    def annotate(self, name, annotation, values_only=False):
        """Record the kind of an annotated name, and of its values (`name[]`) for dict[K, V]."""
        if not values_only:
            self.symbols[name] = self.emit(annotation, "annotation_kinds")
        if (
            isinstance(annotation, ast.Subscript)
            and isinstance(annotation.value, ast.Name)
            and annotation.value.id in ("dict", "defaultdict")
            and isinstance(annotation.slice, ast.Tuple)
        ):
            self.annotate(f"{name}[]", annotation.slice.elts[1])

    def lark_parser(self, grammar):
        """Name the Lark.js parser of this grammar, which generate.py writes next to the module."""
        name = f"{self.module.split('.')[-1]}_grammar{len(self.grammars)}"
        self.grammars[name] = grammar.value
        return self.use(f"!{name}", camel(name))

    def use(self, qualified_module, alias=None):
        """Record an import of another module and return its local alias."""
        alias = alias or qualified_module.replace(".", "_")
        if qualified_module != self.module:
            self.imports[qualified_module] = alias
        return alias

    def emit(self, node, mode="rules", context="expression"):
        if isinstance(node, list):
            return "\n".join(filter(None, (self.emit(n, mode) for n in node)))
        if mode == "rules" and isinstance(node, ast.FunctionDef) and (text := self.cached(node)) is not None:
            return text
        for rule in self.rules[mode]:
            if rule.get("context", "expression") != context:
                continue
            captures = {"node": node, "top_level": self.depth == 0}
            if match(rule["input"], node, captures) and all(
                isinstance(captures[name], ast.Name) and self.scope.get(captures[name].id) == expected
                for name, expected in rule.get("where", {}).items()
            ):
                if "when" in rule and not self.compiled(rule["when"], expression=True)(**self.context(captures)):
                    continue
                if isinstance(node, (ast.FunctionDef, ast.Lambda)):
                    # Binding discovery is shared by targets; declaration syntax remains in YAML.
                    bindings = {
                        n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
                    }
                    # Names this function declares nonlocal or global refer to the enclosing scope's variable. A
                    # nonlocal of a nested function names a variable of this one, which this one declares.
                    bindings -= {
                        name
                        for n in own_statements(node)
                        if isinstance(n, (ast.Nonlocal, ast.Global))
                        for name in n.names
                    }
                    nested = {n.name for n in ast.walk(node) if isinstance(n, ast.FunctionDef) and n is not node}
                    arguments = node.args
                    parameters = {
                        a.arg
                        for a in arguments.posonlyargs
                        + arguments.args
                        + arguments.kwonlyargs
                        + [a for a in (arguments.vararg, arguments.kwarg) if a]
                    }
                    captures["locals"] = sorted(bindings - parameters - set(self.declared))
                    previous = self.shadowed
                    self.shadowed = previous | bindings | parameters | nested
                    # Functions defined inside this one, for binding calls to them.
                    outer_nested = self.nested
                    self.nested = {
                        **{k: v for k, v in outer_nested.items() if k not in bindings | parameters},
                        **{n.name: n for n in ast.walk(node) if isinstance(n, ast.FunctionDef) and n is not node},
                    }
                outer_class = self.current_class
                outer_function = self.current_function
                if isinstance(node, ast.FunctionDef) and outer_function is None:
                    self.current_function = node
                if isinstance(node, ast.FunctionDef):
                    self.function_stack.append(node)
                outer_generator = self.generator
                outer_return = self.return_annotation
                loop = isinstance(node, (ast.For, ast.While))
                if loop:
                    # A loop with an else clause is a labelled block; break leaves the block.
                    captures["label"] = f"loop{node.lineno}" if node.orelse else None
                    self.loops.append(captures["label"])
                elif isinstance(node, (ast.FunctionDef, ast.Lambda)):
                    outer_loops, self.loops = self.loops, []
                if isinstance(node, ast.ClassDef):
                    self.current_class = node.name
                if isinstance(node, (ast.FunctionDef, ast.Lambda)):
                    self.generator = isinstance(node, ast.FunctionDef) and self.is_generator(node)
                    # The return annotation of the function whose body is emitted (nested functions have their own).
                    self.return_annotation = node.returns if isinstance(node, ast.FunctionDef) else None
                self.depth += 1
                try:
                    output = self.render(rule["output"], captures)
                    if isinstance(node, ast.FunctionDef) and self.settings.get("inline_locals"):
                        output = self.inline_locals(output, node, captures["locals"])
                    return output
                finally:
                    self.depth -= 1
                    self.current_class = outer_class
                    self.current_function = outer_function
                    if isinstance(node, ast.FunctionDef):
                        self.function_stack.pop()
                    self.generator = outer_generator
                    self.return_annotation = outer_return
                    if loop:
                        self.loops.pop()
                    elif isinstance(node, (ast.FunctionDef, ast.Lambda)):
                        self.loops = outer_loops
                    if isinstance(node, (ast.FunctionDef, ast.Lambda)):
                        self.shadowed = previous
                        self.nested = outer_nested
        code = ast.unparse(node) if isinstance(node, ast.AST) else repr(node)
        raise ValueError(f"No {mode} rule at line {getattr(node, 'lineno', '?')}: {code[:180]}")

    def proven(self, node):
        """[kind, nullable] of an expression, from mypy_types; None if it is not proven."""
        if not self.settings.get("proven_types") or getattr(node, "lineno", None) is None:
            return None
        position = f"{node.lineno}:{node.col_offset}:{node.end_lineno}:{node.end_col_offset}"
        return self.types.get(self.module, {}).get(position)

    def wrapper_class(self, node):
        """The ifcopenshell_wrapper class of an expression (triangulation, for example), from mypy_types, or None."""
        if not self.settings.get("proven_types") or getattr(node, "lineno", None) is None:
            return None
        position = f"{node.lineno}:{node.col_offset}:{node.end_lineno}:{node.end_col_offset}:class"
        return (self.types.get(self.module, {}).get(position) or [None])[0]

    def named_fields(self, node):
        """The fields of the named tuple that an expression is, in order, from mypy_types; None if it is not one."""
        if not self.settings.get("proven_types") or getattr(node, "lineno", None) is None:
            return None
        position = f"{node.lineno}:{node.col_offset}:{node.end_lineno}:{node.end_col_offset}:fields"
        return (self.types.get(self.module, {}).get(position) or [None])[0]

    def returns_kind(self, node):
        """The kind of what a call of a callable value returns, from mypy_types; "unknown" if it is not proven."""
        if not self.settings.get("proven_types") or getattr(node, "lineno", None) is None:
            return "unknown"
        position = f"{node.lineno}:{node.col_offset}:{node.end_lineno}:{node.end_col_offset}:returns"
        return (self.types.get(self.module, {}).get(position) or ["unknown"])[0]

    def ndim(self, node):
        """The number of dimensions of a numpy value (0 for a number), or None when it is not known: from a
        shape in its mypy type, from the `dimensions` rules, or from the values assigned to a local."""
        if self.settings.get("proven_types") and getattr(node, "lineno", None) is not None:
            position = f"{node.lineno}:{node.col_offset}:{node.end_lineno}:{node.end_col_offset}:ndim"
            if proven := self.types.get(self.module, {}).get(position):
                return proven[0]
        proven = self.proven(node)
        if proven and proven[0] in ("number", "boolean") or isinstance(node, ast.Constant):
            return 0
        # A number by inference (scale * factor). kind() of an item (v[i]) asks ndim() of the item: `measuring`
        # stops that loop.
        # A comparison is a boolean for mypy also when it compares arrays: the dimensions rules decide.
        if id(node) not in self.measuring and not isinstance(node, ast.Compare):
            self.measuring.add(id(node))
            try:
                if self.kind(node) in ("number", "boolean"):
                    return 0
            finally:
                self.measuring.discard(id(node))
        found = self.emit(node, "dimensions")
        if found != "unknown":
            return int(found)
        if isinstance(node, ast.Name):
            if generator := self.comprehension_binding(node):
                row = self.iterated_ndim(generator.target, generator.iter, node.id)
                return row - 1 if row else None
            return self.assigned_ndim(node.id)
        return None

    def comprehension_binding(self, node):
        """The generator of the innermost comprehension that binds a name read inside it: a comprehension
        variable is local to its comprehension in Python 3."""
        found = None
        for n in ast.walk(self.local_scope()) if self.local_scope() is not None else ():
            if isinstance(n, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)) and any(
                m is node for m in ast.walk(n)
            ):
                for generator in n.generators:
                    if any(isinstance(t, ast.Name) and t.id == node.id for t in ast.walk(generator.target)):
                        found = generator  # ast.walk visits outer comprehensions first.
        return found

    def local_scope(self, name=None):
        """The function whose locals a name is looked up in: the innermost function being emitted that binds
        it (a nested function reads the others from its enclosing one), the function or method being emitted
        (not the other methods of its class), or the top-level statement."""
        if name is not None:
            for function in reversed(self.function_stack):
                if self.parameter(name, function) or any(
                    isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Store)
                    for n in ast.walk(function)
                ):
                    return function
        return self.current_function or self.current_top

    def parameter(self, name, function=None):
        """Whether a name is a parameter of a function (by default, of the one whose locals it is in)."""
        function = function or (self.local_scope(name) if self.function_stack else None)
        if function is None or not isinstance(function, (ast.FunctionDef, ast.Lambda)):
            return name in self.scope
        arguments = function.args
        return name in {a.arg for a in arguments.posonlyargs + arguments.args + arguments.kwonlyargs}

    def assigned_ndim(self, name):
        """The dimensions of a local bound only by plain assignments whose values agree on them."""
        if self.parameter(name) or name in self.assigning or self.local_scope(name) is None:
            return None
        values, rows = [], []
        for n in ast.walk(self.local_scope(name)):
            if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets):
                if len(n.targets) != 1:
                    return None
                values.append(n.value)
            elif isinstance(n, ast.NamedExpr) and n.target.id == name:
                values.append(n.value)
            elif isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name) and n.target.id == name:
                if n.op.__class__.__name__ == "MatMult":
                    return None  # Element-wise operators keep the dimensions of the array; @ may not.
            elif isinstance(n, ast.For) and (row := self.iterated_ndim(n.target, n.iter, name)):
                rows.append(row)
            elif (
                isinstance(n, ast.Assign)
                and len(n.targets) == 1
                and isinstance(n.targets[0], ast.Tuple)
                and isinstance(n.value, ast.Tuple)
                and len(n.targets[0].elts) == len(n.value.elts)
                and any(isinstance(t, ast.Name) and t.id == name for t in n.targets[0].elts)
            ):
                # v0, v1 = m[i], m[j]: each name takes its value.
                for t, v in zip(n.targets[0].elts, n.value.elts):
                    if isinstance(t, ast.Name) and t.id == name:
                        values.append(v)
                    elif any(isinstance(m, ast.Name) and m.id == name for m in ast.walk(t)):
                        return None
            elif (
                isinstance(n, ast.Assign)
                and len(n.targets) == 1
                and isinstance(n.targets[0], ast.Tuple)
                and any(isinstance(t, ast.Name) and t.id == name for t in n.targets[0].elts)
            ):
                # v0, v1, v2 = vertices[:3]: rows of an array.
                if self.kind(n.value) != "ndarray" or not (row := self.ndim(n.value)):
                    return None
                rows.append(row)
            elif isinstance(n, (ast.AnnAssign, ast.For, ast.withitem)):
                target = getattr(n, "target", None) or getattr(n, "optional_vars", None)
                if any(isinstance(t, ast.Name) and t.id == name for t in ast.walk(target or ast.Pass())):
                    return None
            elif isinstance(n, ast.arg) and n.arg == name:
                return None
        if not values and not rows:
            return None

        # x = np.abs(x), x = x / n, x = x[::-1]: an update of the array keeps its dimensions (an index of it,
        # other than slices, does not).
        def update(v):
            if isinstance(v, ast.Subscript):
                items = v.slice.elts if isinstance(v.slice, ast.Tuple) else [v.slice]
                return (
                    isinstance(v.value, ast.Name)
                    and v.value.id == name
                    and all(isinstance(i, ast.Slice) for i in items)
                )
            return any(isinstance(n, ast.Name) and n.id == name for n in ast.walk(v))

        updates = [v for v in values if update(v)]
        # x = None: an Optional array keeps the dimensions of its arrays.
        values = [v for v in values if not (isinstance(v, ast.Constant) and v.value is None)]
        values = [v for v in values if v not in updates] or ([] if rows else values)
        self.assigning.add(name)
        try:
            found = {self.ndim(v) for v in values} | {row - 1 for row in rows}
        finally:
            self.assigning.discard(name)
        return found.pop() if len(found) == 1 else None

    def numpy_rows(self, node):
        """Whether a name is only bound to numpy arrays by unpacking (rows of an array, or a tuple of arrays) or
        by iterating the rows of an array."""
        name = node.id
        if generator := self.comprehension_binding(node):
            return (self.iterated_ndim(generator.target, generator.iter, name) or 0) >= 2
        if self.parameter(name) or self.local_scope(name) is None:
            return False
        found = False
        for n in ast.walk(self.local_scope(name)):
            if isinstance(n, ast.For) and any(isinstance(t, ast.Name) and t.id == name for t in ast.walk(n.target)):
                if not self.iterated_ndim(n.target, n.iter, name) or self.iterated_ndim(n.target, n.iter, name) < 2:
                    return False
                found = True
            elif isinstance(n, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == name for target in n.targets for t in ast.walk(target)
            ):
                unpacked = len(n.targets) == 1 and isinstance(n.targets[0], ast.Tuple)
                paired = (
                    unpacked
                    and isinstance(n.value, ast.Tuple)
                    and len(n.value.elts) == len(n.targets[0].elts)
                    and all(
                        self.kind(v) == "ndarray"
                        for t, v in zip(n.targets[0].elts, n.value.elts)
                        if isinstance(t, ast.Name) and t.id == name
                    )
                )  # v0, v1 = m[i], m[j]
                if not paired and not (unpacked and self.kind(n.value) == "ndarray" and (self.ndim(n.value) or 0) >= 2):
                    return False
                found = True
        return found

    def iterated_ndim(self, target, iterable, name):
        """The dimensions of the array whose rows a loop gives to `name` (for row in m, for a, b in zip(m, n)),
        or None: a row has one dimension less."""
        if isinstance(target, ast.Name) and target.id == name:
            pairs = [(target, iterable)]
        elif (
            isinstance(target, ast.Tuple)
            and isinstance(iterable, ast.Call)
            and isinstance(iterable.func, ast.Name)
            and iterable.func.id == "zip"
            and len(target.elts) == len(iterable.args)
        ):
            pairs = list(zip(target.elts, iterable.args))
        else:
            return None
        for item, values in pairs:
            # The rows of an array, or the items of a list of arrays or of a nested sequence.
            if isinstance(item, ast.Name) and item.id == name and self.kind(values) in ("ndarray", "array", "sequence"):
                ndim = self.ndim(values)
                return ndim if ndim else None
        return None

    def nd(self, node, scalars=False):
        """An argument of a numpy-ts function: numpy-ts takes NDArrays only, where numpy also takes lists, so
        a value that is not an array becomes one with np.asarray (which keeps an NDArray as it is). Numbers
        stay numbers where numpy-ts takes them (the second operand), unless `scalars`. A list of arrays is
        stacked: np.asarray reads numbers only."""
        code = self.emit(node)
        kind = self.kind(node)
        if kind == "ndarray" or not scalars and kind in ("number", "boolean"):
            return code
        np_ = self.use("npm:numpy-ts", "np")
        items = node.elts if isinstance(node, (ast.List, ast.Tuple)) else None
        if items and any(self.kind(i) == "ndarray" for i in items):
            return f"{np_}.stack([{', '.join(self.nd(i) for i in items)}])"
        if items is None and (self.element_kind(node) == "ndarray" or (self.ndim(node) or 0) >= 2):
            # Rows that may be NDArrays (np.asarray reads nested lists of numbers only).
            return f"{np_}.stack(Array.from<any, any>({code}, (row: any) => {np_}.asarray(row)))"
        if self.numbers_only(node):
            return f"{np_}.asarray({code})"
        return f"{self.use('helpers.ndarray', 'ndarray')}.asarray({code})"

    def numbers_only(self, node):
        """Whether a value is a number or a list of numbers (of any depth), which numpy-ts reads as numpy does.
        Other values may hold arrays in a list: helpers/ndarray reads those."""
        if self.kind(node) in ("number", "boolean"):
            return True
        if isinstance(node, (ast.List, ast.Tuple)):
            return all(self.numbers_only(i) for i in node.elts)
        return self.ndim(node) == 1 and self.element_kind(node) == "number"

    def np_new(self, node, dtype):
        """np.array(value, dtype) and np.asarray(value, dtype): a new array with that dtype."""
        np_ = self.use("npm:numpy-ts", "np")
        if self.kind(node) == "ndarray":
            return f"{self.emit(node)}.astype({dtype})"
        if self.numbers_only(node):
            return f"({np_}.array({self.emit(node)}, {dtype}) as {np_}.NDArray)"
        return f"{self.use('helpers.ndarray', 'ndarray')}.array({self.emit(node)}, {dtype})"

    def kind(self, node):
        proven = self.proven(node)
        if proven and proven[0] != "object":
            return proven[0]
        # "object" only says that the value is always true: the rules may know more (a path, a Lark tree).
        inferred = self.emit(node, "inference")
        if inferred == "unknown" and isinstance(node, ast.Name):
            inferred = self.assigned_kind(node.id)
        if inferred == "unknown" and isinstance(node, ast.Name):
            inferred = self.loop_kind(node.id)
        if inferred == "unknown" and isinstance(node, ast.Name) and self.numpy_rows(node):
            inferred = "ndarray"  # v0, v1 = m[:2] or for row in m: rows of a numpy array.
        if inferred == "unknown" and id(node) in self.annotated_numbers:
            return "number"
        if inferred == "unknown" and self.settings.get("proven_types") and getattr(node, "lineno", None) is not None:
            # An item of a declared Sequence[Sequence[float]] that mypy narrowed to list[Any]: the shape of the
            # declared type says that it is a number.
            position = f"{node.lineno}:{node.col_offset}:{node.end_lineno}:{node.end_col_offset}:ndim"
            if (self.types.get(self.module, {}).get(position) or [None])[0] == 0:
                return "number"
        return "object" if proven and inferred == "unknown" else inferred

    CASTS = ("as_named_type", "as_type_declaration", "as_simple_type")

    def is_cast_declaration(self, node):
        """Whether a declaration is the result of an explicit cast (as_named_type(), ...), so that
        declared_type() exists on its TS type: directly, or through a local only bound to casts."""

        def cast(value):
            return (
                isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute) and value.func.attr in self.CASTS
            )

        if cast(node):
            return True
        if not isinstance(node, ast.Name) or self.local_scope(node.id) is None:
            return False
        values = [
            n.value
            for n in ast.walk(self.local_scope(node.id))
            if isinstance(n, (ast.Assign, ast.NamedExpr))
            and any(
                isinstance(t, ast.Name) and t.id == node.id
                for t in (n.targets if isinstance(n, ast.Assign) else [n.target])
            )
        ]
        return bool(values) and all(cast(v) for v in values)

    def assigned_kind(self, name):
        """The kind of a local that is only bound by plain assignments, when all their values have one kind."""
        if self.parameter(name) or name in self.assigning or self.local_scope(name) is None:
            return "unknown"
        values = []
        for n in ast.walk(self.local_scope(name)):
            if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets):
                if len(n.targets) != 1:
                    return "unknown"
                values.append(n.value)
            elif isinstance(n, ast.NamedExpr) and n.target.id == name:
                values.append(n.value)
            elif isinstance(n, (ast.AugAssign, ast.AnnAssign, ast.For, ast.comprehension, ast.withitem)):
                target = getattr(n, "target", None) or getattr(n, "optional_vars", None)
                if any(isinstance(t, ast.Name) and t.id == name for t in ast.walk(target or ast.Pass())):
                    return "unknown"
            elif isinstance(n, ast.arg) and n.arg == name:
                return "unknown"
        if not values:
            return "unknown"
        self.assigning.add(name)
        try:
            kinds = {self.kind(v) for v in values}
        finally:
            self.assigning.discard(name)
        scalar_like = {"entity", "string", "number", "boolean", "attribute", "scalar"}
        if not kinds <= scalar_like:
            return "unknown"
        if len(kinds) == 1:
            return kinds.pop()
        # Mixed kinds whose truthiness is the same in Python and JS.
        return "attribute" if "attribute" in kinds else "scalar"

    def inferred_return(self, callee):
        """The kind of what a function of this module with no return annotation returns, from the kinds
        that mypy proves for its return values; unknown when they differ or are not proven."""
        if not isinstance(callee, ast.Name) or callee.id not in self.functions or callee.id in self.shadowed:
            return "unknown"
        function = self.functions[callee.id]
        if function.returns is not None:
            return "unknown"
        kinds = set()
        for node in ast.walk(function):
            if isinstance(node, ast.Return) and node.value is not None:
                if isinstance(node.value, ast.Constant) and node.value.value is None:
                    continue
                proven = self.proven(node.value)
                if isinstance(node.value, ast.Constant):
                    value = node.value.value
                    kinds.add(
                        "string" if isinstance(value, str) else "boolean" if isinstance(value, bool) else "number"
                    )
                else:
                    kinds.add(proven[0] if proven else "unknown")
        return kinds.pop() if len(kinds) == 1 else "unknown"

    def loop_kind(self, name):
        """The kind of a local that only one for loop binds: the kind of the items it iterates over."""
        scope = self.local_scope(name)
        if self.parameter(name) or scope is None or name in self.assigning:
            return "unknown"
        loops = []
        for n in ast.walk(scope):
            bound = (
                n.targets
                if isinstance(n, ast.Assign)
                else [n.target]
                if isinstance(n, (ast.AugAssign, ast.AnnAssign, ast.For, ast.NamedExpr, ast.comprehension))
                else []
            )
            if any(isinstance(t, ast.Name) and t.id == name for b in bound for t in ast.walk(b)):
                if not (isinstance(n, ast.For) and isinstance(n.target, ast.Name)):
                    return "unknown"
                loops.append(n)
        if len(loops) != 1:
            return "unknown"
        self.assigning.add(name)
        try:
            kind = self.element_kind(loops[0].iter)
        finally:
            self.assigning.discard(name)
        return kind if kind in ("entity", "string", "number", "boolean", "attribute", "scalar") else "unknown"

    def local_list_kind(self, name):
        """The kind of the items of a local list that the current function builds from a list display or a
        comprehension and then appends or inserts items to: the one kind that all of them have, else unknown."""
        function = self.function_stack[-1] if self.function_stack else None
        if function is None or name in self.scope:
            return "unknown"
        kinds = set()
        for n in ast.walk(function):
            if isinstance(n, (ast.AugAssign, ast.AnnAssign, ast.For, ast.NamedExpr)) and any(
                isinstance(t, ast.Name) and t.id == name for t in ast.walk(n.target)
            ):
                return "unknown"
            if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets):
                if len(n.targets) != 1 or not isinstance(n.value, (ast.List, ast.ListComp)):
                    return "unknown"
                kinds.add(self.element_kind(n.value))
            elif (
                isinstance(n, ast.Call)
                and isinstance(n.func, ast.Attribute)
                and isinstance(n.func.value, ast.Name)
                and n.func.value.id == name
                and n.func.attr in ("append", "insert")
                and n.args
            ):
                kinds.add(self.kind(n.args[-1]))
        return kinds.pop() if len(kinds) == 1 else "unknown"

    def element_kind(self, node):
        """The kind of the elements of a list, tuple, set or comprehension; unknown when they differ."""
        if isinstance(node, (ast.ListComp, ast.GeneratorExp, ast.SetComp)):
            return self.kind(node.elt)
        # file.by_type(...) gives entities.
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "by_type"
            and self.kind(node.func.value) == "file"
        ):
            return "entity"
        # set(x), list(x), tuple(x) and sorted(x) keep the elements of x.
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in ("set", "list", "tuple", "sorted")
            and node.func.id not in self.shadowed
            and len(node.args) == 1
            and (kind := self.element_kind(node.args[0])) != "unknown"
        ):
            return kind
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)) and node.elts:
            kinds = {self.kind(e) for e in node.elts}
            return kinds.pop() if len(kinds) == 1 else "unknown"
        if isinstance(node, ast.Name) and f"{node.id}[]" in self.symbols:
            return self.symbols[f"{node.id}[]"]
        if isinstance(node, ast.Name) and node.id in self.scope and node.id not in self.shadowed - set(self.scope):
            annotation = ast.parse(self.scope[node.id]).body[0].value
            if (
                isinstance(annotation, ast.Subscript)
                and ast.unparse(annotation.value) in ("list", "List", "Sequence", "set", "Set", "Iterable")
                and not isinstance(annotation.slice, ast.Tuple)
            ):
                return self.emit(annotation.slice, "annotation_kinds")
        if isinstance(node, ast.Name) and (kind := self.local_list_kind(node.id)) != "unknown":
            return kind
        if self.settings.get("proven_types") and getattr(node, "lineno", None) is not None:
            position = f"{node.lineno}:{node.col_offset}:{node.end_lineno}:{node.end_col_offset}:elements"
            if proven := self.types.get(self.module, {}).get(position):
                return proven[0]
        return "unknown"

    def np_args(self, name, args, keywords, method=False):
        """The arguments of a numpy function or array method in the order of numpy-ts, from the
        numpy parameter names of `numpy_signatures`: keywords go to their position, dtype= is dropped
        where the function has no dtype parameter, and missing parameters before a given one are undefined."""
        signature = self.rules["numpy_signatures"].get(name)
        if name in ("linalg.det", "linalg.inv", "linalg.solve"):
            # numpy-ts 1.8 reads a view (m[:3, :3]) of these as if it were contiguous: a contiguous copy.
            if keywords:
                unsupported(f"numpy {name} with keyword arguments")
            return [f"{self.use('npm:numpy-ts', 'np')}.ascontiguousarray({self.nd(a)})" for a in args]
        if signature is None:
            if keywords:
                unsupported(f"numpy {name} with keyword arguments")
            return [self.nd(a) for a in args]
        parameters = signature[1:] if method else signature
        if any(isinstance(a, ast.Starred) for a in args) or any(k.arg is None for k in keywords):
            unsupported(f"numpy {name} with *values or **values")
        arrays = self.rules["numpy_array_parameters"]

        def value(parameter, node):
            if parameter in arrays:
                return self.nd(node)
            if parameter in ("arrays", "tup"):  # A list of arrays (concatenate, stack).
                items = node.elts if isinstance(node, (ast.List, ast.Tuple)) else None
                if items is not None:
                    np_ = self.use("npm:numpy-ts", "np")
                    return (
                        "["
                        + ", ".join(
                            f"...Array.from<any, any>({self.emit(i.value)}, (v: any) => {np_}.asarray(v))"
                            if isinstance(i, ast.Starred)
                            else self.nd(i)
                            for i in items
                        )
                        + "]"
                    )
                return (
                    f"Array.from<any, any>({self.emit(node)}, (v: any) => {self.use('npm:numpy-ts', 'np')}.asarray(v))"
                )
            if parameter == "dtype":
                return self.np_dtype(node)
            if parameter == "shape" and self.kind(node) == "number":  # numpy-ts takes a shape as a list.
                return f"[{self.emit(node)}]"
            return self.emit(node)

        values = [value(parameters[i] if i < len(parameters) else None, a) for i, a in enumerate(args)]
        if parameters and parameters[-1].startswith("*"):  # reshape(*shape): the given numbers as one list.
            return values if not keywords else unsupported(f"numpy {name} with keyword arguments")
        values += ["undefined"] * (len(parameters) - len(values))
        for keyword in keywords:
            if keyword.arg not in parameters:
                if keyword.arg == "dtype":
                    continue
                unsupported(f"numpy {name} with the keyword {keyword.arg}")
            values[parameters.index(keyword.arg)] = value(keyword.arg, keyword.value)
        while values and values[-1] == "undefined":
            values.pop()
        return values

    CACHE_DECORATORS = {"functools.cache", "functools.lru_cache", "cache", "lru_cache"}
    PLAIN_ANNOTATIONS = {"str", "int", "bool", "IFC_SCHEMA", "ifcopenshell.util.schema.IFC_SCHEMA"}

    def cached(self, node):
        """The text of a module function with a cache decorator whose arguments are plain values, or None: the
        function without the decorator, named name_uncached, and the cached_function template around it."""
        arguments = node.args
        if not (
            self.depth == 0
            and {ast.unparse(d) for d in node.decorator_list} & self.CACHE_DECORATORS
            and arguments.args
            and not (arguments.vararg or arguments.kwarg or arguments.kwonlyargs or arguments.posonlyargs)
            and all(
                a.annotation is not None and ast.unparse(a.annotation) in self.PLAIN_ANNOTATIONS for a in arguments.args
            )
        ):
            return None
        # The node itself is emitted, as the facts about its names are kept by node.
        name, decorators = node.name, node.decorator_list
        node.name, node.decorator_list = name + "_uncached", []
        try:
            inner = self.emit(node)
        finally:
            node.name, node.decorator_list = name, decorators
        return inner + "\n" + self.render(self.rules["cached_function"], {"name": name})

    def np_dtype(self, node):
        """A numpy dtype (np.float64, float, "int32") as the dtype name of numpy-ts."""
        text = ast.unparse(node).split(".")[-1]
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value
        names = {
            "d": "float64",
            "f": "float32",
            "i": "int32",
            "l": "int64",
            "float": "float64",
            "float_": "float64",
            "double": "float64",
            "int": "int64",
            "int_": "int64",
            "intc": "int32",
            "bool": "bool",
            "bool_": "bool",
        }
        text = names.get(text, text)
        if text not in ("float64", "float32", "int64", "int32", "uint32", "uint8", "bool"):
            unsupported(f"the numpy dtype {ast.unparse(node)}")
        return f'"{text}"'

    def np_items(self, index):
        """The axes of a numpy index: a tuple's items, also of a local bound once to a tuple
        (M_TRANSLATION = (slice(0, 3), 3); m[M_TRANSLATION])."""
        if isinstance(index, ast.Tuple):
            return index.elts
        if isinstance(index, ast.Name) and self.local_scope(index.id) is not None:
            bound = [
                n
                for n in ast.walk(self.local_scope(index.id))
                if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign, ast.For, ast.NamedExpr))
                and any(
                    isinstance(t, ast.Name) and t.id == index.id and isinstance(t.ctx, ast.Store)
                    for t in ast.walk(getattr(n, "target", None) or n.targets[0])
                )
            ]
            if (
                len(bound) == 1
                and isinstance(bound[0], ast.Assign)
                and len(bound[0].targets) == 1
                and isinstance(bound[0].targets[0], ast.Name)
                and isinstance(bound[0].value, ast.Tuple)
            ):
                return bound[0].value.elts
        return [index]

    def np_index(self, node, value):
        """A numpy index as a numpy-ts call on the array: .get([i, j]) when every axis has an integer (a
        number), .slice(...) with numpy's slice text for views, .iindex and .bindex for lists of indices
        and boolean masks. It needs the dimensions of the array to tell a number from a view."""
        items = self.np_items(node)
        # A list or an array (a vector type): np.asarray gives one NDArray for both.
        target = self.emit(value) if self.kind(value) == "ndarray" else self.nd(value, scalars=True)
        ndim = self.ndim(value)
        for item in items:
            if isinstance(item, ast.Constant) and item.value is Ellipsis:
                unsupported("numpy indexing with ...")
        integers = [
            i for i in items if not isinstance(i, ast.Slice) and not self.is_newaxis(i) and self.kind(i) != "slice"
        ]
        if (
            len(items) == 1
            and integers
            and self.kind(items[0]) not in ("number", "boolean")
            and not (isinstance(items[0], ast.UnaryOp) or isinstance(items[0], ast.Constant))
        ):
            mask = self.ndim(items[0]) is not None and self.kind(items[0]) == "ndarray" and self.is_mask(items[0])
            return f"{target}.{'bindex' if mask else 'iindex'}({self.nd(items[0])})"
        if ndim is None and integers:
            unsupported(f"indexing a numpy array of unknown dimensions: {ast.unparse(value)[:60]}")
        if len(integers) == len(items) == ndim:
            # numpy-ts types an item as number | bigint | Complex: the arrays here hold floats or ints.
            return f"({target}.get([{', '.join(self.emit(i) for i in items)}]) as number)"
        # A view; with slices only (m[:3]), whatever the dimensions of the array.
        return f"{target}.slice({', '.join(self.np_slice(i) for i in items)})"

    def np_store(self, target, node):
        """A store into a numpy array, target[index] = value or target[index] op= value (node is the value or
        the AugAssign): .set() of one item, np.copyto() into a view, np.putmask() and np.put() for masks and
        lists of indices."""
        np_ = self.use("npm:numpy-ts", "np")
        augmented = isinstance(node, ast.AugAssign)
        value = node.value if augmented else node
        operator = self.rules["numpy_operators"].get(node.op.__class__.__name__) if augmented else None
        if augmented and operator is None:
            unsupported(f"the operator {node.op.__class__.__name__} on an item of a numpy array")
        container, index = target.value, target.slice
        items = self.np_items(index)
        array = self.emit(container)
        ndim = self.ndim(container)
        single = (
            len(items) == 1
            and not isinstance(items[0], ast.Slice)
            and self.kind(items[0]) not in ("number", "boolean", "slice")
            and not isinstance(items[0], (ast.Constant, ast.UnaryOp))
        )
        if single:
            if augmented:
                unsupported("an augmented operator on items of a numpy array chosen by a list or a mask")
            if self.is_mask(items[0]):
                return f"{np_}.putmask({array}, {self.nd(items[0])}, {self.nd(value)})"
            # np.put takes the flat indices as a list of numbers.
            indices = (
                self.emit(items[0])
                if self.kind(items[0]) in ("array", "sequence")
                else f"({self.nd(items[0])}.tolist() as number[])"
            )
            return f"{np_}.put({array}, {indices}, {self.nd(value)})"
        if ndim is None:
            unsupported(f"a store into a numpy array of unknown dimensions: {ast.unparse(container)[:60]}")
        integers = [
            i for i in items if not isinstance(i, ast.Slice) and not self.is_newaxis(i) and self.kind(i) != "slice"
        ]
        if len(integers) == len(items) == ndim:
            position = f"[{', '.join(self.emit(i) for i in items)}]"
            if augmented:
                symbol = {"Add": "+", "Sub": "-", "Mult": "*", "Div": "/", "Pow": "**", "Mod": "%"}.get(
                    node.op.__class__.__name__
                )
                if symbol is None or self.kind(value) != "number":
                    unsupported("an augmented operator on an item of a numpy array with a value that is not a number")
                return f"{array}.set({position}, ({array}.get({position}) as number) {symbol} {self.emit(value)})"
            return f"{array}.set({position}, {self.emit(value)})"
        view = f"{array}.slice({', '.join(self.np_slice(i) for i in items)})"
        if augmented:
            return f"((view: any) => {np_}.copyto(view, {np_}.{operator}(view, {self.nd(value)})))({view})"
        return f"{np_}.copyto({view}, {self.nd(value)})"

    def is_newaxis(self, node):
        return (
            isinstance(node, ast.Constant)
            and node.value is None
            or ast.unparse(node) in ("np.newaxis", "numpy.newaxis")
        )

    def is_mask(self, node):
        """Whether an index is a boolean array: a comparison or a boolean operation of arrays."""
        if isinstance(node, ast.Compare) or isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Invert):
            return True
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.BitAnd, ast.BitOr)):
            return True
        proven = self.proven(node)
        return bool(proven) and proven[0] == "boolean"

    def np_slice(self, item):
        """One axis of a numpy-ts slice: numpy's text ("1:3", "::-1", "newaxis") or an integer."""
        if self.is_newaxis(item):
            return '"newaxis"'
        if not isinstance(item, ast.Slice):
            # An integer, as text: the numpy-ts typings take strings ("1" is the same as 1), or a slice object
            # (its slice text).
            if isinstance(item, ast.Constant) or (
                isinstance(item, ast.UnaryOp) and isinstance(item.operand, ast.Constant)
            ):
                return f'"{ast.unparse(item).replace(" ", "")}"'
            if self.kind(item) == "number":
                return "`${" + self.emit(item) + "}`"
            return self.emit(item)
        parts = []
        for bound in (item.lower, item.upper, item.step):
            if bound is None:
                parts.append("")
            elif isinstance(bound, ast.Constant) or (
                isinstance(bound, ast.UnaryOp) and isinstance(bound.operand, ast.Constant)
            ):
                parts.append(ast.unparse(bound).replace(" ", ""))
            else:
                parts.append("${" + self.emit(bound) + "}")
        while len(parts) > 2 and parts[-1] == "":
            parts.pop()
        text = ":".join(parts)
        return f"`{text}`" if "${" in text else f'"{text}"'

    def mapkey(self, node):
        """A key of a Map or an item of a Set: a tuple goes through helpers/collections key(), which gives
        one array for equal tuples, as Python compares tuples by value."""
        code = self.emit(node)
        if isinstance(node, ast.Tuple) or self.kind(node) in ("array", "sequence"):
            return f"{self.use('helpers.collections', 'tupleKeys')}.key({code})"
        return code

    def nullable(self, node):
        proven = self.proven(node)
        return not proven or proven[1]

    def ident(self, name):
        # points_ avoids clashing with points, so it keeps its underscore.
        stripped = name.rstrip("_")
        name = camel(stripped) + name[len(stripped) :] if stripped else name
        return f"{name}_" if name in self.rules.get("reserved", ()) else name

    def inline_locals(self, code, function, names):
        """Move declarations from the top of a rendered function to where locals are first bound.

        A local whose binding did not render as a plain assignment or loop stays declared at the top.
        """
        declared = re.search(r"^ *let \w+: any(?:, \w+: any)*;\r?\n", code, re.M)
        if not declared:
            return code
        sites = declaration_sites(function)
        start, end = declared.span()
        head, body = code[:start], code[end:]
        remaining = []
        for name in names:
            local = re.escape(self.ident(name))
            site = sites.get(name, "top")
            if site is None:
                continue
            if site in ("const", "let"):
                dynamic = "|".join(self.rules.get("dynamic_initializers", ()))
                assignment = re.search(rf"^( *){local} = (?=({dynamic})?)", body, re.M)
                found = assignment is not None
                if found:
                    annotation = ": any" if assignment[2] is not None else ""
                    declaration = f"{assignment[1]}{site} {self.ident(name)}{annotation} = "
                    body = body[: assignment.start()] + declaration + body[assignment.end() :]
            elif site != "top":
                pattern = rf"^( *)for \(((?:const |let )?)({local}|\[[\w, ]*\b{local}\b[\w, ]*\]) of "
                body, found = re.subn(pattern, rf"\g<1>for ({site[1]} \g<3> of ", body, count=1, flags=re.M)
            else:
                found = 0
            if not found:
                remaining.append(self.ident(name))
        declaration = "  let " + ", ".join(f"{name}: any" for name in remaining) + ";\n" if remaining else ""
        return head + declaration + body

    def discover_imports(self, module):
        """Local names bound by imports of other ifcopenshell modules."""
        self.import_aliases = {}
        self.runtime_names = {}
        # Top-level names of all imported modules, for unknown_operand_modules.
        self.imported_modules = {
            alias.name.split(".")[0]
            for node in ast.walk(module)
            if isinstance(node, ast.Import)
            for alias in node.names
        } | {
            node.module.split(".")[0]
            for node in ast.walk(module)
            if isinstance(node, ast.ImportFrom) and node.module and node.level == 0
        }
        runtime = self.rules.get("runtime_modules", {})
        for node in ast.walk(module):
            # Python modules with a hand-written TypeScript counterpart: local name -> (module, member).
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if (
                        alias.name in runtime
                        and (alias.asname or "." not in alias.name)
                        and runtime[alias.name].get("plain_import", True)
                    ):
                        self.runtime_names[alias.asname or alias.name] = (alias.name, None)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module in runtime:
                for alias in node.names:
                    self.runtime_names[alias.asname or alias.name] = (node.module, alias.name)
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.asname and alias.name.startswith("ifcopenshell."):
                        self.import_aliases[alias.asname] = alias.name.removeprefix("ifcopenshell.")
            elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("ifcopenshell."):
                for alias in node.names:
                    qualified = f"{node.module.removeprefix('ifcopenshell.')}.{alias.name}"
                    self.import_aliases[alias.asname or alias.name] = qualified

    def translate(self, source, module=None, root=None, source_path=None):
        """`root` is the path from the output file to the package sources (src/ of ifcopenshell-js), and
        `source_path` the Python file that the header names; both follow from `module` by default."""
        self.module = module
        self.root = root if root is not None else "../" * (len(module.split(".")) - 1) if module else ""
        self.source_path = source_path or f"src/ifcopenshell-python/ifcopenshell/{(module or '').replace('.', '/')}.py"
        self.grammars = {}
        tree = ast.parse(source)
        static_classmethods(tree)
        untyped_overloads(tree)
        mark_checked_reads(tree)
        tree.body = flatten_type_checking(tree.body)
        drop_native_fallbacks(tree, set(self.rules.get("native_functions", [])))
        self.functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        self.annotated_numbers = annotated_numbers(tree)
        named_tuples = {
            n.name
            for n in tree.body
            if isinstance(n, ast.ClassDef)
            and any(ast.unparse(b) in ("NamedTuple", "typing.NamedTuple") for b in n.bases)
        }
        typed_dicts = {
            n.name
            for n in tree.body
            if isinstance(n, ast.ClassDef) and any(ast.unparse(b).endswith("TypedDict") for b in n.bases)
        }
        self.classes = {
            n.name: n for n in tree.body if isinstance(n, ast.ClassDef) and n.name not in named_tuples | typed_dicts
        }
        self.typed_dicts = typed_dicts
        self.globals = (
            set(self.functions)
            | named_tuples
            | {
                t.id
                for n in tree.body
                if isinstance(n, (ast.Assign, ast.AnnAssign))
                for t in (n.targets if isinstance(n, ast.Assign) else [n.target])
                if isinstance(t, ast.Name)
            }
        )
        self.discover_imports(tree)
        self.aliases = {
            n.targets[0].id: [e.value for e in n.value.slice.elts]
            for n in tree.body
            if isinstance(n, ast.Assign)
            and isinstance(n.value, ast.Subscript)
            and isinstance(n.value.value, ast.Name)
            and n.value.value.id == "Literal"
        }
        # Module-level names assigned more than once (e.g. a default, then data read in a with block).
        assigned = [
            n.id
            for statement in tree.body
            if not isinstance(statement, (ast.FunctionDef, ast.ClassDef))
            for n in ast.walk(statement)
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
        ]
        self.reassigned = {name for name in assigned if assigned.count(name) > 1} | {
            name for n in ast.walk(tree) if isinstance(n, ast.Global) for name in n.names
        }
        self.unsupported = []
        self.symbols = {}
        self.imports = {}
        foreign = self.foreign = self.foreign_names(tree)
        # Top-level names of the modules this module imports.
        self.module_imports = {
            a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names
        } | {
            n.module.split(".")[0]
            for n in ast.walk(tree)
            if isinstance(n, ast.ImportFrom) and n.module and n.level == 0
        }
        self.unavailable = {}
        self.text_parameters = {}
        output = []
        for node in tree.body:
            self.current_top = node
            functions = [node] if isinstance(node, ast.FunctionDef) else []
            if isinstance(node, ast.ClassDef):
                functions = [n for n in node.body if isinstance(n, ast.FunctionDef)]
            self.scope = {
                a.arg: ast.unparse(a.annotation)
                for f in functions
                for a in f.args.args + f.args.kwonlyargs
                if a.annotation
            }
            globals_ = self.symbols.copy()
            imports = dict(self.imports)
            # Names only ever bound to list literals: as a numpy index they select several items (np_XZ = [0, 2]).
            bound = collections.defaultdict(set)
            for n in ast.walk(node):
                for target in (
                    n.targets
                    if isinstance(n, ast.Assign)
                    else [n.target]
                    if isinstance(n, (ast.AnnAssign, ast.AugAssign, ast.For))
                    else []
                ):
                    for name in ast.walk(target):
                        if isinstance(name, ast.Name):
                            bound[name.id].add(
                                isinstance(n, ast.Assign) and target is name and isinstance(n.value, ast.List)
                            )
            self.list_names = {name for name, kinds in bound.items() if kinds == {True}}
            self.declared = []
            self.shadowed = set()
            self.return_annotation = node.returns if isinstance(node, ast.FunctionDef) else None
            if isinstance(node, ast.ClassDef):
                # Annotated attributes, at class level or as self.x: T in methods.
                for n in ast.walk(node):
                    if isinstance(n, ast.AnnAssign) and (
                        n in node.body
                        and isinstance(n.target, ast.Name)
                        or isinstance(n.target, ast.Attribute)
                        and isinstance(n.target.value, ast.Name)
                        and n.target.value.id == "self"
                    ):
                        self.annotate(
                            f"self.{n.target.id if isinstance(n.target, ast.Name) else n.target.attr}", n.annotation
                        )
            # A declaration with no value (x: T, then x = ... in branches) gives the kind of the name; with a
            # value, the bindings below decide it.
            for n in ast.walk(node):
                if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
                    self.annotate(n.target.id, n.annotation, values_only=n.value is not None)
            for function in functions:
                self.symbols.update(
                    {
                        a.arg: self.emit(a.annotation, "annotation_kinds")
                        for a in function.args.args + function.args.kwonlyargs
                    }
                )
                # Annotated parameters of nested functions, unless the name is taken.
                for nested in ast.walk(function):
                    if isinstance(nested, ast.FunctionDef) and nested is not function:
                        for a in nested.args.args + nested.args.kwonlyargs:
                            if a.annotation is not None and a.arg not in self.symbols:
                                self.symbols[a.arg] = self.emit(a.annotation, "annotation_kinds")
            # A parameter with no annotation that the function uses only as the receiver of text methods
            # (text.upper(), text.split(...)) is text.
            for function in functions:
                for argument in function.args.args + function.args.kwonlyargs:
                    if argument.annotation is not None:
                        continue
                    uses = [
                        n
                        for n in ast.walk(function)
                        if isinstance(n, ast.Name) and n.id == argument.arg and isinstance(n.ctx, ast.Load)
                    ]
                    receivers = {
                        id(n.func.value)
                        for n in ast.walk(function)
                        if isinstance(n, ast.Call)
                        and isinstance(n.func, ast.Attribute)
                        and isinstance(n.func.value, ast.Name)
                        and n.func.value.id == argument.arg
                        and n.func.attr in TEXT_METHODS
                    }
                    rebound = any(
                        isinstance(n, ast.Name) and n.id == argument.arg and isinstance(n.ctx, ast.Store)
                        for n in ast.walk(function)
                    )
                    tested = {
                        id(n)
                        for n in ast.walk(function)
                        for test in [getattr(n, "test", None)]
                        if isinstance(test, ast.Name)
                        and test.id == argument.arg
                        or isinstance(test, ast.UnaryOp)
                        and isinstance(test.operand, ast.Name)
                        and test.operand.id == argument.arg
                        for n in [test.operand if isinstance(test, ast.UnaryOp) else test]
                    }
                    # Passed to a text parameter of a function of this module (found earlier in the module).
                    passed = {
                        id(value)
                        for n in ast.walk(function)
                        if isinstance(n, ast.Call)
                        and isinstance(n.func, ast.Name)
                        and n.func.id in self.text_parameters
                        for i, value in enumerate(n.args)
                        if isinstance(value, ast.Name)
                        and value.id == argument.arg
                        and i < len(self.functions[n.func.id].args.args)
                        and self.functions[n.func.id].args.args[i].arg in self.text_parameters[n.func.id]
                    }
                    if (
                        (receivers or passed)
                        and not rebound
                        and all(id(n) in receivers | tested | passed for n in uses)
                    ):
                        self.symbols[argument.arg] = "string"
                        self.text_parameters.setdefault(function.name, set()).add(argument.arg)
            # A parameter defaulting to True or False is a flag, whatever its annotation says. A parameter
            # with no annotation and a number or text default has the kind of its default.
            for function in functions:
                arguments = function.args
                positional = arguments.args[len(arguments.args) - len(arguments.defaults) :]
                for argument, default in [
                    *zip(positional, arguments.defaults),
                    *zip(arguments.kwonlyargs, arguments.kw_defaults),
                ]:
                    if not isinstance(default, ast.Constant):
                        continue
                    if isinstance(default.value, bool):
                        self.symbols[argument.arg] = "boolean"
                    elif argument.annotation is None and isinstance(default.value, (int, float, str)):
                        self.symbols[argument.arg] = "string" if isinstance(default.value, str) else "number"
            # Resolve local data shapes without embedding target-language decisions here.
            bindings = [n for n in ast.walk(node) if isinstance(n, (ast.Assign, ast.AnnAssign, ast.NamedExpr))]
            # A parameter annotated as a union of kinds (an entity or a list) keeps no single kind when
            # the function rebinds it, as in `x = [x]`: the rebinding does not say what callers pass.
            union_parameters = {
                a.arg
                for function in functions
                for a in function.args.args + function.args.kwonlyargs
                if a.annotation is not None and self.emit(a.annotation, "annotation_kinds") == "unknown"
            }
            for _ in range(len(bindings) + 1):
                previous = self.symbols.copy()
                seen = {name: {"unknown"} for name in union_parameters}
                for binding in bindings:
                    value = binding.value
                    if value is None:
                        continue
                    kind = self.emit(value, "inference")
                    if isinstance(binding, ast.AnnAssign):
                        # The annotation decides where the value does not; dict[int, X] makes {} a Map.
                        annotated = self.emit(binding.annotation, "annotation_kinds")
                        if kind == "unknown" or kind == "dict" and annotated == "map":
                            kind = annotated
                    targets = binding.targets if isinstance(binding, ast.Assign) else [binding.target]
                    if kind == "unknown" and not (isinstance(value, ast.Constant) and value.value is None):
                        for target in targets:
                            if isinstance(target, ast.Name):
                                seen.setdefault(target.id, set()).add("unknown")
                    for target in targets:
                        # An empty {} does not make a non-string-keyed dict a string-keyed one.
                        if (
                            isinstance(target, ast.Name)
                            and kind != "unknown"
                            and not (kind == "dict" and self.symbols.get(target.id) == "map")
                        ):
                            self.symbols[target.id] = kind
                            seen.setdefault(target.id, set()).add(kind)
                # A name bound to values of different kinds (a dict here, a list there) has no single kind.
                for name, kinds in seen.items():
                    # An attribute read (entity[1]) has the kind of the other values of the name.
                    if "attribute" in kinds and len(kinds) == 2:
                        self.symbols[name] = (kinds - {"attribute"}).pop()
                    elif len(kinds - {"dict"} if "map" in kinds else kinds) > 1:
                        self.symbols[name] = "unknown"
                # A dict indexed by tuples or entities needs non-string keys.
                for subscript in ast.walk(node):
                    if (
                        isinstance(subscript, ast.Subscript)
                        and isinstance(subscript.value, ast.Name)
                        and self.symbols.get(subscript.value.id) in ("dict", None, "unknown")
                        and (
                            isinstance(subscript.slice, ast.Tuple)
                            or self.emit(subscript.slice, "inference") in ("entity", "number")
                        )
                        and self.symbols.get(subscript.value.id) == "dict"
                    ):
                        self.symbols[subscript.value.id] = "map"
                # Likewise d.setdefault(entity, ...) and d.get(entity).
                for call in ast.walk(node):
                    if (
                        isinstance(call, ast.Call)
                        and isinstance(call.func, ast.Attribute)
                        and call.func.attr in ("setdefault", "get", "pop")
                        and isinstance(call.func.value, ast.Name)
                        and self.symbols.get(call.func.value.id) == "dict"
                        and call.args
                        and (
                            isinstance(call.args[0], ast.Tuple)
                            or self.emit(call.args[0], "inference") in ("entity", "number")
                        )
                    ):
                        self.symbols[call.func.value.id] = "map"
                # Loop variables over an annotated dict's values: for k, v in d.items() and for v in d.values().
                for loop in ast.walk(node):
                    if (
                        isinstance(loop, ast.For)
                        and isinstance(loop.iter, ast.Call)
                        and isinstance(loop.iter.func, ast.Attribute)
                    ):
                        method, target = loop.iter.func.attr, loop.target
                        if method == "items" and isinstance(target, ast.Tuple) and len(target.elts) == 2:
                            target = target.elts[1]
                        elif method != "values":
                            continue
                        prefix = f"{value_path(loop.iter.func.value)}[]"
                        if isinstance(target, ast.Name) and prefix in self.symbols:
                            for key in [k for k in self.symbols if k == prefix or k.startswith(prefix + "[]")]:
                                self.symbols[target.id + key[len(prefix) :]] = self.symbols[key]
                if previous == self.symbols:
                    break
            # A local that mypy proves a dict with entity or number keys at one of its uses is a Map at
            # all of them, also where its value is an empty {} that mypy cannot type.
            for n in ast.walk(node):
                if (
                    isinstance(n, ast.Name)
                    and self.symbols.get(n.id) == "dict"
                    and (self.proven(n) or [None])[0] == "map"
                ):
                    self.symbols[n.id] = "map"
            # A parameter rebound to another kind of value (products = set(products)) is typed any, as is
            # one of unknown kind (a union) that the function narrows, by rebinding it (thickness = [thickness] * 4)
            # or with isinstance/hasattr, which TypeScript does not follow.
            for function in functions:
                rebound = {n.id for n in ast.walk(function) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
                checked = {
                    n.args[0].id
                    for n in ast.walk(function)
                    if isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Name)
                    and n.func.id in ("isinstance", "hasattr")
                    and n.args
                    and isinstance(n.args[0], ast.Name)
                }
                narrowed = rebound | checked
                # Set parameters accept any Iterable, unless the function changes them in place.
                mutated = {
                    n.func.value.id
                    for n in ast.walk(function)
                    if isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Attribute)
                    and isinstance(n.func.value, ast.Name)
                    and n.func.attr in ("add", "discard", "remove", "update", "clear", "pop")
                }
                for a in function.args.args + function.args.kwonlyargs:
                    if (
                        a.annotation
                        and a.arg in mutated
                        and ast.unparse(a.annotation).startswith(("set[", "Set[", "set"))
                    ):
                        a.widened = True
                    annotated = self.emit(a.annotation, "annotation_kinds") if a.annotation else None
                    # Checked with isinstance, then rebound (x = [x]): the value is not of its annotated type.
                    if a.annotation and (
                        self.symbols.get(a.arg) != annotated
                        or a.arg in narrowed
                        and annotated == "unknown"
                        or a.arg in rebound & checked
                    ):
                        a.widened = True
                    if a.annotation and a.arg in rebound & checked and self.symbols.get(a.arg) == annotated:
                        self.symbols[a.arg] = "unknown"  # Its truthiness, length and items are checked at runtime.
            qualified = f"{module}.{getattr(node, 'name', '')}"
            try:
                if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and qualified in self.rules.get(
                    "hand_written", {}
                ):
                    target = self.rules["hand_written"][qualified]
                    output.append(
                        self.render(self.rules["hand_written_import"], {"name": node.name, "target": target}).rstrip()
                    )
                    continue
                if isinstance(node, ast.FunctionDef) and qualified in self.precomputed:
                    parameter = node.args.args[0].arg
                    data = self.precomputed[qualified]
                    result = self.render(
                        self.rules["precomputed_function"], {"name": node.name, "parameter": parameter, "data": data}
                    )
                    output.append(result.rstrip())
                    continue
                locates_module = isinstance(node, ast.Assign) and "__file__" in ast.unparse(node.value)
                type_alias = isinstance(node, ast.Assign) and is_type(node.value)
                if not isinstance(node, (ast.Import, ast.ImportFrom)) and not locates_module and not type_alias:
                    if isinstance(node, ast.ClassDef) and self.settings.get("method_stubs"):
                        # Methods are checked one by one in emit_in, so that one method does not stop its class.
                        for part in node.bases + node.keywords + node.decorator_list + node.body:
                            if not isinstance(part, ast.FunctionDef):
                                self.check_foreign(part, foreign)
                    else:
                        self.check_foreign(node, foreign)
                result = self.emit(node).rstrip()
            except Exception as error:
                name = getattr(node, "name", f"line {node.lineno}")
                reason = str(error) if isinstance(error, ValueError) else f"{type(error).__name__}: {error}"
                self.unsupported.append(f"{name}: {reason}")
                targets = [t for n in [node] if isinstance(n, ast.Assign) for t in n.targets] + (
                    [node.target] if isinstance(node, ast.AnnAssign) else []
                )
                if (
                    targets
                    and all(isinstance(t, ast.Name) for t in targets)
                    and self.settings.get("module_value_stubs")
                ):
                    value = node.value
                    if isinstance(value, ast.Call) and ast.unparse(value.func).split(".")[-1] in ("TypeVar", "NewType"):
                        # A type variable that annotations use: any.
                        output.append("\n".join(f"export type {t.id} = any;" for t in targets))
                        continue
                    # The module still loads; functions that use this value become stubs with this reason.
                    self.unavailable.update({t.id: reason for t in targets})
                    output.append("\n".join(f"export const {self.ident(t.id)}: any = undefined;" for t in targets))
                    continue
                if not isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                    raise ValueError(reason) from error  # Never silently discard module data.
                self.imports = imports  # Drop imports only the failed function needed.
                kind = "class" if isinstance(node, ast.ClassDef) else "function"
                result = self.render(self.rules["unsupported"], {"name": name, "reason": reason, "kind": kind})
            if result:
                output.append(result)
            if functions:
                self.symbols = globals_
        header = [self.render(self.rules["header"], {})] if "header" in self.rules else []
        names = {}
        if self.settings.get("named_imports"):
            output, names = named_imports(output, self.imports)
        imports = [
            self.render(self.rules["import"], {"target": target, "alias": alias, "names": names.get(target)})
            for target, alias in sorted(self.imports.items())
        ]
        return "\n\n".join(header + (["\n".join(imports)] if imports else []) + output) + "\n"


# A name that starts here: not after a letter or a dot, but after the dots of a spread.
START = r"(?<![\w$])(?:(?<=\.\.\.)|(?<!\.))"


def named_imports(output, imports):
    """Replace `alias.member` of the util and api modules in `output` with `member`, imported by name.

    Returns the new output and, for each of these modules, the text between the braces of its import. A module
    whose alias is used other than as `alias.member`, or is assigned to, keeps its namespace import."""
    body = "\n\n".join(output)
    used = {}
    for target, alias in imports.items():
        members = set(re.findall(rf"{START}{alias}\.([A-Za-z_$][\w$]*)", body))
        other = rf"{START}{alias}(?![\w$.])|{START}{alias}\.[\w$]+\s*=(?!=)"
        if target.startswith(("util.", "api.")) and members and not re.search(other, body):
            used[target] = members
    counts = collections.Counter(member for members in used.values() for member in members)
    aliases = set(imports.values())
    names = {}
    given = set()

    def camel(text):
        return re.sub(r"_+(\w)", lambda m: m.group(1).upper(), text.strip("_"))

    for target in sorted(used):
        parts = target.split(".")
        local = {}
        for member in sorted(used[target]):
            name = member
            if counts[member] > 1 or member in aliases or re.search(rf"{START}{re.escape(member)}(?![\w$])", body):
                # The package of a usecase, or the util module; the whole module path if two modules share that.
                name = camel(parts[1] if parts[0] == "api" else parts[-1]) + member[0].upper() + member[1:]
                if name in given:
                    name = camel("_".join(parts)) + member[0].upper() + member[1:]
            given.add(name)
            local[member] = name
        body = re.sub(rf"{START}{imports[target]}\.([A-Za-z_$][\w$]*)", lambda m: local[m.group(1)], body)
        names[target] = ", ".join(member if member == name else f"{member} as {name}" for member, name in local.items())
    return [body], names


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--rules", type=Path, default=Path(__file__).with_name("ts.yaml"))
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    compiler = Transpiler(args.rules, build_index(), types=mypy_types.load())
    source = args.source.resolve()
    name = module_name(source) if source.is_relative_to(PACKAGE) else None
    result = compiler.translate(source.read_text(encoding="utf-8"), name)
    for diagnostic in compiler.unsupported:
        print(diagnostic, file=sys.stderr)
    print(
        f"Translated {len(compiler.functions) - len(compiler.unsupported)}/{len(compiler.functions)} functions",
        file=sys.stderr,
    )
    if args.output:
        args.output.write_text(result, encoding="utf-8")
    else:
        print(result, end="")
