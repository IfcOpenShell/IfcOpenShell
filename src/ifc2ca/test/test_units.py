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

"""ifc2ca reads every value of an IFC file in SI units, whatever units the file uses, and writes results back in the
file's units (units.py). A model restated in other units (shells.restated) reads as the original, its mesh size is
in its length unit, and its results go into the IFC file, CSV and JSON in its units. The analysis of a restated
model is checked in test_codeaster.py."""

import json
import logging
import math
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.unit
import meshlane
import numpy as np
import pytest
from fake_mesh import element_forces

from ifc2ca import Ifc2CA, ca2ifc, internal_forces
from ifc2ca.__main__ import _write_csv, _write_nested
from ifc2ca.loads import GRAVITY
from ifc2ca.units import Units, unit_scale, unit_symbol


def _parse(ifc_file):
    project = Ifc2CA(ifc_file=ifc_file)
    return project.parse_model(project.get_models()[0])


def _by_name(items, name):
    return next(item for item in items if item["Name"] == name)


def _same(a, b, where="data"):
    """a and b hold the same values, each float to 1e-9 of its size."""
    if isinstance(a, dict):
        assert set(a) == set(b), where
        for key in a:
            _same(a[key], b[key], f"{where}[{key!r}]")
    elif isinstance(a, list):
        assert len(a) == len(b), where
        for i, (x, y) in enumerate(zip(a, b)):
            _same(x, y, f"{where}[{i}]")
    elif isinstance(a, float):
        assert b == pytest.approx(a, rel=1e-9, abs=1e-9), where
    else:
        assert a == b, where


@pytest.mark.parametrize("name", ["every_kind", "portal_frame"])
def test_a_model_restated_in_other_units_reads_as_the_original(shells, portal_frame_path, name):
    original = shells.every_kind() if name == "every_kind" else ifcopenshell.open(str(portal_frame_path))
    data, restated = _parse(original), _parse(shells.restated(original))
    assert data.pop("length_unit") == {"symbol": "m", "metres": 1.0}
    assert restated.pop("length_unit") == {"symbol": "mm", "metres": pytest.approx(1e-3)}
    _same(data, restated)


def test_each_kind_of_value_is_read_in_si(shells):
    ifc_file = shells.restated(shells.every_kind())
    (profile,) = ifc_file.by_type("IfcIShapeProfileDef")
    assert profile.OverallDepth == pytest.approx(300.0)  # the file states millimetres
    data = _parse(ifc_file)
    (parsed,) = data["db"]["profiles"].values()
    assert parsed["OverallDepth"] == pytest.approx(0.3)
    assert parsed["section"]["CrossSectionArea"] == pytest.approx(5.38e-3)
    assert parsed["properties"]["WarpingConstant"] == pytest.approx(1.26e-7)
    (material,) = data["db"]["materials"].values()
    assert material["properties"]["YoungModulus"] == pytest.approx(shells.CONCRETE["E"])
    assert material["properties"]["MassDensity"] == pytest.approx(shells.CONCRETE["rho"])
    beam, slab = _by_name(data["members"], "Beam"), _by_name(data["members"], "Slab")
    assert slab["Thickness"] == pytest.approx(0.2)
    assert beam["geometry"] == [pytest.approx([0.0, 0.0, 0.0]), pytest.approx([4.0, 0.0, 0.0])]
    offset = next(rel for rel in beam["connections"] if rel["eccentricity"])
    assert offset["eccentricity"]["point_on_member"] == pytest.approx([4.0, 0.0, 0.0])
    spring = _by_name(data["connections"], "Spring")["appliedCondition"]
    assert (spring["dx"], spring["drx"]) == pytest.approx((1e7, 1e6))
    edge = _by_name(data["connections"], "Edge")["appliedCondition"]
    assert (edge["dx"], edge["dz"], edge["drz"]) == pytest.approx((1e6, 2e6, 3e5))
    assert _by_name(data["connections"], "Ground")["appliedCondition"]["dz"] == pytest.approx(5e6)
    point = _by_name(data["connections"], "Point")["loads"]["loadsLC"]
    assert (point["FX"], point["FZ"], point["MY"]) == (
        [pytest.approx(1e3)],
        [pytest.approx(-5e3)],
        [pytest.approx(2e3)],
    )
    rho = shells.CONCRETE["rho"]
    loads = beam["loads"]["loadsLC"]
    assert loads["FZ"] == [pytest.approx(-2e3 - rho * GRAVITY * 5.38e-3)] and loads["MX"] == [pytest.approx(500.0)]
    assert slab["loads"]["loadsLC"]["FZ"] == [pytest.approx(-3e3 - rho * GRAVITY * 0.2)]


