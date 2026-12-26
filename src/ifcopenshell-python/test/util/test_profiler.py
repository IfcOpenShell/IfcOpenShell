# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2026 Dion Moult <dion@thinkmoult.com>
#
# This file is part of IfcOpenShell.
#
# IfcOpenShell is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# IfcOpenShell is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with IfcOpenShell.  If not, see <http://www.gnu.org/licenses/>.

import re

import ifcopenshell.util.profiler as subject


class TestProfiler:
    def test_profiler_context_manager_prints_elapsed_time(self, monkeypatch, capsys):
        ticks = iter([10.0, 10.125])
        monkeypatch.setattr(subject, "timer", lambda: next(ticks))

        with subject.Profiler("Mesh generation"):
            assert hasattr(subject.Profiler, "__enter__")

        captured = capsys.readouterr()
        assert re.fullmatch(r"Mesh generation 0\.125000 s\n", captured.out)
