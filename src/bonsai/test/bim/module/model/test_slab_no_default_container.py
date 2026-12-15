# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
#
# This file is part of Bonsai.
#
# Bonsai is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Bonsai is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Bonsai.  If not, see <http://www.gnu.org/licenses/>.
#
# This file was generated with the assistance of an AI coding tool.

"""Drawing a slab by polyline, or from a loop of walls, with no default
container set must not raise AttributeError on ``container_obj``.

``DumbSlabGenerator`` needs a live IFC file and a relating type to construct,
so the tests call the derive methods as plain functions against a stub
``self`` whose ``create_slab`` records the location it was given."""

from types import SimpleNamespace
from unittest.mock import patch

import pytest

pytestmark = pytest.mark.model


def _point(x, y, z=0.0):
    return SimpleNamespace(x=x, y=y, z=z)


def _generator(container_obj=None):
    generator = SimpleNamespace(container_obj=container_obj, location=None, polyline=None)
    generator.create_slab = lambda: generator.location
    return generator


def _derive_from_polyline(generator, points):
    from bonsai.bim.module.model.slab import DumbSlabGenerator

    props = SimpleNamespace(insertion_polyline=[SimpleNamespace(polyline_points=points)])
    with patch("bonsai.tool.Model.get_polyline_props", return_value=props):
        return DumbSlabGenerator.derive_from_polyline(generator)


def _derive_from_walls(generator, walls, coords):
    from bonsai.bim.module.model.slab import DumbSlabGenerator

    poly = SimpleNamespace(exterior=SimpleNamespace(coords=coords))
    with (
        patch("bonsai.tool.Model.get_connected_walls", return_value=walls),
        patch("bonsai.tool.Model.get_polygons_from_wall_axis", return_value=poly),
        patch("bpy.context", SimpleNamespace(selected_objects=walls)),
    ):
        return DumbSlabGenerator.derive_from_walls(generator)


TRIANGLE = [(0.0, 0.0), (2.0, 0.0), (0.0, 2.0)]


def test_polyline_without_container_uses_first_point_z():
    points = [_point(x, y, 2.5) for x, y in TRIANGLE]
    location = _derive_from_polyline(_generator(), points)
    assert tuple(location) == pytest.approx((0.0, 0.0, 2.5))


def test_polyline_with_container_uses_container_z():
    points = [_point(x, y, 2.5) for x, y in TRIANGLE]
    container = SimpleNamespace(location=SimpleNamespace(z=3.0))
    location = _derive_from_polyline(_generator(container), points)
    assert tuple(location) == pytest.approx((0.0, 0.0, 3.0))


def test_walls_without_container_uses_wall_base_z():
    walls = [SimpleNamespace(location=SimpleNamespace(z=1.2))]
    location = _derive_from_walls(_generator(), walls, TRIANGLE + [TRIANGLE[0]])
    assert tuple(location) == pytest.approx((0.0, 0.0, 1.2))
