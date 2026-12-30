# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2023 Dion Moult <dion@thinkmoult.com>, @Andrej730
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

from math import degrees, sqrt
from typing import Any, Union

import numpy as np
import pytest

import ifcopenshell.geom
import ifcopenshell.util.shape
import test.bootstrap
from ifcopenshell.util.shape_builder import (
    ShapeBuilder,
    V,
    arc_to_polyline_points,
    is_x,
    np_angle,
    np_to_3d,
    polygonal_face_set_to_faceted_brep,
)


class TestArcToPolylinePoints:
    def test_quarter_arc_2d_samples_n_plus_one_points(self):
        # Quarter arc from (1,0) through (cos45°, sin45°) to (0,1) — unit circle.
        sqrt_half = sqrt(0.5)
        points = arc_to_polyline_points((1.0, 0.0), (sqrt_half, sqrt_half), (0.0, 1.0), 8)
        assert len(points) == 9
        assert points[0] == pytest.approx((1.0, 0.0), abs=1e-9)
        assert points[-1] == pytest.approx((0.0, 1.0), abs=1e-9)
        for x, y in points:
            assert x * x + y * y == pytest.approx(1.0, abs=1e-9)

    def test_collinear_inputs_fall_back_to_straight_chord(self):
        points = arc_to_polyline_points((0.0, 0.0), (1.0, 0.0), (2.0, 0.0), 16)
        assert points == [(0.0, 0.0), (2.0, 0.0)]

    def test_3d_inputs_with_constant_z_preserved(self):
        points = arc_to_polyline_points((1.0, 0.0, 5.0), (0.7071, 0.7071, 5.0), (0.0, 1.0, 5.0), 4)
        assert len(points) == 5
        assert all(p[2] == 5.0 for p in points)

    def test_3d_inputs_with_mismatched_z_raises(self):
        with pytest.raises(ValueError, match="XY plane"):
            arc_to_polyline_points((1.0, 0.0, 0.0), (0.0, 1.0, 1.0), (-1.0, 0.0, 0.0))

    def test_3d_inputs_with_near_equal_z_pass_within_tolerance(self):
        # Real IFC files often have float noise of ~1e-15 in Z values that the
        # author meant to be identical — kernel transforms introduce it. The
        # planar check tolerates this rather than rejecting valid input.
        sqrt_half = sqrt(0.5)
        points = arc_to_polyline_points(
            (1.0, 0.0, 5.0), (sqrt_half, sqrt_half, 5.0 + 1e-15), (0.0, 1.0, 5.0 - 2e-16), 4
        )
        assert len(points) == 5

    def test_subdivisions_zero_raises(self):
        with pytest.raises(ValueError, match="subdivisions"):
            arc_to_polyline_points((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), 0)


