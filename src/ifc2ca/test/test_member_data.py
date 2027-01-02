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

"""Members without what the analysis needs are refused before any file is written, naming them: a material with a
YoungModulus for every member, a section for every curve member and a thickness above zero for every surface
member. A profile's section values come from its properties, and those they leave out from its shape where ifc2ca
has a formula. A material without a MassDensity is written with none."""

import re

import pytest

from ifc2ca import Ifc2CA
from ifc2ca.ifc2ca import Ifc2CAError
from ifc2ca.scriptCodeAster import CommandFileConstructor

# An I-shape, HEB 160 without its fillets, in m.
I_SHAPE = {"OverallWidth": 0.16, "OverallDepth": 0.16, "WebThickness": 0.008, "FlangeThickness": 0.013}


def _parse(ifc_file):
    project = Ifc2CA(ifc_file=ifc_file)
    return project.parse_model(project.get_models()[0])


def _comm(ifc_file, tmp_path):
    path = tmp_path / "model.comm"
    CommandFileConstructor(_parse(ifc_file)).create_comm(path, cases=["LC"], check_connections=False)
    return path.read_text()


def _cantilever(shells, profile=None):
    """A beam clamped at one end, with a load case and no load. Returns the builder, the beam and its profile."""
    b = shells.Builder("A cantilever")
    if profile is None:
        profile = b.f.create_entity("IfcRectangleProfileDef", ProfileType="AREA", ProfileName="R", XDim=0.3, YDim=0.5)
    beam = b.beam("Beam", (0, 0, 0), (4, 0, 0), (0, 0, 1), profile)
    b.point_connection("Fixed", (0, 0, 0), "fixed", [(beam, "none")])
    b.load_case("LC", [])
    return b, beam, profile


def _slab(shells, thickness=0.2):
    b = shells.Builder("A slab")
    slab = b.panel("Slab", [(0, 0, 0), (4, 0, 0), (4, 3, 0), (0, 3, 0)], (0, 0, 1), (1, 0, 0), thickness)
    b.curve_connection("Edge", (0, 0, 0), (4, 0, 0), (0, 0, 1), "fixed", [(slab, "none")])
    b.load_case("LC", [])
    return b, slab


def _association(b, member):
    return next(rel for rel in b.f.by_type("IfcRelAssociatesMaterial") if member in rel.RelatedObjects)


def _profile_pset(b, profile, **values):
    measures = {"CrossSectionArea": "IfcAreaMeasure", "TorsionalConstantX": "IfcMomentOfInertiaMeasure"}
    b.f.create_entity(
        "IfcProfileProperties",
        Name="Pset_ProfileMechanical",
        ProfileDefinition=profile,
        Properties=[b._property(k, v, measures.get(k, "IfcMomentOfInertiaMeasure")) for k, v in values.items()],
    )


def _refusal(ifc_file):
    with pytest.raises(Ifc2CAError) as error:
        _parse(ifc_file)
    return str(error.value)


def test_a_curve_member_without_material_is_refused_by_name(shells):
    b, beam, _ = _cantilever(shells)
    b.f.remove(_association(b, beam))
    assert "IfcStructuralCurveMember #" in (message := _refusal(b.finish()))
    assert "'Beam': it has no material" in message


def test_a_curve_member_with_a_plain_material_is_refused_for_want_of_a_section(shells):
    b, beam, _ = _cantilever(shells)
    _association(b, beam).RelatingMaterial = b.material
    assert "'Beam': its material is an IfcMaterial, which gives no section" in _refusal(b.finish())


def test_a_profile_set_without_a_profile_or_a_material_is_refused(shells):
    b, beam, _ = _cantilever(shells)
    (material_profile,) = _association(b, beam).RelatingMaterial.MaterialProfiles
    material_profile.Profile = None
    material_profile.Material = None
    message = _refusal(b.finish())
    assert "'Beam': its IfcMaterialProfileSet states no material" in message
    assert "'Beam': its IfcMaterialProfileSet states no profile" in message
    assert message.startswith("2 item(s) lack what the analysis needs")


