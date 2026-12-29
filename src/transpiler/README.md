<!-- This file was generated with the assistance of an AI coding tool. -->

# Python transpiler

Translates `ifcopenshell.util` and `ifcopenshell.api` into other languages. A rule file gives the
target language:

- `ts.yaml`: TypeScript. It writes `src/util` and `src/api` of the `ifcopenshell` npm package
  (`src/ts/ifcopenshell-js`), as `ifcopenshell/util/<module>` and `ifcopenshell/api/<package>`.
- `cpp.yaml`: C++. An early exploration that is not validated by a compiler. It does not translate the
  current Python yet: it stops at the first construct that it has no rule for.

From the repository root (Python dependencies: `requirements.txt`):

```shell
python src/transpiler/generate.py            # write src/ts/ifcopenshell-js/src/{util,api} with ts.yaml
python src/transpiler/generate.py --report   # also write TRACKING.md: per module, what remains, what is tested
python src/transpiler/generate.py --tests    # also translate the Python tests into src/ts/ifcopenshell-js/tests/generated
python src/transpiler/transpile.py src/ifcopenshell-python/ifcopenshell/util/unit.py                  # one module, TypeScript
python src/transpiler/transpile.py src/ifcopenshell-python/ifcopenshell/util/unit.py --rules cpp.yaml  # one module, C++
python src/transpiler/rule_coverage.py --unused   # how often each rule of ts.yaml fires, and which rules never fire
```

The generated code is committed, so that a change to a rule or to the Python source shows as a change
to the TypeScript code. A function that the rules cannot translate becomes a stub that throws with the
reason; `transpile.json` lists each stub with the first unsupported construct. Module-level code that the rules cannot translate makes all functions of the
module stubs. `precomputed.json` holds the results of the functions listed under `precomputed` in the
rule file, and `attributes.json` the attribute types of the schemas. The first run writes them; this needs
an installed ifcopenshell close to this checkout. `generate.py --precompute` writes them again. These
files are caches and are not committed.

## How it works

`transpile.py` parses the Python, finds the bindings of names, matches the patterns of the rule file and
renders the Jinja templates of the rules. The rule file contains all knowledge of the target language.
Treat rule files as trusted code.

A rule file has these parts:

- `settings`: switches of the transpiler (for example `method_stubs`: a method that cannot be translated
  becomes a stub, not its class).
- `names`: name mappings, Python name to target text (`names.methods`, `names.builtin_calls`,
  `names.math`, ...). The rules look names up in these tables.
- Other tables that the rules read (`runtime_modules`, `supported_modules`, `operators`, ...).
- Rule lists: `rules` (statements and expressions), `types` (annotations), `inference` and
  `annotation_kinds` (the kind of a value, such as `array`, `entity` or `number`).

A rule has an `input` pattern and an `output` template. Patterns use Python AST field names; `node` gives the
AST class. `$name` captures a field; lists match exactly; fields that a pattern does not name can have any
value. Write a pattern in YAML flow style, `input: {node: Call, func: $callee, args: [$value]}`. Rules run in
order and the first match wins. `where` can restrict a captured receiver to a Python parameter annotation, and
`when` is a Jinja expression that can restrict a match further. Templates use `emit` to translate a child
node, `type` for annotations, `kind` for the kind of a value and `literal` for JSON literals.

For example, the comprehension rule translates this expression:

```python
[u for u in ifc_file.by_type("IfcNamedUnit") if u.UnitType == unit_type]
```

```typescript
ifc_file.byType("IfcNamedUnit").filter((u: any) => (u.UnitType === unit_type))
```

