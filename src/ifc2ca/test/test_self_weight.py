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
thickness, along the coefficients in global axes, with g = 9.81 m/s2, as every value is read in SI units
(units.py). The load conversion check counts the weight in the IFC's own totals. The analysis is checked in
test_codeaster.py."""

import ifcopenshell.api.unit
import pytest

from ifc2ca import Ifc2CA
from ifc2ca.errors import Ifc2CAError
from ifc2ca.loads import GRAVITY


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


def _derived(ifc_file, unit_type, *elements):
    return ifc_file.create_entity(
        "IfcDerivedUnit",
        UnitType=unit_type,
        Elements=[ifc_file.create_entity("IfcDerivedUnitElement", Unit=u, Exponent=e) for u, e in elements],
    )


def _set_density(ifc_file, value):
    prop = next(p for p in ifc_file.by_type("IfcPropertySingleValue") if p.Name == "MassDensity")
    prop.NominalValue = ifc_file.create_entity("IfcMassDensityMeasure", value)


def test_a_density_in_tonnes_per_cubic_metre_weighs_as_in_kilograms(shells):
    # The panels' density stated in t/m3, as structural models often state it: the same weight.
    ifc_file = shells.l_panels(self_weight=True)
    tonne, metre = _si(ifc_file, "MASSUNIT", "GRAM", "MEGA"), _si(ifc_file, "LENGTHUNIT", "METRE")
    _with_units(ifc_file, MASSDENSITYUNIT=_derived(ifc_file, "MASSDENSITYUNIT", (tonne, 1), (metre, -3)))
    _set_density(ifc_file, shells.STRIP["rho"] / 1000)
    loads = _by_name(_parse(ifc_file), "Slab")["loads"]["loadsLC"]
    assert loads["FZ"] == [pytest.approx(-shells.STRIP["rho"] * GRAVITY * shells.L_T)]


def test_an_imperial_beam_weighs_in_newtons_per_metre(shells):
    # Inches, and a density in pounds per cubic inch: ifc2ca reads both in SI, so the beam weighs its density in
    # kg/m3 times g times its area in m2, in N/m. The pound is the kilograms the file states.
    b = shells.Builder("An imperial beam under its own weight")
    profile = b.f.create_entity("IfcRectangleProfileDef", ProfileType="AREA", ProfileName="R", XDim=6.0, YDim=12.0)
    beam = b.beam("Beam", (0, 0, 0), (120, 0, 0), (0, 0, 1), profile)
    b.point_connection("Fixed", (0, 0, 0), "fixed", [(beam, "none")])
    b.load_case("LC1", [], self_weight=(0.0, 0.0, -1.0))
    ifc_file = b.finish()
    inch, pound = (ifcopenshell.api.unit.add_conversion_based_unit(ifc_file, name=n) for n in ("inch", "pound"))
    _with_units(
        ifc_file, LENGTHUNIT=inch, MASSDENSITYUNIT=_derived(ifc_file, "MASSDENSITYUNIT", (pound, 1), (inch, -3))
    )
    component = pound.ConversionFactor.UnitComponent
    kilograms = pound.ConversionFactor.ValueComponent.wrappedValue * (1.0 if component.Prefix == "KILO" else 1e-3)
    rho = shells.CONCRETE["rho"]
    _set_density(ifc_file, rho * 0.0254**3 / kilograms)
    loads = _by_name(_parse(ifc_file), "Beam")["loads"]["loadsLC"]
    assert loads["FZ"] == [pytest.approx(-rho * GRAVITY * (6.0 * 0.0254) * (12.0 * 0.0254))]


def test_a_case_without_self_weight_adds_none(shells):
    data = _parse(shells.l_panels())
    assert _by_name(data, "Wall")["loads"] is None
    assert data["load_cases"][0]["ifc_totals"][2] == pytest.approx(-shells.L_PRESSURE * shells.L_SPAN * shells.L_WIDTH)


def _without_density(ifc_file):
    props = [prop for prop in ifc_file.by_type("IfcPropertySingleValue") if prop.Name == "MassDensity"]
    assert props
    for prop in props:
        prop.NominalValue = None
    return ifc_file


def test_a_material_without_density_is_refused_when_a_case_includes_self_weight(shells):
    ifc_file = _without_density(shells.l_panels(self_weight=True))
    (material,) = ifc_file.by_type("IfcMaterial")
    with pytest.raises(Ifc2CAError) as raised:
        _parse(ifc_file)
    message = str(raised.value)
    assert message.startswith("Load case(s) LC1 include self-weight, and 1 material(s) state no MassDensity")
    assert f"IfcMaterial #{material.id()} 'Material': " in message
    assert "'Wall'" in message and "'Slab'" in message


def test_a_material_without_density_is_read_when_no_case_includes_self_weight(shells):
    data = _parse(_without_density(shells.l_panels()))
    assert _by_name(data, "Wall")["loads"] is None