def test_a_property_in_a_unit_of_its_own_is_read_in_it(shells):
    ifc_file = shells.every_kind()
    prop = next(p for p in ifc_file.by_type("IfcPropertySingleValue") if p.Name == "YoungModulus")
    newton = ifc_file.create_entity("IfcSIUnit", UnitType="FORCEUNIT", Name="NEWTON")
    mm = ifc_file.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE", Prefix="MILLI")
    prop.Unit = ifc_file.create_entity(
        "IfcDerivedUnit",
        UnitType="MODULUSOFELASTICITYUNIT",
        Elements=[
            ifc_file.create_entity("IfcDerivedUnitElement", Unit=newton, Exponent=1),
            ifc_file.create_entity("IfcDerivedUnitElement", Unit=mm, Exponent=-2),
        ],
    )
    prop.NominalValue = ifc_file.create_entity("IfcModulusOfElasticityMeasure", 30000.0)
    (material,) = _parse(ifc_file)["db"]["materials"].values()
    assert material["properties"]["YoungModulus"] == pytest.approx(30e9)


def _in_millimetres(ifc_file):
    (assignment,) = ifc_file.by_type("IfcUnitAssignment")
    mm = ifc_file.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE", Prefix="MILLI")
    assignment.Units = [u for u in assignment.Units if u.UnitType != "LENGTHUNIT"] + [mm]
    return ifc_file


def test_a_kind_without_a_unit_is_read_in_the_file_s_other_units_with_a_note(shells, caplog):
    # The file states millimetres and newtons, and no unit for its moduli, densities, springs or loads. They are read
    # in units made of the two, a density in kg/m3, and a note names each kind with its unit.
    original = _parse(shells.every_kind())
    with caplog.at_level(logging.WARNING):
        data = _parse(_in_millimetres(shells.every_kind()))
    (note,) = [r.getMessage() for r in caplog.records if "assigns no unit" in r.getMessage()]
    for read in ("MODULUSOFELASTICITYUNIT in N/mm2", "MASSDENSITYUNIT in kg/m3", "LINEARFORCEUNIT in N/mm"):
        assert read in note
    assert "PLANARFORCEUNIT in N/mm2" in note and "TORQUEUNIT in N.mm" in note and "LENGTHUNIT mm" in note
    assert " FORCEUNIT in" not in note  # the file assigns newtons
    (material,) = data["db"]["materials"].values()
    assert material["properties"]["YoungModulus"] == pytest.approx(shells.CONCRETE["E"] * 1e6)
    assert material["properties"]["MassDensity"] == pytest.approx(shells.CONCRETE["rho"])

    def point(parsed):
        return _by_name(parsed["connections"], "Point")["loads"]["loadsLC"]

    def spring(parsed):
        return _by_name(parsed["connections"], "Spring")["appliedCondition"]

    # A force is in newtons as before; a moment is in N.mm, a thousandth of the N.m it was.
    assert point(data)["FX"] == pytest.approx(point(original)["FX"])
    assert point(data)["MY"] == pytest.approx([m * 1e-3 for m in point(original)["MY"]])
    # A spring along a direction is in N/mm, a thousand times the N/m it was; one about an axis in N.mm/rad.
    assert spring(data)["dx"] == pytest.approx(spring(original)["dx"] * 1e3)
    assert spring(data)["drx"] == pytest.approx(spring(original)["drx"] * 1e-3)
    # A surface spring is in N/mm3, along an edge in N/mm2 and N.mm/mm.rad, which is N/rad as before.
    assert _by_name(data["connections"], "Ground")["appliedCondition"]["dz"] == pytest.approx(
        _by_name(original["connections"], "Ground")["appliedCondition"]["dz"] * 1e9
    )
    edge, edge_before = (_by_name(d["connections"], "Edge")["appliedCondition"] for d in (data, original))
    assert (edge["dx"], edge["drz"]) == pytest.approx((edge_before["dx"] * 1e6, edge_before["drz"]))