The generated TypeScript uses the `ifcopenshell` npm package's
[Core API](https://docs.ifcopenshell.org/output/typescript-api/Core.html).
The caller initializes IfcOpenShell and supplies the file.

## Types

`mypy_types.py` finds the types of expressions with mypy, and the rules ask for them through the `kind` and
`nullable` filters. A plugin gives IFC attributes their types from `attributes.json`. The results are cached
in `types.json` (not committed) and calculated again when the Python source changes; that takes a few
minutes. `requirements.txt` installs the pure Python build of mypy, because `mypy_types.py` subclasses its
visitors.

The rules write native TypeScript for the kinds that they know: a truth test of a list is `.length > 0`, a set
is a `Set`, a dict with entity or number keys is a `Map`, a pattern is a `RegExp`, and `==` of two lists of
numbers compares their items inline. An expression whose kind is not known makes its function a stub, with the
expression in the reason. To translate it, add the missing type annotation to the Python. A `File` keeps one
wrapper per entity, so `===`, `Set` and `Map` compare entities by identity, as Python's `==` does.

### numpy

numpy becomes [numpy-ts](https://numpyts.dev): its functions have numpy's names and keep the values in typed
arrays (`Float64Array`), not in arrays of arrays. numpy-ts takes NDArrays only, where numpy also takes lists
and numbers, so the rules must know, for each value, whether it is a number, a vector or a matrix:

- `v[i]` of a vector is a number (`v.get([i])`); `m[i]` of a matrix is a row (`m.slice(i)`), a view.
- `m[:3, 3] = v` writes into a view (`np.copyto`).
- a list given to numpy becomes an NDArray (`np.asarray`, or `np.stack` for a list of arrays). numpy-ts
  reads nested lists of numbers only: a list that may hold arrays goes through `helpers/ndarray.ts`.

The `ndim` filter gives the number of dimensions: from a shape in the mypy type
(`np.ndarray[tuple[int, int], np.dtype[np.float64]]`, `Sequence[float]`), or from the `dimensions` rules
(`np.eye(4)` is a matrix, `np.linalg.norm(v)` a number, `m @ v` a vector). A numpy value of unknown dimensions
that is indexed or stored into makes its function a stub. To translate it, give the Python annotation a shape,
as `util.placement.MatrixType` and `util.shape_builder.VectorArray` do. A value typed `float | np.ndarray` is
told apart with `typeof`.

numpy-ts 1.8 reads a view as if it were contiguous in `linalg.det`, `linalg.inv` and `linalg.solve`: their
arguments go through `np.ascontiguousarray`.

## Runtime helpers

Some Python has no direct TypeScript equivalent. The generated code then calls one of these hand-written
modules in `src/ts/ifcopenshell-js/src/helpers`:

- `collections.ts`: tuples as `Map` keys and frozensets.
- `ndarray.ts`: `np.array` and `np.asarray` of a list that may hold arrays.
- `temporal.ts`: the `Temporal` API of the dates, from its polyfill until runtimes have it.
- `lark.ts`: the base class of `lark.Transformer` subclasses.
- `derived.ts`: the EXPRESS derived attributes (`Dim`) that the WASM build does not calculate.

Functions that use other libraries (`shapely`, Blender modules) or native functions that the WASM build does
not have become stubs.

LALR grammars (`lark.Lark(grammar, parser="lalr")`) become [Lark.js](https://github.com/lark-parser/lark.js)
parsers: `generate.py` runs lark-js on the same grammar. lark-js writes the same Lark.js runtime in each parser;
`generate.py` writes that runtime once, as `util/lark_runtime.js`, and for each grammar `<module>_grammar<n>.js`
(an ES module with its type declarations) next to the generated module, which holds only the parse tables.
A bundle gets the parser of a grammar only when it imports its module. The states of the parse table get their numbers in
a fixed order, so the same grammar gives the same file at each run. Install `requirements.txt` in its own
environment, because it pins `lark` for lark-js.

`generate.py` also writes `api/index.ts` and `util/index.ts`, which export each package and module as a
namespace (`ifcopenshell/api`, `ifcopenshell/util`).

## Building

```shell
cd src/ts/ifcopenshell-js
npm ci
npm run generate   # translate into src/util and src/api (a few minutes: mypy)
npm run build      # type-check and compile the generated code into dist/util and dist/api
```

Run `generate` again after a change to the rules or to the Python source, and commit its output with that
change. `generate` gives the same output for the same input.

The data files that `ifcopenshell.util` opens (the Pset templates and the JSON tables) are not copied into
`src`: `npm run build` copies them from `src/ifcopenshell-python/ifcopenshell/util` into `dist/util`. Code opens
them with `readResource`, so they are never in a bundle; a browser gives them with `registerResource`.

## Tests

The tests of the generated code are the Python tests of `util` and `api` (`src/ifcopenshell-python/test`),
translated with the same rules by `generate.py --tests` (`tests.py`). Each test class becomes a plain class:
its base classes are inlined (the setup fixture of `test/bootstrap.py`, and the test classes of the same file
that it extends), and each test method becomes a vitest test (`setup_class` runs once for each class, as in
pytest). A test method that the rules cannot translate becomes a skipped test with the reason. The
`test_modules` and `test_suite` entries and the pytest rules of `ts.yaml` cover pytest (`pytest.raises`,
`pytest.approx`, `pytest.mark.parametrize`). An `assert` on values that are untyped or that hold items is
vitest's `expect()`: `toEqual`, `toContain` and `toHaveLength` compare lists, sets, maps and objects by
content. `tests/_helper.ts` adds the IFC cases: entities are equal by identity, typed values by class and
value, and a dict that is a `Map` equals an object with the same entries.

```shell
cd src/ts/ifcopenshell-js
npm run generate -- --tests
npm run build
IFCOPENSHELL_WASM_DIR=<the WASM build> npm run test:report   # also writes src/transpiler/test-results.json
python ../../transpiler/generate.py --report                 # TRACKING.md with the test results for each module
```

The generated tests import the built package (`dist`) and are not committed.