def test_a_surface_member_without_material_is_refused_by_name(shells):
    b, slab = _slab(shells)
    b.f.remove(_association(b, slab))
    assert "'Slab': it has no material" in _refusal(b.finish())


def test_a_layer_without_material_is_refused(shells):
    b, slab = _slab(shells)
    layers = b.f.create_entity("IfcMaterialLayerSet", MaterialLayers=[b.f.create_entity("IfcMaterialLayer")])
    _association(b, slab).RelatingMaterial = layers
    assert "'Slab': its IfcMaterialLayerSet states no material" in _refusal(b.finish())


@pytest.mark.parametrize("thickness, words", [(None, "its Thickness is unset"), (0.0, "its Thickness is 0 m, where")])
def test_a_surface_member_needs_a_thickness_above_zero(shells, thickness, words):
    b, _ = _slab(shells, thickness)
    assert f"'Slab': {words}" in _refusal(b.finish())


def test_a_load_transfer_curve_member_is_refused_by_name(shells):
    """The type is one for surfaces, which pass their loads on to their edges: analysed as a beam, the member would add
    stiffness the model says it lacks."""
    f = shells.frame()
    beam = next(member for member in f.by_type("IfcStructuralCurveMember") if member.Name == "Beam")
    beam.PredefinedType, beam.ObjectType = "USERDEFINED", "LOAD_TRANSFER"
    assert "'Beam': it is a LOAD_TRANSFER curve member" in _refusal(f)


@pytest.mark.parametrize(
    "kind, carries",
    [
        ("PIN_JOINED_MEMBER", "axial force only"),
        ("CABLE", "axial tension only"),
        ("TENSION_MEMBER", "no axial compression"),
        ("COMPRESSION_MEMBER", "no axial tension"),
    ],
)
def test_a_curve_member_of_a_type_that_carries_less_than_a_beam_is_named_in_a_warning(shells, caplog, kind, carries):
    b, beam, _ = _cantilever(shells)
    beam.PredefinedType = kind
    _parse(b.finish())
    assert "1 member(s) are run as beams, which carry more than their predefined type says" in caplog.text
    assert f"\n1 {kind}, {carries}: IfcStructuralCurveMember #{beam.id()} 'Beam'\n" in caplog.text


def test_a_warning_of_several_types_has_a_line_for_each_and_names_three_members_of_a_type(shells, caplog):
    b, beam, profile = _cantilever(shells)
    beam.PredefinedType = "COMPRESSION_MEMBER"
    for i in range(5):
        b.beam(f"Tie {i}", (0, 0, i), (4, 0, i), (0, 0, 1), profile).PredefinedType = "TENSION_MEMBER"
    _parse(b.finish())
    assert caplog.text.count("member(s) are run as beams") == 1
    assert "6 member(s) are run as beams" in caplog.text
    assert "\n1 COMPRESSION_MEMBER, no axial tension: " in caplog.text
    assert "\n5 TENSION_MEMBER, no axial compression: " in caplog.text
    assert "'Tie 2' and 2 more\n" in caplog.text
    assert "'Tie 3'" not in caplog.text


@pytest.mark.parametrize("kind", ["RIGID_JOINED_MEMBER", "USERDEFINED", "NOTDEFINED"])
def test_a_curve_member_of_another_type_gives_no_warning(shells, caplog, kind):
    b, beam, _ = _cantilever(shells)
    beam.PredefinedType, beam.ObjectType = kind, "Beam"
    _parse(b.finish())
    assert "predefined type" not in caplog.text


def test_a_bending_element_is_run_as_a_shell_without_a_warning(shells, caplog):
    b, slab = _slab(shells)
    slab.PredefinedType = "BENDING_ELEMENT"
    _parse(b.finish())
    assert "predefined type" not in caplog.text


