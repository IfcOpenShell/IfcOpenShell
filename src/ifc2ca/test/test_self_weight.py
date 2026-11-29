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
thickness, along the coefficients in global axes, with g = 9.81 m/s2 in the model's length unit. The load
conversion check counts the weight in the IFC's own totals. The analysis is checked in test_codeaster.py."""

import pytest

from ifc2ca import Ifc2CA
from ifc2ca.ifc2ca import GRAVITY, Ifc2CAError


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


def test_g_is_taken_in_the_models_length_unit(shells):
    ifc_file = shells.l_panels(self_weight=True)
    length = next(u for u in ifc_file.by_type("IfcSIUnit") if u.UnitType == "LENGTHUNIT")
    length.Prefix = "MILLI"
    loads = _by_name(_parse(ifc_file), "Slab")["loads"]["loadsLC"]
    assert loads["FZ"] == [pytest.approx(-shells.STRIP["rho"] * GRAVITY * 1000 * shells.L_T)]


def test_a_case_without_self_weight_adds_none(shells):
    data = _parse(shells.l_panels())
    assert _by_name(data, "Wall")["loads"] is None
    assert data["load_cases"][0]["ifc_totals"][2] == pytest.approx(-shells.L_PRESSURE * shells.L_SPAN * shells.L_WIDTH)


def test_a_material_without_density_is_refused_by_name(shells):
    ifc_file = shells.l_panels(self_weight=True)
    for prop in ifc_file.by_type("IfcPropertySingleValue"):
        if prop.Name == "MassDensity":
            prop.NominalValue = None
    with pytest.raises(Ifc2CAError, match="MassDensity"):
        _parse(ifc_file)
