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

from pathlib import Path


def _same_fixture(a: Path, b: Path) -> bool:
    # Line endings depend on the checkout, so they are not compared.
    return a.read_bytes().replace(b"\r\n", b"\n") == b.read_bytes().replace(b"\r\n", b"\n")


def test_committed_fixtures_match_the_generator(generator, tmp_path):
    for path in generator.write_all(tmp_path):
        committed = generator.FIXTURES / path.name
        assert _same_fixture(path, committed), f"{committed.name} is stale: run fixtures/generate.py"


def test_a_stale_fixture_is_detected(generator, tmp_path):
    (path,) = [p for p in generator.write_all(tmp_path) if p.name == "portal_frame.ifc"]
    stale = tmp_path / "stale.ifc"
    stale.write_bytes(path.read_bytes().replace(b"'ULS'", b"'SLS'"))
    assert stale.read_bytes() != path.read_bytes()
    assert not _same_fixture(path, stale)