def test_a_material_without_young_modulus_is_refused_by_name(shells):
    b, _, _ = _cantilever(shells)
    for prop in b.f.by_type("IfcPropertySingleValue"):
        if prop.Name == "YoungModulus":
            prop.NominalValue = None
    assert "material 'Material', used by IfcStructuralCurveMember #" in (message := _refusal(b.finish()))
    assert "it states no YoungModulus" in message


def test_a_profile_without_a_formula_or_properties_is_refused(shells):
    b, _, _ = _cantilever(shells)
    circle = b.f.create_entity("IfcCircleProfileDef", ProfileType="AREA", ProfileName="C", Radius=0.1)
    (material_profile,) = b.f.by_type("IfcMaterialProfile")
    material_profile.Profile = circle
    message = _refusal(b.finish())
    assert "profile 'C' (IfcCircleProfileDef), used by IfcStructuralCurveMember #" in message
    assert "ifc2ca has no formula for its shape. Give it a Pset_ProfileMechanical with CrossSectionArea" in message


def test_a_value_the_properties_leave_out_comes_from_the_shape_with_a_warning(shells, tmp_path, caplog):
    # The values a profile's properties state are written as they are; the one they leave out, the torsional
    # constant, comes from the I-shape's dimensions.
    b, _, _ = _cantilever(shells)
    profile = b.f.create_entity("IfcIShapeProfileDef", ProfileType="AREA", ProfileName="HEB 160", **I_SHAPE)
    (material_profile,) = b.f.by_type("IfcMaterialProfile")
    material_profile.Profile = profile
    _profile_pset(b, profile, CrossSectionArea=0.00543, MomentOfInertiaY=2.492e-5, MomentOfInertiaZ=8.892e-6)
    comm = _comm(b.finish(), tmp_path)
    tf, tw, h, bf = 0.013, 0.008, 0.16, 0.16
    torsion = 1 / 3 * ((h - tf) * tw**3 + 2 * bf * tf**3)
    vale = re.search(r"SECTION = 'GENERALE',\s*CARA = \('A', 'IY', 'IZ', 'JX'\),\s*VALE = \(([^)]*)\)", comm)
    assert [float(v) for v in vale.group(1).split(",")] == pytest.approx([0.00543, 2.492e-5, 8.892e-6, torsion])
    assert "profile 'HEB 160' (IfcIShapeProfileDef)" in caplog.text
    assert "its properties state no TorsionalConstantX, taken from its dimensions" in caplog.text


def test_a_value_left_out_without_a_formula_is_refused(shells):
    b, _, profile = _cantilever(shells)
    _profile_pset(b, profile, CrossSectionArea=0.15)
    message = _refusal(b.finish())
    assert "profile 'R' (IfcRectangleProfileDef), used by IfcStructuralCurveMember #" in message
    assert "its properties state no MomentOfInertiaY, MomentOfInertiaZ, TorsionalConstantX" in message


def test_a_rectangle_with_properties_of_another_kind_is_written_by_its_dimensions(shells, tmp_path):
    b, _, profile = _cantilever(shells)
    b.f.create_entity(
        "IfcProfileProperties",
        Name="Pset_ProfileCommon",
        ProfileDefinition=profile,
        Properties=[b.f.create_entity("IfcPropertySingleValue", Name="Note", NominalValue=b.f.createIfcLabel("x"))],
    )
    assert re.search(
        r"SECTION = 'RECTANGLE',\s*CARA = \('HY', 'HZ'\),\s*VALE = \(0.3, 0.5\)", _comm(b.finish(), tmp_path)
    )


def test_a_material_without_density_is_written_with_none(shells, tmp_path):
    b, _, _ = _cantilever(shells)
    for prop in b.f.by_type("IfcPropertySingleValue"):
        if prop.Name == "MassDensity":
            prop.NominalValue = None
    assert re.search(r"RHO = 0\.0\b", _comm(b.finish(), tmp_path))
