# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026 IfcOpenShell contributors
#
# This file is part of Bonsai.
#
# Bonsai is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Bonsai is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Bonsai.  If not, see <http://www.gnu.org/licenses/>.

import ast
import tomllib
from pathlib import Path

from packaging.requirements import Requirement

BONSAI_ROOT = Path(__file__).resolve().parents[2]


def get_pytest_specifiers(dependencies: list[str]) -> dict[str, str]:
    requirements = [Requirement(d) for d in dependencies]
    return {r.name: str(r.specifier) for r in requirements if r.name.startswith("pytest")}


def get_script_dependencies() -> list[str]:
    # Parse instead of importing, as the script installs packages when executed.
    tree = ast.parse((BONSAI_ROOT / "scripts" / "setup_pytest.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == "dependencies":
            return ast.literal_eval(node.value)
    assert False, "`dependencies` not found in setup_pytest.py."


def test_pytest_dependencies_are_in_sync():
    pyproject = tomllib.loads((BONSAI_ROOT / "pyproject.toml").read_text())
    bundled = tomllib.loads((BONSAI_ROOT / "bundled-wheels" / "pyproject.toml").read_text())
    dev_specifiers = get_pytest_specifiers(pyproject["dependency-groups"]["dev"])
    bundled_specifiers = get_pytest_specifiers(bundled["project"]["dependencies"])
    script_specifiers = get_pytest_specifiers(get_script_dependencies())

    assert len(dev_specifiers) == 3
    assert len(script_specifiers) == 3

    assert script_specifiers == dev_specifiers
    # Bundled pytest takes precedence over the one installed by the script.
    assert dev_specifiers["pytest"] == bundled_specifiers["pytest"]
