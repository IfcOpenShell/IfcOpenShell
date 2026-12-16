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

"""A load case's SelfWeightCoefficients load every member with its own weight: per length along a curve member,
density times g times the section's area, and per area over a surface member, density times g times its
thickness, along the coefficients in global axes, with g = 9.81 m/s2 taken as the weight of the model's mass unit
in its force unit. The load conversion check counts the weight in the IFC's own totals. The analysis is checked in
test_codeaster.py."""

import ifcopenshell.api.unit
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.ifc2ca import GRAVITY


def _parse(ifc_file):
    project = Ifc2CA(ifc_file=ifc_file)
    return project.parse_model(project.get_models()[0])


def _by_name(data, name):
    return next(m for m in data["members"] if m["Name"] == name)


def test_each_panel_carries_its_weight_per_area(shells):
    data = _parse(shells.l_panels(self_weight=True))
    rho, t = shells.STRIP["rho"], shells.L_T
    for name in ("Wall", "Slab"):
        loads = _by_name(data, name)["loads"]["loadsLC"]
        assert set(loads) == {"FZ"}
        assert loads["FZ"] == [pytest.approx(-rho * GRAVITY * t)]


def test_the_ifc_totals_hold_the_weight_and_its_moment(shells):
    data = _parse(shells.l_panels(self_weight=True))
    rho, t, s, h, w = shells.STRIP["rho"], shells.L_T, shells.L_SPAN, shells.L_HEIGHT, shells.L_WIDTH
    wall, slab = rho * GRAVITY * t * w * h, rho * GRAVITY * t * w * s
    fx, fy, fz, mx, my, mz = data["load_cases"][0]["ifc_totals"]
    assert (fx, fy, fz) == pytest.approx((0.0, 0.0, -(wall + slab)))
    # moments of the downward weights about the origin, at the panels' centroids (w/2, 0, h/2) and (w/2, s/2, h)
    assert (mx, my, mz) == pytest.approx((-slab * s / 2, (wall + slab) * w / 2, 0.0))


def test_a_beam_carries_its_weight_per_length(shells):
    b = shells.Builder("A beam under its own weight")
    profile = b.f.create_entity("IfcRectangleProfileDef", ProfileType="AREA", ProfileName="R", XDim=0.3, YDim=0.5)
    beam = b.beam("Beam", (0, 0, 0), (4, 0, 0), (0, 0, 1), profile)
    b.point_connection("Fixed", (0, 0, 0), "fixed", [(beam, "none")])
    b.load_case("LC1", [], self_weight=(0.0, 0.0, -1.0))
    loads = _by_name(_parse(b.finish()), "Beam")["loads"]["loadsLC"]
    assert set(loads) == {"FZ"}
    assert loads["FZ"] == [pytest.approx(-shells.CONCRETE["rho"] * GRAVITY * 0.3 * 0.5)]


def _with_units(ifc_file, **units):
    """Replace the file's units of the given types (LENGTHUNIT=..., one entity each) in its unit assignment."""
    (assignment,) = ifc_file.by_type("IfcUnitAssignment")
    assignment.Units = [u for u in assignment.Units if u.UnitType not in units] + list(units.values())
    return ifc_file


def _si(ifc_file, unit_type, name, prefix=None):
    return ifc_file.create_entity("IfcSIUnit", UnitType=unit_type, Prefix=prefix, Name=name)


def test_g_does_not_depend_on_the_length_unit(shells):
    # Millimetres with kilograms and newtons: a kilogram weighs g newtons, so the weight per area is rho g t in
    # N per square millimetre whatever the length unit.
    ifc_file = shells.l_panels(self_weight=True)
    _with_units(ifc_file, LENGTHUNIT=_si(ifc_file, "LENGTHUNIT", "METRE", "MILLI"))
    loads = _by_name(_parse(ifc_file), "Slab")["loads"]["loadsLC"]
    assert loads["FZ"] == [pytest.approx(-shells.STRIP["rho"] * GRAVITY * shells.L_T)]


def test_a_tonne_weighs_1000_g_newtons(shells):
    # Millimetres, tonnes and newtons, as structural models often are.
    ifc_file = shells.l_panels(self_weight=True)
    _with_units(
        ifc_file,
        LENGTHUNIT=_si(ifc_file, "LENGTHUNIT", "METRE", "MILLI"),
        MASSUNIT=_si(ifc_file, "MASSUNIT", "GRAM", "MEGA"),
    )
    loads = _by_name(_parse(ifc_file), "Slab")["loads"]["loadsLC"]
    assert loads["FZ"] == [pytest.approx(-shells.STRIP["rho"] * GRAVITY * 1000 * shells.L_T)]


def test_a_pound_weighs_a_pound_force(shells):
    # Inches, pounds and pound-force: a pound weighs g times its kilograms over the newtons of a pound-force, one
    # pound-force to three digits, so a beam weighs its density times its area in pound-force per inch. The
    # factors are the ones the file states (IfcOpenShell's pound is 0.454 kg).
    b = shells.Builder("An imperial beam under its own weight")
    profile = b.f.create_entity("IfcRectangleProfileDef", ProfileType="AREA", ProfileName="R", XDim=6.0, YDim=12.0)
    beam = b.beam("Beam", (0, 0, 0), (120, 0, 0), (0, 0, 1), profile)
    b.point_connection("Fixed", (0, 0, 0), "fixed", [(beam, "none")])
    b.load_case("LC1", [], self_weight=(0.0, 0.0, -1.0))
    ifc_file = b.finish()
    units = {
        name: ifcopenshell.api.unit.add_conversion_based_unit(ifc_file, name=name) for name in ("inch", "pound", "lbf")
    }
    _with_units(ifc_file, LENGTHUNIT=units["inch"], MASSUNIT=units["pound"], FORCEUNIT=units["lbf"])
    loads = _by_name(_parse(ifc_file), "Beam")["loads"]["loadsLC"]
    kilograms, newtons = (units[n].ConversionFactor.ValueComponent.wrappedValue for n in ("pound", "lbf"))
    pound_weighs = GRAVITY * kilograms / newtons
    assert pound_weighs == pytest.approx(1.0, abs=2e-3)
    assert loads["FZ"] == [pytest.approx(-shells.CONCRETE["rho"] * pound_weighs * 6.0 * 12.0)]


def test_a_case_without_self_weight_adds_none(shells):
    data = _parse(shells.l_panels())
    assert _by_name(data, "Wall")["loads"] is None
    assert data["load_cases"][0]["ifc_totals"][2] == pytest.approx(-shells.L_PRESSURE * shells.L_SPAN * shells.L_WIDTH)


def test_a_material_without_density_weighs_nothing_with_a_warning(shells, caplog):
    ifc_file = shells.l_panels(self_weight=True)
    for prop in ifc_file.by_type("IfcPropertySingleValue"):
        if prop.Name == "MassDensity":
            prop.NominalValue = None
    data = _parse(ifc_file)
    assert _by_name(data, "Wall")["loads"]["loadsLC"] == {}
    assert data["load_cases"][0]["ifc_totals"] == pytest.approx([0.0] * 6)
    assert "Material 'Material' states no MassDensity" in caplog.text