def _units_of(*names):
    """The Units of a file that assigns the named units alone."""
    f = ifcopenshell.file(schema="IFC4")

    def si(kind, name, prefix=None):
        return f.create_entity("IfcSIUnit", UnitType=kind, Name=name, Prefix=prefix)

    si_units = {
        "m": ("LENGTHUNIT", "METRE"),
        "mm": ("LENGTHUNIT", "METRE", "MILLI"),
        "m3": ("VOLUMEUNIT", "CUBIC_METRE"),
        "kN": ("FORCEUNIT", "NEWTON", "KILO"),
        "MPa": ("PRESSUREUNIT", "PASCAL", "MEGA"),
        "t": ("MASSUNIT", "GRAM", "MEGA"),
    }
    units = [
        si(*si_units[name]) if name in si_units else ifcopenshell.api.unit.add_conversion_based_unit(f, name=name)
        for name in names
    ]
    assignment = f.create_entity("IfcUnitAssignment", Units=units)
    f.create_entity("IfcProject", GlobalId=ifcopenshell.guid.new(), UnitsInContext=assignment)
    return Units(f)


@pytest.mark.parametrize(
    "names, kind, scale, symbol",
    [
        # A modulus is a force per length squared, not in the file's pressure unit.
        (("mm", "kN", "MPa"), "MODULUSOFELASTICITYUNIT", 1e9, "kN/mm2"),
        (("mm", "kN", "MPa"), "SHEARMODULUSUNIT", 1e9, "kN/mm2"),
        # A pressure is in the file's pressure unit, else in SI, not in a force per length squared.
        (("mm", "kN", "MPa"), "PRESSUREUNIT", 1e6, "MPa"),
        (("mm", "kN"), "PRESSUREUNIT", 1.0, "Pa"),
        # Areas, volumes and section properties are in powers of the length unit.
        (("mm",), "AREAUNIT", 1e-6, "mm2"),
        (("mm",), "VOLUMEUNIT", 1e-9, "mm3"),
        (("mm",), "MOMENTOFINERTIAUNIT", 1e-12, "mm4"),
        (("mm",), "SECTIONMODULUSUNIT", 1e-9, "mm3"),
        (("mm",), "WARPINGCONSTANTUNIT", 1e-18, "mm6"),
        (("mm", "kN"), "WARPINGMOMENTUNIT", 1e-3, "kN.mm2"),
        # A density is in kg/m3 whatever the file's mass and volume units, or in lb/ft3 where its lengths are imperial.
        (("mm", "t"), "MASSDENSITYUNIT", 1.0, "kg/m3"),
        (("mm", "pound", "cubic foot"), "MASSDENSITYUNIT", 1.0, "kg/m3"),
        (("inch", "t"), "MASSDENSITYUNIT", 0.45359237 / 0.3048**3, "lb/ft3"),
        ((), "MASSDENSITYUNIT", 1.0, "kg/m3"),
        # A rotational stiffness is per radian, also in a file in degrees.
        (("m", "kN", "degree"), "ROTATIONALSTIFFNESSUNIT", 1e3, "kN.m/rad"),
        (("m", "kN", "degree"), "MODULUSOFROTATIONALSUBGRADEREACTIONUNIT", 1e3, "kN.m/m.rad"),
    ],
)
def test_the_unit_of_a_kind_the_file_assigns_none(names, kind, scale, symbol):
    units = _units_of(*names)
    assert (units.scale(kind), units.symbol(kind)) == (pytest.approx(scale, rel=1e-9, abs=0.0), symbol)


@pytest.mark.parametrize(
    "name, density, symbol",
    [(name, 7849.0, "lb/ft3") for name in ("thou", "inch", "FOOT", "US survey foot", "yard", "mile")]
    + [("shaku", 490.0, "kg/m3")],
)
def test_a_density_of_490_with_no_unit_is_steel_where_the_length_unit_has_an_imperial_name(name, density, symbol):
    units = _units_of("foot")
    units.assigned["LENGTHUNIT"].Name = name
    assert units.read(490.0, "MASSDENSITYUNIT") == pytest.approx(density, abs=0.1)
    assert f"MASSDENSITYUNIT in {symbol}" in units.unassigned_note()


