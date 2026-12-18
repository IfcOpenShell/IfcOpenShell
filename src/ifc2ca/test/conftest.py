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

import importlib.util
import sys
from pathlib import Path

import pytest

TEST_DIR = Path(__file__).resolve().parent
FIXTURES = TEST_DIR / "fixtures"

# Import this source tree's ifc2ca rather than an installed one.
sys.path.insert(0, str(TEST_DIR.parent))


def pytest_configure(config):
    config.addinivalue_line("markers", "codeaster: needs Salome and Code_Aster (see test_codeaster.py)")


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, FIXTURES / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_generator():
    return _load("ifc2ca_fixture_generator", "generate.py")


@pytest.fixture(scope="session")
def generator():
    return _load_generator()


@pytest.fixture(scope="session")
def shells():
    return _load("ifc2ca_fixture_shells", "shells.py")


@pytest.fixture
def portal_frame_path():
    return FIXTURES / "portal_frame.ifc"
