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

import ifcopenshell
import pytest

from ifc2ca import Ifc2CA


def test_an_open_ifc_file_parses_like_its_path(portal_frame_path):
    from_path = Ifc2CA(portal_frame_path)
    from_file = Ifc2CA(ifc_file=ifcopenshell.open(portal_frame_path))
    model = from_file.get_models()[0]
    assert from_file.get_model(model.GlobalId) == model
    assert from_file.parse_model(model) == from_path.parse_model(from_path.get_models()[0])


def test_the_salome_path_can_be_set(portal_frame_path, tmp_path):
    project = Ifc2CA(portal_frame_path)
    project.set_salome_path(tmp_path / "salome")
    assert project.salome_path == tmp_path / "salome"


def test_neither_path_nor_file_is_refused():
    with pytest.raises(ValueError):
        Ifc2CA()