def test_a_density_unit_the_file_assigns_comes_first():
    units = _units_of("foot", "t", "m3")
    f = units.file
    parts = ((units.assigned["MASSUNIT"], 1), (units.assigned["VOLUMEUNIT"], -1))
    elements = [f.create_entity("IfcDerivedUnitElement", Unit=unit, Exponent=power) for unit, power in parts]
    (assignment,) = f.by_type("IfcUnitAssignment")
    assignment.Units = [*assignment.Units, f.create_entity("IfcDerivedUnit", elements, "MASSDENSITYUNIT")]
    assert Units(f).read(7.85, "MASSDENSITYUNIT") == pytest.approx(7850.0)


def test_a_file_in_si_units_has_no_note(shells, caplog):
    with caplog.at_level(logging.WARNING):
        _parse(shells.every_kind())
    assert not [r for r in caplog.records if "assigns no unit" in r.getMessage()]


def test_an_unset_value_is_not_named_in_the_note(shells, caplog):
    # A line load states no moment per length: the file in mm assigns LINEARMOMENTUNIT no unit, but no value of
    # that kind is read, so the note does not name it.
    ifc_file = _in_millimetres(shells.every_kind())
    for load in ifc_file.by_type("IfcStructuralLoadLinearForce"):
        load.LinearMomentX = None
    with caplog.at_level(logging.WARNING):
        _parse(ifc_file)
    (note,) = [r.getMessage() for r in caplog.records if "assigns no unit" in r.getMessage()]
    assert "LINEARFORCEUNIT in N/mm" in note and "LINEARMOMENTUNIT" not in note


def test_unit_scales_and_symbols():
    f = ifcopenshell.file(schema="IFC4")

    def si(kind, name, prefix=None):
        return f.create_entity("IfcSIUnit", UnitType=kind, Name=name, Prefix=prefix)

    def derived(kind, *elements):
        return f.create_entity(
            "IfcDerivedUnit",
            UnitType=kind,
            Elements=[f.create_entity("IfcDerivedUnitElement", Unit=u, Exponent=e) for u, e in elements],
        )

    mm, m, kn = si("LENGTHUNIT", "METRE", "MILLI"), si("LENGTHUNIT", "METRE"), si("FORCEUNIT", "NEWTON", "KILO")
    cases = [
        (si("AREAUNIT", "SQUARE_METRE", "MILLI"), 1e-6, "mm2"),
        (derived("MOMENTOFINERTIAUNIT", (mm, 4)), 1e-12, "mm4"),
        (derived("PLANARFORCEUNIT", (kn, 1), (m, -2)), 1e3, "kN/m2"),
        (derived("TORQUEUNIT", (kn, 1), (m, 1)), 1e3, "kN.m"),
        (si("MASSUNIT", "GRAM", "KILO"), 1.0, "kg"),
        (si("MASSUNIT", "GRAM", "MEGA"), 1e3, "Mg"),
        (derived("MASSDENSITYUNIT", (si("MASSUNIT", "GRAM", "KILO"), 1), (mm, -3)), 1e9, "kg/mm3"),
    ]
    for unit, scale, symbol in cases:
        assert (unit_scale(unit), unit_symbol(unit)) == (pytest.approx(scale), symbol)
    # A unit converted from another: an inch is 0.0254 m, and a pound the kilograms the file states.
    inch = ifcopenshell.api.unit.add_conversion_based_unit(f, name="inch")
    assert (unit_scale(inch), unit_symbol(inch)) == (pytest.approx(0.0254), "in")
    pound = ifcopenshell.api.unit.add_conversion_based_unit(f, name="pound")
    component = pound.ConversionFactor.UnitComponent
    kilograms = pound.ConversionFactor.ValueComponent.wrappedValue * (1.0 if component.Prefix == "KILO" else 1e-3)
    assert unit_scale(pound) == pytest.approx(kilograms) and 0.45 < kilograms < 0.46


def test_the_mesh_size_is_in_the_file_length_unit(shells, tmp_path):
    path = tmp_path / "every_kind.ifc"
    shells.restated(shells.every_kind()).write(str(path))
    project = Ifc2CA(path)
    model = project.get_models()[0]
    mesh = project.create_mesh(model, {"mesh_size": 500})
    assert mesh["name"] == f"Model_{model.id()}_v500"
    assert "mesh_size = 0.5\n" in Path(mesh["script_path"]).read_text()


