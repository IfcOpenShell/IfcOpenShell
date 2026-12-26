# This file was generated with the assistance of an AI coding tool.
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Count how often each rule of a rule file writes code for util, api and their tests.

Translates the same sources as `generate.py --tests`, but writes no TypeScript: it prints, per rule
list, the number of rules that fire, and with `--unused` the line of each rule that never fires.
A rule that never fires is not always unused: a stubbed function stops at its first unsupported
construct, so a rule for the Python after that point never fires.
"""

import argparse
import json
from pathlib import Path

import mypy_types
import tests
import yaml
from generate import NOT_PORTED, PRECOMPUTED, sources
from transpile import Transpiler, build_index, module_name

HERE = Path(__file__).parent


class Counted(dict):
    """A rule that counts the reads of its output: the transpiler reads it only when the rule matches."""

    hits = 0

    def __getitem__(self, key):
        if key == "output":
            self.hits += 1
        return super().__getitem__(key)


def rule_lines(path):
    """The line of each rule, by rule list and index."""
    lines = {}
    for key, value in yaml.compose(path.read_text(encoding="utf-8")).value:
        if isinstance(value, yaml.SequenceNode):
            lines[key.value] = [item.start_mark.line + 1 for item in value.value]
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rules", type=Path, default=HERE / "ts.yaml")
    parser.add_argument("--unused", action="store_true", help="list the rules that never fire")
    parser.add_argument("--json", type=Path, help="write the counts of each rule to this file")
    args = parser.parse_args()

    compiler = Transpiler(args.rules, build_index(), json.loads(PRECOMPUTED.read_text()), mypy_types.load())
    # The transpiler only records a grammar; lark-js is not needed to count the rules.
    compiler.rules["lark_js"] = True
    lists = {
        key: value
        for key, value in compiler.rules.items()
        if isinstance(value, list) and value and all(isinstance(r, dict) and "output" in r for r in value)
    }
    for key, value in lists.items():
        compiler.rules[key] = [Counted(rule) for rule in value]

    for source_path, relative in sources():
        if relative.with_suffix("").as_posix() in NOT_PORTED:
            continue
        try:
            compiler.translate(source_path.read_text(encoding="utf-8"), module_name(source_path))
        except Exception:  # A module-level construct stops the file, as in generate.py.
            pass
    for path, relative, tested_module in tests.test_sources():
        try:
            tests.translate(compiler, path, relative, tested_module)
        except Exception:
            pass

    lines = rule_lines(args.rules)
    counts = {key: [rule.hits for rule in compiler.rules[key]] for key in lists}
    total = fired = 0
    for key, hits in counts.items():
        total += len(hits)
        fired += sum(h > 0 for h in hits)
        print(f"{key}: {sum(h > 0 for h in hits)}/{len(hits)} rules fire, {sum(hits)} hits")
        if args.unused:
            for index, h in enumerate(hits):
                if not h:
                    print(f"  never fires: {args.rules.name}:{lines[key][index]}")
    print(f"all: {fired}/{total} rules fire")
    if args.json:
        data = {key: [{"line": lines[key][i], "hits": h} for i, h in enumerate(hits)] for key, hits in counts.items()}
        args.json.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