class TestPolygonalFaceSetToFacetedBrep(test.bootstrap.IFC4):
    def test_triangulated_face_set_preserves_coordinates(self):
        coords = self.file.create_entity(
            "IfcCartesianPointList3D",
            CoordList=((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.5, 0.5, 1.0)),
        )
        face_set = self.file.create_entity(
            "IfcTriangulatedFaceSet", Coordinates=coords, CoordIndex=[(1, 2, 4), (2, 3, 4), (3, 1, 4), (1, 3, 2)]
        )

        brep = polygonal_face_set_to_faceted_brep(face_set)

        assert brep.is_a("IfcFacetedBrep")
        assert len(brep.Outer.CfsFaces) == 4
        # Every CoordList vertex appears in the brep at the same coordinate.
        brep_points = {tuple(p.Coordinates) for f in brep.Outer.CfsFaces for p in f.Bounds[0].Bound.Polygon}
        assert (0.0, 0.0, 0.0) in brep_points
        assert (1.0, 0.0, 0.0) in brep_points
        assert (0.0, 1.0, 0.0) in brep_points
        assert (0.5, 0.5, 1.0) in brep_points

    def test_polygonal_face_set_with_voids_preserves_inner_bounds(self):
        # Quad with a triangular hole through it.
        coords = self.file.create_entity(
            "IfcCartesianPointList3D",
            CoordList=(
                (0.0, 0.0, 0.0),
                (4.0, 0.0, 0.0),
                (4.0, 4.0, 0.0),
                (0.0, 4.0, 0.0),
                (1.0, 1.0, 0.0),
                (3.0, 1.0, 0.0),
                (2.0, 3.0, 0.0),
            ),
        )
        face = self.file.create_entity(
            "IfcIndexedPolygonalFaceWithVoids",
            CoordIndex=(1, 2, 3, 4),
            InnerCoordIndices=[(5, 6, 7)],
        )
        face_set = self.file.create_entity("IfcPolygonalFaceSet", Coordinates=coords, Faces=[face])

        brep = polygonal_face_set_to_faceted_brep(face_set)

        assert len(brep.Outer.CfsFaces) == 1
        bounds = brep.Outer.CfsFaces[0].Bounds
        # Outer + 1 inner bound.
        assert len(bounds) == 2
        outer = next(b for b in bounds if b.is_a("IfcFaceOuterBound"))
        inner = next(b for b in bounds if not b.is_a("IfcFaceOuterBound"))
        assert len(outer.Bound.Polygon) == 4
        assert len(inner.Bound.Polygon) == 3

    def test_wrong_class_raises_typeerror(self):
        # An IfcCartesianPointList3D is not a face set.
        not_a_face_set = self.file.create_entity("IfcCartesianPointList3D", CoordList=((0.0, 0.0, 0.0),))
        with pytest.raises(TypeError, match="IfcPolygonalFaceSet"):
            polygonal_face_set_to_faceted_brep(not_a_face_set)

    def test_out_of_range_index_raises_valueerror(self):
        coords = self.file.create_entity("IfcCartesianPointList3D", CoordList=((0.0, 0.0, 0.0),))
        # CoordIndex 5 doesn't exist in a 1-vertex coord list.
        face_set = self.file.create_entity("IfcTriangulatedFaceSet", Coordinates=coords, CoordIndex=[(1, 1, 5)])
        with pytest.raises(ValueError, match="outside CoordList range"):
            polygonal_face_set_to_faceted_brep(face_set)

    def test_triangulated_face_set_resolves_pn_index(self):
        # Two tetrahedra share one point list; PnIndex picks the second one.
        tetrahedron = ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
        shifted = tuple((x + 10.0, y, z) for x, y, z in tetrahedron)
        triangles = [(1, 3, 2), (1, 2, 4), (2, 3, 4), (3, 1, 4)]
        coords = self.file.create_entity("IfcCartesianPointList3D", CoordList=tetrahedron + shifted)
        face_set = self.file.create_entity(
            "IfcTriangulatedFaceSet", Coordinates=coords, CoordIndex=triangles, PnIndex=(5, 6, 7, 8)
        )

        brep = polygonal_face_set_to_faceted_brep(face_set)

        loops = [[tuple(p.Coordinates) for p in f.Bounds[0].Bound.Polygon] for f in brep.Outer.CfsFaces]
        assert loops == [[shifted[i - 1] for i in triangle] for triangle in triangles]

    def test_polygonal_face_set_resolves_pn_index(self):
        # Quad with a triangular hole; the point list is stored in reverse and PnIndex restores the order.
        quad = ((0.0, 0.0, 0.0), (4.0, 0.0, 0.0), (4.0, 4.0, 0.0), (0.0, 4.0, 0.0))
        hole = ((1.0, 1.0, 0.0), (3.0, 1.0, 0.0), (2.0, 3.0, 0.0))
        coords = self.file.create_entity("IfcCartesianPointList3D", CoordList=(quad + hole)[::-1])
        face = self.file.create_entity(
            "IfcIndexedPolygonalFaceWithVoids", CoordIndex=(1, 2, 3, 4), InnerCoordIndices=[(5, 6, 7)]
        )
        face_set = self.file.create_entity(
            "IfcPolygonalFaceSet", Coordinates=coords, Faces=[face], PnIndex=(7, 6, 5, 4, 3, 2, 1)
        )

        brep = polygonal_face_set_to_faceted_brep(face_set)

        outer, inner = brep.Outer.CfsFaces[0].Bounds
        assert tuple(tuple(p.Coordinates) for p in outer.Bound.Polygon) == quad
        assert tuple(tuple(p.Coordinates) for p in inner.Bound.Polygon) == hole

    def test_out_of_range_pn_index_raises_valueerror(self):
        coords = self.file.create_entity(
            "IfcCartesianPointList3D", CoordList=((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
        )
        # PnIndex 4 doesn't exist in a 3-vertex coord list.
        face_set = self.file.create_entity(
            "IfcTriangulatedFaceSet", Coordinates=coords, CoordIndex=[(1, 2, 3)], PnIndex=(1, 2, 4)
        )
        with pytest.raises(ValueError, match="outside CoordList range"):
            polygonal_face_set_to_faceted_brep(face_set)
        # CoordIndex 3 doesn't exist in a 2-entry PnIndex.
        face_set = self.file.create_entity(
            "IfcTriangulatedFaceSet", Coordinates=coords, CoordIndex=[(1, 2, 3)], PnIndex=(1, 2)
        )
        with pytest.raises(ValueError, match="outside PnIndex range"):
            polygonal_face_set_to_faceted_brep(face_set)


class TestRectangle(test.bootstrap.IFC4):
    def test_get_rectangle_coords(self):
        builder = ShapeBuilder(self.file)

        # 2D.
        coords = builder.get_rectangle_coords((1, 2), (3, 4))
        assert np.allclose(coords, [[3.0, 4.0], [4.0, 4.0], [4.0, 6.0], [3.0, 6.0]])

        # 3D, XY plane.
        coords = builder.get_rectangle_coords((1, 2, 0), (3, 4, 0))
        assert np.allclose(coords, [[3.0, 4.0, 0.0], [4.0, 4.0, 0.0], [4.0, 6.0, 0.0], [3.0, 6.0, 0.0]])

        # 3D, XZ plane.
        coords = builder.get_rectangle_coords((1, 0, 2), (3, 0, 4))
        assert np.allclose(coords, [[3.0, 0.0, 4.0], [4.0, 0.0, 4.0], [4.0, 0.0, 6.0], [3.0, 0.0, 6.0]])


class TestCreatePolyline(test.bootstrap.IFC4):
    def test_simple_polyline(self):
        builder = ShapeBuilder(self.file)

        # rectangle
        points = V([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])
        position = (2.0, 0.0)
        polyline = builder.polyline(points, closed=True, position_offset=position)

        points += position
        assert np.allclose(points, polyline.Points.CoordList)
        # use 1 line index if there are no arcs
        assert len(polyline.Segments) == 1
        segment = polyline.Segments[0]
        assert segment.is_a("IfcLineIndex")
        assert segment.wrappedValue == (1, 2, 3, 4, 1)

    def test_polyline_with_arc(self):
        builder = ShapeBuilder(self.file)

        points = V([(1, 0), (0.707, 0.707), (0, 1), (0, 2)])
        position = (2, 0)
        arc_points = (1,)
        # 4=IfcIndexedPolyCurve(# 3,(IfcArcIndex((1,2,3)),IfcLineIndex((3,4,1))),$)
        polyline = builder.polyline(points, closed=False, position_offset=position, arc_points=arc_points)
        points += position
        assert np.allclose(points, polyline.Points.CoordList)
        assert len(polyline.Segments) == 2

        segment = polyline.Segments[0]
        assert segment.is_a("IfcArcIndex")
        assert segment.wrappedValue == (1, 2, 3)

        segment = polyline.Segments[1]
        assert segment.is_a("IfcLineIndex")
        assert segment.wrappedValue == (3, 4)

    def test_closed_polyline_ending_with_arc(self):
        builder = ShapeBuilder(self.file)

        points = V([(0, 0), (1, 0), (0.5, 0.5)])
        position = (2, 0)
        arc_points = (2,)
        # 4=IfcIndexedPolyCurve(#3,(IfcLineIndex((1,2)),IfcArcIndex((2,3,1))),$)
        polyline = builder.polyline(points, closed=True, position_offset=position, arc_points=arc_points)
        points += position
        assert np.allclose(points, polyline.Points.CoordList)
        assert len(polyline.Segments) == 2

        segment = polyline.Segments[0]
        assert segment.is_a("IfcLineIndex")
        assert segment.wrappedValue == (1, 2)

        segment = polyline.Segments[1]
        assert segment.is_a("IfcArcIndex")
        assert segment.wrappedValue == (2, 3, 1)


class TestMirror(test.bootstrap.IFC4):
    def test_mirror(self):
        builder = ShapeBuilder(self.file)
        rectangle = builder.rectangle(size=(100, 100))
        assert np.allclose(rectangle.Points.CoordList, ((0.0, 0.0), (100.0, 0.0), (100.0, 100.0), (0.0, 100.0)))
        builder.mirror(rectangle, mirror_axes=(1, 0))
        assert np.allclose(rectangle.Points.CoordList, ((0.0, 0.0), (-100.0, 0.0), (-100.0, 100.0), (0.0, 100.0)))


class TestVertex(test.bootstrap.IFC4):
    def test_run(self):
        builder = ShapeBuilder(self.file)
        vertex = builder.vertex((1, 2, 3))
        assert np.allclose(vertex.VertexGeometry.Coordinates, (1, 2, 3))


class TestEdge(test.bootstrap.IFC4):
    def test_run(self):
        builder = ShapeBuilder(self.file)
        edge = builder.edge((1, 0, 0), (1, 2, 3))
        assert np.allclose(edge.EdgeStart.VertexGeometry.Coordinates, (1, 0, 0))
        assert np.allclose(edge.EdgeEnd.VertexGeometry.Coordinates, (1, 2, 3))


class TestFace(test.bootstrap.IFC4):
    def test_run(self):
        builder = ShapeBuilder(self.file)
        face = builder.face(((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)))
        assert np.allclose(face.Bounds[0].Bound.Polygon[0], (0, 0, 0))
        assert np.allclose(face.Bounds[0].Bound.Polygon[1], (1, 0, 0))
        assert np.allclose(face.Bounds[0].Bound.Polygon[2], (1, 1, 0))
        assert np.allclose(face.Bounds[0].Bound.Polygon[3], (0, 1, 0))

    def test_a_face_with_a_hole(self):
        builder = ShapeBuilder(self.file)
        hole = ((0.2, 0.2, 0), (0.2, 0.4, 0), (0.4, 0.4, 0))
        face = builder.face(((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)), [hole])
        assert face.Bounds[0].is_a("IfcFaceOuterBound")
        assert face.Bounds[1].is_a() == "IfcFaceBound"
        assert np.allclose([p.Coordinates for p in face.Bounds[1].Bound.Polygon], hole)


class TestFaceSurface(test.bootstrap.IFC4):
    # IfcStructuralItem, Topology Representation: surface members and connections shall be an
    # IfcFaceSurface whose surface is the reference surface, its bounds edges as for curve items
    def test_run(self):
        builder = ShapeBuilder(self.file)
        points = ((0, 0, 0), (2, 0, 0), (2, 1, 0), (0, 1, 0))
        face = builder.face_surface(points)
        assert face.is_a("IfcFaceSurface")
        assert face.FaceSurface.is_a("IfcPlane")
        assert np.allclose(face.FaceSurface.Position.Location.Coordinates, (0, 0, 0))
        assert np.allclose(face.FaceSurface.Position.Axis.DirectionRatios, (0, 0, 1))
        loop = face.Bounds[0].Bound
        assert loop.is_a("IfcEdgeLoop")
        # EdgeStart and EdgeEnd of an IfcOrientedEdge are derived from its EdgeElement
        ends_of = lambda e: (
            (e.EdgeElement.EdgeStart, e.EdgeElement.EdgeEnd)[:: 1 if e.Orientation else -1]
            if e.is_a("IfcOrientedEdge")
            else (e.EdgeStart, e.EdgeEnd)
        )
        starts = [ends_of(e)[0] for e in loop.EdgeList]
        ends = [ends_of(e)[1] for e in loop.EdgeList]
        assert all(v.is_a("IfcVertexPoint") for v in starts)
        assert np.allclose([v.VertexGeometry.Coordinates for v in starts], points)
        # Neighbouring edges share their vertices
        assert ends == starts[1:] + starts[:1]

    def test_normal_follows_the_winding(self):
        builder = ShapeBuilder(self.file)
        face = builder.face_surface(((0, 0, 0), (0, 1, 0), (2, 1, 0), (2, 0, 0)))
        assert np.allclose(face.FaceSurface.Position.Axis.DirectionRatios, (0, 0, -1))

    def test_a_face_away_from_the_origin_and_out_of_the_horizontal(self):
        builder = ShapeBuilder(self.file)
        face = builder.face_surface(((1, 2, 3), (4, 2, 3), (4, 2, 5), (1, 2, 5)))
        position = face.FaceSurface.Position
        assert np.allclose(position.Location.Coordinates, (1, 2, 3))
        assert np.allclose(position.Axis.DirectionRatios, (0, -1, 0))
        assert np.allclose(position.RefDirection.DirectionRatios, (1, 0, 0))

    def test_points_in_a_line_are_refused(self):
        builder = ShapeBuilder(self.file)
        with pytest.raises(ValueError):
            builder.face_surface(((0, 0, 0), (1, 0, 0), (2, 0, 0)))

    def test_points_out_of_one_plane_are_refused(self):
        builder = ShapeBuilder(self.file)
        with pytest.raises(ValueError):
            builder.face_surface(((0, 0, 0), (1, 0, 0), (1, 1, 0.01), (0, 1, 0)))

    def test_a_face_with_a_hole(self):
        builder = ShapeBuilder(self.file)
        hole = ((1, 0.2, 0), (0.5, 0.2, 0), (0.5, 0.8, 0), (1, 0.8, 0))
        face = builder.face_surface(((0, 0, 0), (2, 0, 0), (2, 1, 0), (0, 1, 0)), [hole])
        assert face.Bounds[0].is_a("IfcFaceOuterBound")
        assert face.Bounds[1].is_a() == "IfcFaceBound"
        loop = face.Bounds[1].Bound
        assert loop.is_a("IfcEdgeLoop")
        starts = [e.EdgeElement.EdgeStart.VertexGeometry.Coordinates for e in loop.EdgeList]
        assert np.allclose(starts, hole)

    def test_a_hole_out_of_the_plane_is_refused(self):
        builder = ShapeBuilder(self.file)
        hole = ((1, 0.2, 0.1), (0.5, 0.2, 0.1), (0.5, 0.8, 0.1))
        with pytest.raises(ValueError):
            builder.face_surface(((0, 0, 0), (2, 0, 0), (2, 1, 0), (0, 1, 0)), [hole])

    def test_the_local_axes_of_a_face_being_replaced_are_kept(self):
        # A structural surface member's plane gives its local axes: editing its outline must not turn them
        builder = ShapeBuilder(self.file)
        face = builder.face_surface(((0, 0, 0), (0, 1, 0), (3, 1, 0), (3, 0, 0)), normal=(0, 0, 1), x_axis=(0, 1, 0))
        position = face.FaceSurface.Position
        assert np.allclose(position.Axis.DirectionRatios, (0, 0, 1))
        assert np.allclose(position.RefDirection.DirectionRatios, (0, 1, 0))
        # Reversed to wind round the normal, so the face still follows its plane
        starts = [e.EdgeElement.EdgeStart.VertexGeometry.Coordinates for e in face.Bounds[0].Bound.EdgeList]
        assert np.allclose(starts, ((3, 0, 0), (3, 1, 0), (0, 1, 0), (0, 0, 0)))

    def test_an_x_axis_off_the_plane_is_projected_into_it(self):
        builder = ShapeBuilder(self.file)
        face = builder.face_surface(((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)), x_axis=(1, 1, 5))
        assert np.allclose(face.FaceSurface.Position.RefDirection.DirectionRatios, np.array((1, 1, 0)) / np.sqrt(2))

    def test_an_x_axis_along_the_normal_is_ignored(self):
        builder = ShapeBuilder(self.file)
        face = builder.face_surface(((0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)), x_axis=(1, 0, 0))
        assert np.allclose(face.FaceSurface.Position.RefDirection.DirectionRatios, (0, 1, 0))


class TestGetMeshBoundaries:
    # A square of 3 x 3 vertices, numbered row by row, in eight triangles winding anticlockwise seen from +Z
    VERTICES = [(x, y, 0) for y in range(3) for x in range(3)]
    TRIANGLES = [
        (0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (3, 4, 7), (3, 7, 6), (4, 5, 8), (4, 8, 7)
    ]  # fmt: skip

    def test_a_single_polygon_is_its_own_boundary(self):
        outer, inners = ShapeBuilder.get_mesh_boundaries(self.VERTICES, [(0, 2, 8, 6)])
        assert outer == [0, 2, 8, 6]
        assert inners == []

    def test_triangles_make_one_boundary(self):
        outer, inners = ShapeBuilder.get_mesh_boundaries(self.VERTICES, self.TRIANGLES)
        assert outer == [0, 1, 2, 5, 8, 7, 6, 3]
        assert inners == []

    def test_a_hole(self):
        # A 4 x 4 square of vertices with the middle square left out
        vertices = [(x, y, 0) for y in range(4) for x in range(4)]
        quads = [(x + 4 * y, x + 1 + 4 * y, x + 5 + 4 * y, x + 4 + 4 * y) for y in range(3) for x in range(3)]
        quads.remove((5, 6, 10, 9))
        outer, inners = ShapeBuilder.get_mesh_boundaries(vertices, quads)
        assert outer == [0, 1, 2, 3, 7, 11, 15, 14, 13, 12, 8, 4]
        assert len(inners) == 1
        # The hole winds the other way
        assert inners[0][inners[0].index(5) :] + inners[0][: inners[0].index(5)] == [5, 9, 10, 6]

    def test_two_separate_faces_are_refused(self):
        with pytest.raises(ValueError):
            ShapeBuilder.get_mesh_boundaries(self.VERTICES, [(0, 1, 3), (5, 8, 7)])

    def test_faces_touching_at_a_corner_are_refused(self):
        with pytest.raises(ValueError):
            ShapeBuilder.get_mesh_boundaries(self.VERTICES, [(0, 1, 4, 3), (4, 5, 8, 7)])

    def test_no_polygons_are_refused(self):
        with pytest.raises(ValueError):
            ShapeBuilder.get_mesh_boundaries(self.VERTICES, [])


class TestCalculateTransitions(test.bootstrap.IFC4):
    def calculate_and_test(self, params: dict[str, Any], length: Union[float, None]):
        np_X, np_Y = 0, 1
        np_XY = slice(2)
        np_YX = [1, 0]

        end_profile = params["end_profile"]
        start_half_dim: np.ndarray = params["start_half_dim"]
        end_half_dim: np.ndarray = params["end_half_dim"]
        offset: np.ndarray = params["offset"]
        offset = offset if not end_profile else offset[np_YX]
        angle = params["angle"]

        calculated_length = self.builder.mep_transition_calculate(**params)
        if length is None:
            assert calculated_length is None
            return

        assert calculated_length is not None and is_x(calculated_length, length)

        # angle confirmation methods:
        # A - between two profiles of different dimensions
        # B - between two profiles of same dimensions, no offset by x
        # C - between two profiles of same dimensions, has offset by x
        diff = np.subtract(start_half_dim[np_XY], end_half_dim[np_XY])
        same_dimension = is_x(diff[np_X] if not end_profile else diff[np_Y], 0)
        if not same_dimension:
            confirmation_method = "A"
        else:
            confirmation_method = "B" if is_x(offset[np_X], 0) else "C"

        if confirmation_method == "A":
            A = (end_half_dim if end_profile else start_half_dim) * (1, 0, 0)
            end_profile_offset = np_to_3d(offset, length)
            D = (start_half_dim if end_profile else end_half_dim) * (1, 0, 0)
            B, C = -A, -D
            C += end_profile_offset
            D += end_profile_offset
            tested_angle = degrees(np_angle(A - D, B - C))
            assert is_x(tested_angle, angle)

        elif confirmation_method == "B":
            O = np.zeros(3)
            A = (-start_half_dim[np_X], 0, length) + np_to_3d(offset)
            B = A * (-1, 1, 1)
            tested_angle = degrees(np_angle(A - O, B - O))
            assert is_x(tested_angle, angle)

        elif confirmation_method == "C":
            A = V(-start_half_dim[np_X], 0, 0)
            H = A + (0, 0, length)
            H[np_Y] += offset[np_Y]
            D = H.copy()
            D[np_X] += offset[np_X]
            tested_angle = degrees(np_angle(H - A, D - A))
            assert is_x(tested_angle, angle)

        calculated_angle = self.builder.mep_transition_calculate(
            **params | {"angle": None, "length": calculated_length}
        )
        assert calculated_angle is not None
        assert is_x(calculated_angle, angle)

    def test_mep_transition_same_dims_no_offset(self):
        self.builder = ShapeBuilder(self.file)
        params = {
            "start_half_dim": V(100, 50, 0),
            "end_half_dim": V(100, 50, 0),
            "offset": V(0, 0),
            "end_profile": False,
            "angle": 90,
            "verbose": True,
        }
        self.calculate_and_test(params, 100)

    def test_mep_transition_same_dims_has_x_offset(self):
        self.builder = ShapeBuilder(self.file)
        params = {
            "start_half_dim": V(100, 50, 0),
            "end_half_dim": V(100, 50, 0),
            "offset": V(50, 50),
            "end_profile": False,
            "angle": 30,
            "verbose": True,
        }
        self.calculate_and_test(params, 70.71068)

    def test_mep_transition_same_dims_has_y_offset(self):
        self.builder = ShapeBuilder(self.file)
        params = {
            "start_half_dim": V(100, 50, 0),
            "end_half_dim": V(100, 50, 0),
            "offset": V(0, 50),
            "end_profile": False,
            "angle": 90,
            "verbose": True,
        }
        self.calculate_and_test(params, 86.60254)

    def test_mep_transition_diff_dims_no_offset(self):
        self.builder = ShapeBuilder(self.file)
        params = {
            "start_half_dim": V(100, 50, 0),
            "end_half_dim": V(50, 100, 0),
            "offset": V(0, 0),
            "end_profile": False,
            "angle": 30,
            "verbose": True,
        }
        self.calculate_and_test(params, 186.60254)

    def test_mep_transition_diff_dims_has_x_y_offset(self):
        self.builder = ShapeBuilder(self.file)
        params = {
            "start_half_dim": V(100, 50, 0),
            "end_half_dim": V(50, 100, 0),
            "offset": V(50, 50),
            "end_profile": False,
            "angle": 30,
            "verbose": True,
        }
        self.calculate_and_test(params, 165.83124)

    def test_mep_transition_y_offset_too_big(self):
        self.builder = ShapeBuilder(self.file)

        # method A
        params = {
            "start_half_dim": V(100, 50, 0),
            "end_half_dim": V(50, 100, 0),
            # offset.y > h - 190 > 186.6
            "offset": V(0, 190),
            "end_profile": False,
            "angle": 30,
            "verbose": True,
        }
        self.calculate_and_test(params, None)

        # method B
        params["end_half_dim"] = V(100, 100, 0)
        self.calculate_and_test(params, None)

        # method C
        params["offset"][0] = 10.0
        self.calculate_and_test(params, None)


class TestFaceset(test.bootstrap.IFC4):
    @pytest.mark.parametrize("with_inner", [False, True])
    def test_polygonal_face_set_simple_and_with_voids(self, with_inner):
        self.builder = ShapeBuilder(self.file)

        v0 = (0.0, 0.0, 0.0)
        v1 = (4.0, 0.0, 0.0)
        v2 = (4.0, 4.0, 0.0)
        v3 = (0.0, 4.0, 0.0)

        v4 = (1.0, 1.0, 0.0)
        v5 = (3.0, 1.0, 0.0)
        v6 = (3.0, 3.0, 0.0)
        v7 = (1.0, 3.0, 0.0)

        if with_inner:
            points = [v0, v1, v2, v3, v4, v5, v6, v7]

            faces = [
                [[0, 1, 2, 3], [4, 5, 6, 7]],  # outer loop with inner hole
            ]
        else:
            points = [v0, v1, v2, v3]

            faces = [[0, 1, 2, 3]]  # only outer loop

        result = self.builder.polygonal_face_set(points, faces)

        assert result.is_a("IfcPolygonalFaceSet")
        assert result.Coordinates.is_a("IfcCartesianPointList3D")
        assert len(result.Faces) == 1
        if with_inner:
            assert result.Faces[0].is_a("IfcIndexedPolygonalFaceWithVoids")
        else:
            assert result.Faces[0].is_a("IfcIndexedPolygonalFace")

        shp = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), result)
        if with_inner:
            assert ifcopenshell.util.shape.get_area(shp) == pytest.approx(12.0)
        else:
            assert ifcopenshell.util.shape.get_area(shp) == pytest.approx(16.0)

    def test_polygonal_face_set_invalid_face_types(self):
        self.builder = ShapeBuilder(self.file)
        with pytest.raises(ValueError, match="Expected a sequence of int or sequence of sequence of int"):
            self.builder.polygonal_face_set([], ["123"])
        with pytest.raises(ValueError, match="Expected a sequence of int or sequence of sequence of int"):
            self.builder.polygonal_face_set([], [[1.0, 2.0, 3.0]])
        with pytest.raises(ValueError, match="Expected a sequence of int or sequence of sequence of int"):
            self.builder.polygonal_face_set([], [[[[1, 2], 3], [4, 5, 6]]])