def _stand_in(data):
    """A stand-in for Code_Aster's result file of one case, in SI: the beam as two line cells and the slab as two
    triangles, each tagged with its group, with one displacement and one set of forces at every node."""
    beam, slab = _by_name(data["members"], "Beam"), _by_name(data["members"], "Slab")
    a, b = np.array(beam["geometry"])
    points = np.array([a, (a + b) / 2, b, *slab["geometry"]], dtype=float)
    mesh = meshlane.Mesh(
        points,
        [("line", np.array([[0, 1], [1, 2]])), ("triangle", np.array([[3, 4, 5], [3, 5, 6]]))],
        point_data={
            "MODEL_DISP": np.array([[0.0, 0.0, -0.002, 0.01, 0.0, 0.0]] * 7),
            "ELEMENT_FORCE": np.array(
                [[1000.0, 0, 0, 0, 2000.0, 0, 0, 0]] * 3 + [[3000.0, 0, 0, 400.0, 0, 0, 0, 0]] * 4
            ),
        },
        cell_data={"cell_tags": [np.array([1, 1]), np.array([2, 2])]},
    )
    mesh.cell_tags = {1: [ca2ifc.getGroupName(beam["ref_id"])], 2: [ca2ifc.getGroupName(slab["ref_id"])]}
    return mesh


def _write_stand_in(ifc_file, tmp_path, monkeypatch):
    """The model's stand-in results written into it, meshed at 500 of its length unit; its project, model and
    mesh."""
    path = tmp_path / "every_kind.ifc"
    ifc_file.write(str(path))
    project = Ifc2CA(path)
    model = project.get_models()[0]
    mesh = project.create_mesh(model, {"mesh_size": 500})
    result = _stand_in(project.parse_model(model))
    (project.folder_path / f"{mesh['name']}_LC.rmed").touch()
    monkeypatch.setattr(meshlane, "read", lambda *args, **kwargs: result)
    monkeypatch.setattr(internal_forces, "read_element_forces", lambda path: element_forces(result))
    project.write_results_to_ifc(mesh, "LoadCase", ["InternalForces", "Displacements"])
    return project, model, mesh


@pytest.fixture
def written(shells, tmp_path, monkeypatch):
    """The restated model's stand-in results written into it, and its project, model and mesh."""
    return _write_stand_in(shells.restated(shells.every_kind()), tmp_path, monkeypatch)


def _assigned(ifc_file):
    (assignment,) = ifc_file.by_type("IfcUnitAssignment")
    return {unit.UnitType: unit_symbol(unit) for unit in assignment.Units}


def test_a_file_that_assigns_every_kind_of_result_a_unit_gets_no_new_unit(shells, tmp_path, monkeypatch):
    before = _assigned(shells.restated(shells.every_kind()))
    project, _, _ = _write_stand_in(shells.restated(shells.every_kind()), tmp_path, monkeypatch)
    assert _assigned(project.file) == before
    assert len(project.file.by_type("IfcUnitAssignment")[0].Units) == len(before)


def test_a_kind_of_result_without_a_unit_is_written_in_the_unit_it_is_read_in_and_that_unit_assigned(
    shells, tmp_path, monkeypatch
):
    # The file is in mm and newtons and assigns no unit to moments, forces per length or moments per length: they
    # are written, and assigned, in units made of millimetres and newtons.
    ifc_file = _in_millimetres(shells.every_kind())
    before = _assigned(ifc_file)
    assert {"TORQUEUNIT", "LINEARFORCEUNIT", "LINEARMOMENTUNIT"}.isdisjoint(before)
    project, model, _ = _write_stand_in(ifc_file, tmp_path, monkeypatch)
    after = _assigned(project.file)
    assert after == before | {"TORQUEUNIT": "N.mm", "LINEARFORCEUNIT": "N/mm", "LINEARMOMENTUNIT": "N.mm/mm"}
    (slab,) = [r for r in project.file.by_type("IfcStructuralSurfaceReaction") if r.Name.startswith("Internal")]
    for value in slab.AppliedLoad.Values:
        # 3000 N/m and 400 N.m/m.
        assert (value.LinearForceX, value.LinearMomentX) == (pytest.approx(3.0), pytest.approx(400.0))
    (beam,) = [r for r in project.file.by_type("IfcStructuralCurveReaction") if r.Name.startswith("Internal")]
    # Its lengths are not restated: the beam is 4 mm long.
    assert [location[0] for location in beam.AppliedLoad.Locations] == pytest.approx([0.0, 2.0, 4.0])
    # Written and read again, the file reads its results as they were computed.
    path = tmp_path / "written.ifc"
    project.file.write(str(path))
    again = Ifc2CA(path)
    data = again.parse_model_results(again.get_models()[0])
    forces = _by_name(_by_name(data["members"], "Slab")["results"], "Internal Forces for LC1 on Slab")
    assert [v["LinearMomentX"] for v in forces["AppliedLoad"]["Values"]] == pytest.approx([400.0] * 4)


