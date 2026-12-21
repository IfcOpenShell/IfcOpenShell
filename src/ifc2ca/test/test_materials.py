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

import ifcopenshell.api.pset
import ifcopenshell.util.element

from ifc2ca import Ifc2CA


def test_a_poisson_ratio_from_the_shear_modulus_keeps_all_its_digits(portal_frame_path):
    # E = 210 GPa and G = 81 GPa give E / 2G - 1 = 0.296296..., where a rounding to three decimals gives 0.296.
    project = Ifc2CA(portal_frame_path)
    (steel,) = project.file.by_type("IfcMaterial")
    psets = ifcopenshell.util.element.get_psets(steel)
    pset = project.file.by_id(psets["Pset_MaterialMechanical"]["id"])
    ifcopenshell.api.pset.edit_pset(project.file, pset=pset, properties={"PoissonRatio": None, "ShearModulus": 81.0e9})
    data = project.parse_material(steel)
    assert "PoissonRatio" not in ifcopenshell.util.element.get_psets(steel)["Pset_MaterialMechanical"]
    assert data["properties"]["PoissonRatio"] == data["properties"]["YoungModulus"] / 2.0 / 81.0e9 - 1
    assert abs(data["properties"]["PoissonRatio"] - 0.296) > 2e-4
