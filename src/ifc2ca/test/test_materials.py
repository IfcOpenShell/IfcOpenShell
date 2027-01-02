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
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.member_data import shear_factor
from ifc2ca.scriptCodeAster import CommandFileConstructor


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


def _timber_laws(shells, **properties):
    """The materials and the profiles of the timber model as the command file has them."""
    material = {k: v for k, v in (shells.TIMBER | properties).items() if v is not None}
    project = Ifc2CA(ifc_file=shells.timber(material))
    constructor = CommandFileConstructor(project.parse_model(project.get_models()[0]))
    return constructor._materials(), constructor._profiles()


def test_a_shear_modulus_beside_a_poisson_ratio_is_taken(shells):
    """In a beam it enters the torsional constant, as Code_Aster takes E / 2(1 + nu), and a shell has a law of its own,
    with the bending and the stretching of E and nu."""
    (beams, plate), profiles = _timber_laws(shells)
    e, nu, g, t = shells.TIMBER["E"], shells.TIMBER["nu"], shells.TIMBER["G"], shells.TIMBER_T
    assert (beams["law"], beams["values"]) == ("ELAS", {"E": e, "NU": nu, "RHO": 420.0})
    assert (len(beams["groupNames"]), plate["law"], len(plate["groupNames"])) == (3, "ELAS_COQUE", 1)
    stretching, bending = e * t / (1 - nu**2), e * t**3 / 12 / (1 - nu**2)
    expected = {"MEMB_L": stretching, "MEMB_LT": nu * stretching, "MEMB_T": stretching, "MEMB_G_LT": g * t}
    expected |= {"FLEX_L": bending, "FLEX_LT": nu * bending, "FLEX_T": bending, "FLEX_G_LT": g * t**3 / 12}
    expected |= {"CISA_L": g * t * 5 / 6, "CISA_T": g * t * 5 / 6, "RHO": 420.0}
    assert plate["values"] == pytest.approx(expected)
    solid = next(profile["section"] for profile in profiles if profile["ProfileName"] == "Solid")
    x, y = shells.TIMBER_X, shells.TIMBER_Y
    assert solid["CrossSectionArea"] == pytest.approx(x * y)
    assert (solid["MomentOfInertiaY"], solid["MomentOfInertiaZ"]) == pytest.approx((x * y**3 / 12, y * x**3 / 12))
    # 0.263 a b^3 for sides of three to one (Timoshenko and Goodier, section 109).
    assert solid["TorsionalConstantX"] * e / (2 * (1 + nu)) == pytest.approx(0.263 * y * x**3 * g, rel=2e-3)


@pytest.mark.parametrize("shear", [None, 0.0, 11.0e9 / 2.6, 4.27e9])
def test_a_shear_modulus_as_tables_round_it_is_that_of_the_poisson_ratio(shells, shear):
    """The material is then isotropic, and written by E and nu alone; 0 is how some files leave a value out."""
    (material,), profiles = _timber_laws(shells, G=shear)
    assert material["law"] == "ELAS"
    assert sorted((p["ProfileName"], p["section"] is None) for p in profiles) == [
        ("Hollow", True),
        ("I", False),
        ("Solid", True),
    ]


@pytest.mark.parametrize("empty", [False, True])
def test_timber_without_a_poisson_ratio_gets_none_above_a_half(shells, empty):
    """E / 2G - 1 is 7 there, which no material has and Code_Aster refuses. The shear modulus is taken all the same. The
    property may be there without a value too."""
    ifc_file = shells.timber()
    (pset,) = [p for p in ifc_file.by_type("IfcMaterialProperties") if p.Name == "Pset_MaterialMechanical"]
    (ratio,) = [p for p in pset.Properties if p.Name == "PoissonRatio"]
    if empty:
        ratio.NominalValue = None
    else:
        pset.Properties = [p for p in pset.Properties if p != ratio]
    (material,) = ifc_file.by_type("IfcMaterial")
    data = Ifc2CA(ifc_file=ifc_file).parse_material(material)
    assert data["properties"]["PoissonRatio"] == 0.0
    assert shear_factor(data) == pytest.approx(0.69 / 5.5)


def test_beams_of_one_profile_in_two_materials_each_twist_by_their_own(shells):
    ifc_file = shells.timber()
    (timber,) = ifc_file.by_type("IfcMaterial")
    steel = ifcopenshell.util.element.copy_deep(ifc_file, timber)
    ifc_file.create_entity("IfcMaterialProperties", "Pset_MaterialMechanical", None, [], steel)
    (pset,) = [p for p in ifc_file.by_type("IfcMaterialProperties") if p.Material == steel]
    values = {
        "YoungModulus": ("IfcModulusOfElasticityMeasure", 210e9),
        "PoissonRatio": ("IfcPositiveRatioMeasure", 0.3),
    }
    pset.Properties = [
        ifc_file.create_entity("IfcPropertySingleValue", name, None, ifc_file.create_entity(measure, value))
        for name, (measure, value) in values.items()
    ]
    first, second, _ = ifc_file.by_type("IfcMaterialProfile")
    second.Material, second.Profile = steel, first.Profile
    project = Ifc2CA(ifc_file=ifc_file)
    constructor = CommandFileConstructor(project.parse_model(project.get_models()[0]))
    solid = [profile for profile in constructor._profiles() if profile["ProfileName"] == "Solid"]
    assert sorted((len(p["groupNames"]), p["section"] is None) for p in solid) == [(1, False), (1, True)]
    assert sum(len(material["groupNames"]) for material in constructor._materials()) == 4