def _results(ifc_file, entity, start):
    return [v for v in ifc_file.by_type(entity) if (v.Name or "").startswith(start)]


def test_results_are_written_into_the_file_in_its_units(written):
    project, _, _ = written
    f = project.file
    for value in _results(f, "IfcStructuralLoadSingleDisplacement", "Global Displacements"):
        assert value.DisplacementZ == pytest.approx(-2.0)  # mm
        assert value.RotationalDisplacementRX == pytest.approx(math.degrees(0.01))
    (beam,) = [r for r in f.by_type("IfcStructuralCurveReaction") if r.Name.startswith("Internal Forces")]
    assert [location[0] for location in beam.AppliedLoad.Locations] == pytest.approx([0.0, 2000.0, 4000.0])
    for value in beam.AppliedLoad.Values:
        assert (value.ForceX, value.MomentY) == (pytest.approx(1.0), pytest.approx(2.0))  # kN, kN.m
    # A surface member's forces and moments are per length.
    (slab,) = [r for r in f.by_type("IfcStructuralSurfaceReaction") if r.Name.startswith("Internal Forces")]
    assert {value.is_a() for value in slab.AppliedLoad.Values} == {"IfcStructuralLoadLinearForce"}
    for value in slab.AppliedLoad.Values:
        assert (value.LinearForceX, value.LinearMomentX) == (pytest.approx(3.0), pytest.approx(0.4))  # kN/m, kN.m/m
    assert max(abs(v) for location in slab.AppliedLoad.Locations for v in location) == pytest.approx(4000.0)


def test_results_written_in_the_file_s_units_read_back_in_si(written):
    project, model, _ = written
    data = project.parse_model_results(model)
    slab = _by_name(data["members"], "Slab")["results"]
    forces = _by_name(slab, "Internal Forces for LC1 on Slab")
    assert [v["LinearForceX"] for v in forces["AppliedLoad"]["Values"]] == pytest.approx([3000.0] * 4)
    displacements = _by_name(slab, "Global Displacements for LC1 on Slab")
    assert [v["DisplacementZ"] for v in displacements["AppliedLoad"]["Values"]] == pytest.approx([-0.002] * 4)
    assert forces["result_type"] == "INTERNAL_FORCE"


def test_results_read_as_rows_are_in_the_file_s_units_with_them_in_csv_and_json(written, tmp_path):
    project, _, mesh = written
    rows = project.read_results(mesh, "LoadCase", ["Displacements", "InternalForces"])
    beam = [row for row in rows if row["result"] == "InternalForces" and row["item"] == "Beam"]
    assert [row["s"] for row in beam] == pytest.approx([0.0, 2000.0, 4000.0])
    assert [(row["N"], row["MFY"]) for row in beam] == [pytest.approx((1.0, 2.0))] * 3
    slab = [row for row in rows if row["result"] == "InternalForces" and row["item"] == "Slab"]
    assert slab and [(row["NXX"], row["MXX"]) for row in slab] == [pytest.approx((3.0, 0.4))] * len(slab)
    moved = [row for row in rows if row["result"] == "Displacements"]
    expected = pytest.approx((-2.0, math.degrees(0.01)))
    assert moved and [(row["DZ"], row["DRX"]) for row in moved] == [expected] * len(moved)

    _write_csv(beam, str(tmp_path / "beam.csv"), project.units)
    header = (tmp_path / "beam.csv").read_text(encoding="utf-8").splitlines()[0].split(",")
    assert header[4:9] == ["node", "x [mm]", "y [mm]", "z [mm]", "s [mm]"]
    assert header[9:] == ["N [kN]", "VY [kN]", "VZ [kN]", "MT [kN.m]", "MFY [kN.m]", "MFZ [kN.m]"]
    _write_nested(rows, tmp_path / "rows.json", project.units)
    units = json.loads((tmp_path / "rows.json").read_text(encoding="utf-8"))["units"]
    assert units["DZ"] == "mm" and units["DRX"] == "°" and units["NXX"] == "kN/m" and units["MXX"] == "kN.m/m"
