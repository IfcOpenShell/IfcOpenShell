# Ifc2CA - IFC Code_Aster utility
# Copyright (C) 2026 Ioannis P. Christovasilis <ipc@aethereng.com>
#
# This file is part of Ifc2CA.
#
# Ifc2CA is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Ifc2CA is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with Ifc2CA.  If not, see <http://www.gnu.org/licenses/>.

# This file was generated with the assistance of an AI coding tool.

import ast
import importlib
from pathlib import Path

import ifcopenshell.api.root
import pytest


def _same_fixture(a: Path, b: Path) -> bool:
    # Line endings depend on the checkout, so they are not compared.
    return a.read_bytes().replace(b"\r\n", b"\n") == b.read_bytes().replace(b"\r\n", b"\n")


def _missing_api(generator) -> list[str]:
    """The ifcopenshell.api functions that fixtures/generate.py calls and this IfcOpenShell lacks."""
    tree = ast.parse(Path(generator.__file__).read_text(encoding="utf-8"))
    called = {ast.unparse(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}
    missing = []
    for name in sorted(n for n in called if n.startswith("ifcopenshell.api.") and n.count(".") == 3):
        module, function = name.rsplit(".", 1)
        if not hasattr(importlib.import_module(module), function):
            missing.append(name)
    return missing


@pytest.fixture
def complete_generator(generator):
    """The fixture generator, where this IfcOpenShell has every API function it calls.

    Released IfcOpenShell up to 0.9.0.post1 lacks some of them, such as
    ifcopenshell.api.structural.add_structural_load_combination; the comparison is skipped there.
    """
    missing = _missing_api(generator)
    if missing:
        pytest.skip(f"fixtures/generate.py calls {', '.join(missing)}, which this IfcOpenShell lacks")
    return generator


def test_committed_fixtures_match_the_generator(complete_generator, tmp_path):
    for path in complete_generator.write_all(tmp_path):
        committed = complete_generator.FIXTURES / path.name
        assert _same_fixture(path, committed), f"{committed.name} is stale: run fixtures/generate.py"


def test_a_stale_fixture_is_detected(complete_generator, tmp_path):
    (path,) = [p for p in complete_generator.write_all(tmp_path) if p.name == "portal_frame.ifc"]
    stale = tmp_path / "stale.ifc"
    stale.write_bytes(path.read_bytes().replace(b"'ULS'", b"'SLS'"))
    assert stale.read_bytes() != path.read_bytes()
    assert not _same_fixture(path, stale)


def test_a_missing_api_function_is_named(generator, monkeypatch):
    assert "ifcopenshell.api.root.create_entity" not in _missing_api(generator)
    monkeypatch.delattr(ifcopenshell.api.root, "create_entity")
    assert "ifcopenshell.api.root.create_entity" in _missing_api(generator)
