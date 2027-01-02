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

"""IFC4 structural analysis models of shells and frames, built in memory for the tests.

Units are m, N and Pa. A condition is written as a specification string:
    "pinned"              translations tied, rotations free
    "fixed"               translations and rotations tied
    "rotspring:<k>"       translations tied, rotations sprung with k (N m / rad / m along an edge)
    "spring:<kt>:<kr>"    translations sprung with kt (N / m / m), rotations with kr
    "dof:<six letters>"   each of dx dy dz drx dry drz: t tied, f free, or a stiffness after "k=" (see _dof)
    "none"                no condition (a relationship is then fully tied, a connection unrestrained)
"""

from __future__ import annotations

import math

import ifcopenshell
import ifcopenshell.guid
import ifcopenshell.util.unit

# The box: plan X by Y, height H, shells of thickness T.
BOX_X, BOX_Y, BOX_H, BOX_T = 6.0, 4.0, 3.0, 0.2
CONCRETE = {"E": 30.0e9, "nu": 0.2, "rho": 2500.0}
ROOF_PRESSURE = 10.0e3  # LC1, downwards on the roof
WALL_PRESSURE = 2.0e3  # LC2, on the south wall towards the inside

# The variants of the box: joint and base support conditions.
BOX_VARIANTS = {
    "pp": ("pinned", "pinned"),
    "ff": ("fixed", "fixed"),
    "fp": ("fixed", "pinned"),
    "ps": ("pinned", "spring:1e9:1e9"),
    "fs": ("fixed", "spring:1e9:1e9"),
    "js": ("spring:1e10:1e8", "spring:1e9:1e9"),
    "jr": ("rotspring:1e8", "pinned"),
}


class Builder:
    def __init__(self, name: str, material: dict = CONCRETE):
        self.f = f = ifcopenshell.file(schema="IFC4")
        origin = self.point((0.0, 0.0, 0.0))
        wcs = f.create_entity("IfcAxis2Placement3D", Location=origin)
        units = f.create_entity(
            "IfcUnitAssignment",
            Units=[
                f.create_entity("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE"),
                f.create_entity("IfcSIUnit", UnitType="FORCEUNIT", Name="NEWTON"),
                f.create_entity("IfcSIUnit", UnitType="PRESSUREUNIT", Name="PASCAL"),
                f.create_entity("IfcSIUnit", UnitType="PLANEANGLEUNIT", Name="RADIAN"),
                f.create_entity("IfcSIUnit", UnitType="MASSUNIT", Prefix="KILO", Name="GRAM"),
            ],
        )
        context = f.create_entity(
            "IfcGeometricRepresentationContext",
            ContextType="Model",
            CoordinateSpaceDimension=3,
            Precision=1e-5,
            WorldCoordinateSystem=wcs,
        )
        self.reference = f.create_entity(
            "IfcGeometricRepresentationSubContext",
            ContextIdentifier="Reference",
            ContextType="Model",
            ParentContext=context,
            TargetView="GRAPH_VIEW",
        )
        project = f.create_entity(
            "IfcProject", GlobalId=self.guid(), Name=name, RepresentationContexts=[context], UnitsInContext=units
        )
        self.placement = f.create_entity("IfcLocalPlacement", RelativePlacement=wcs)
        self.model = f.create_entity(
            "IfcStructuralAnalysisModel",
            GlobalId=self.guid(),
            Name=name,
            PredefinedType="LOADING_3D",
            SharedPlacement=self.placement,
        )
        f.create_entity(
            "IfcRelDeclares", GlobalId=self.guid(), RelatingContext=project, RelatedDefinitions=[self.model]
        )
        self.material = f.create_entity("IfcMaterial", Name="Material")
        f.create_entity(
            "IfcMaterialProperties",
            Name="Pset_MaterialMechanical",
            Material=self.material,
            Properties=[
                self._property("YoungModulus", material["E"], "IfcModulusOfElasticityMeasure"),
                self._property(
                    "PoissonRatio", material["nu"], "IfcPositiveRatioMeasure" if material["nu"] else "IfcRatioMeasure"
                ),
                *([self._property("ShearModulus", material["G"], "IfcShearModulusMeasure")] if "G" in material else []),
            ],
        )
        f.create_entity(
            "IfcMaterialProperties",
            Name="Pset_MaterialCommon",
            Material=self.material,
            Properties=[self._property("MassDensity", material["rho"], "IfcMassDensityMeasure")],
        )
        self.vertices = {}
        self.items = []
        self.cases = []

    def guid(self):
        return ifcopenshell.guid.new()

    def _property(self, name, value, measure):
        return self.f.create_entity(
            "IfcPropertySingleValue", Name=name, NominalValue=self.f.create_entity(measure, value)
        )

    def point(self, p):
        return self.f.create_entity("IfcCartesianPoint", Coordinates=tuple(float(x) for x in p))

    def direction(self, d):
        return self.f.create_entity("IfcDirection", DirectionRatios=tuple(float(x) for x in d))

    def vertex(self, p):
        p = tuple(float(x) for x in p)
        if p not in self.vertices:
            self.vertices[p] = self.f.create_entity("IfcVertexPoint", VertexGeometry=self.point(p))
        return self.vertices[p]

    def _topology(self, kind, item):
        representation = self.f.create_entity(
            "IfcTopologyRepresentation",
            ContextOfItems=self.reference,
            RepresentationIdentifier="Reference",
            RepresentationType=kind,
            Items=[item],
        )
        return self.f.create_entity("IfcProductDefinitionShape", Representations=[representation])

    def _edge(self, a, b):
        return self.f.create_entity("IfcEdge", EdgeStart=self.vertex(a), EdgeEnd=self.vertex(b))

    def surface_connection(self, name, corners, normal, x_axis, condition, related, openings=()):
        """A surface connection over the corners, counter-clockwise seen from the side the normal points to, and not
        over the openings, as panel takes them. related: (member, relationship condition specification) pairs."""
        connection = self.f.create_entity(
            "IfcStructuralSurfaceConnection",
            GlobalId=self.guid(),
            Name=name,
            ObjectPlacement=self.placement,
            Representation=self._topology("Face", self._face(corners, normal, x_axis, openings)),
            AppliedCondition=self.condition(condition, "face"),
        )
        for member, spec in related:
            self.f.create_entity(
                "IfcRelConnectsStructuralMember",
                GlobalId=self.guid(),
                RelatingStructuralMember=member,
                RelatedStructuralConnection=connection,
                AppliedCondition=self.condition(spec, "face"),
            )
        self.items.append(connection)
        return connection

    def _bound(self, kind, corners):
        edges = [
            self.f.create_entity("IfcOrientedEdge", EdgeElement=self._edge(a, b), Orientation=True)
            for a, b in zip(corners, corners[1:] + corners[:1])
        ]
        return self.f.create_entity(kind, Bound=self.f.create_entity("IfcEdgeLoop", EdgeList=edges), Orientation=True)

    def _face(self, corners, normal, x_axis, openings=()):
        f = self.f
        plane = f.create_entity(
            "IfcPlane",
            Position=f.create_entity(
                "IfcAxis2Placement3D",
                Location=self.point(corners[0]),
                Axis=self.direction(normal),
                RefDirection=self.direction(x_axis),
            ),
        )
        face = f.create_entity(
            "IfcFaceSurface",
            Bounds=[
                self._bound("IfcFaceOuterBound", corners),
                *(self._bound("IfcFaceBound", list(opening)[::-1]) for opening in openings),
            ],
            FaceSurface=plane,
            SameSense=True,
        )
        return face

    def panel(self, name, corners, normal, x_axis, thickness, openings=()):
        """A shell over the corners, counter-clockwise seen from the side the normal points to, with openings, each
        given by its corners in the same order."""
        f = self.f
        member = f.create_entity(
            "IfcStructuralSurfaceMember",
            GlobalId=self.guid(),
            Name=name,
            ObjectPlacement=self.placement,
            Representation=self._topology("Face", self._face(corners, normal, x_axis, openings)),
            PredefinedType="SHELL",
            Thickness=thickness,
        )
        f.create_entity(
            "IfcRelAssociatesMaterial", GlobalId=self.guid(), RelatedObjects=[member], RelatingMaterial=self.material
        )
        self.items.append(member)
        return member

    def transfer_panel(self, name, corners, normal, x_axis, thickness=None, openings=()):
        """A load-transfer panel over the corners, counter-clockwise seen from the side the normal points to, with
        openings as panel takes them: with no material and no thickness, or with the model's material and the
        thickness."""
        member = self.f.create_entity(
            "IfcStructuralSurfaceMember",
            GlobalId=self.guid(),
            Name=name,
            ObjectType="LOAD_TRANSFER",
            ObjectPlacement=self.placement,
            Representation=self._topology("Face", self._face(corners, normal, x_axis, openings)),
            PredefinedType="USERDEFINED",
            Thickness=thickness,
        )
        if thickness is not None:
            self.f.create_entity(
                "IfcRelAssociatesMaterial",
                GlobalId=self.guid(),
                RelatedObjects=[member],
                RelatingMaterial=self.material,
            )
        self.items.append(member)
        return member

    def beam(self, name, a, b, axis, profile):
        f = self.f
        material_profile = f.create_entity(
            "IfcMaterialProfileSet",
            MaterialProfiles=[f.create_entity("IfcMaterialProfile", Material=self.material, Profile=profile)],
        )
        member = f.create_entity(
            "IfcStructuralCurveMember",
            GlobalId=self.guid(),
            Name=name,
            ObjectPlacement=self.placement,
            Representation=self._topology("Edge", self._edge(a, b)),
            PredefinedType="RIGID_JOINED_MEMBER",
            Axis=self.direction(axis),
        )
        f.create_entity(
            "IfcRelAssociatesMaterial", GlobalId=self.guid(), RelatedObjects=[member], RelatingMaterial=material_profile
        )
        self.items.append(member)
        return member

    def _value(self, value, measure):
        return (
            self.f.create_entity("IfcBoolean", value)
            if isinstance(value, bool)
            else self.f.create_entity(measure, value)
        )

    def condition(self, spec, kind):
        """An IfcBoundaryFaceCondition (kind "face", of the specification's translations), IfcBoundaryEdgeCondition
        (kind "edge") or IfcBoundaryNodeCondition (kind "node"), or None."""
        values = _dof(spec)
        if values is None:
            return None
        if kind == "face":
            names = [f"TranslationalStiffnessByArea{a}" for a in "XYZ"]
            measures = ["IfcModulusOfSubgradeReactionMeasure"] * 3
            entity = "IfcBoundaryFaceCondition"
        elif kind == "edge":
            names = [f"TranslationalStiffnessByLength{a}" for a in "XYZ"] + [
                f"RotationalStiffnessByLength{a}" for a in "XYZ"
            ]
            measures = ["IfcModulusOfLinearSubgradeReactionMeasure"] * 3 + [
                "IfcModulusOfRotationalSubgradeReactionMeasure"
            ] * 3
            entity = "IfcBoundaryEdgeCondition"
        else:
            names = [f"TranslationalStiffness{a}" for a in "XYZ"] + [f"RotationalStiffness{a}" for a in "XYZ"]
            measures = ["IfcLinearStiffnessMeasure"] * 3 + ["IfcRotationalStiffnessMeasure"] * 3
            entity = "IfcBoundaryNodeCondition"
        return self.f.create_entity(
            entity, Name=spec, **{n: self._value(v, m) for n, v, m in zip(names, values, measures)}
        )

    def curve_connection(self, name, a, b, axis, condition, related):
        """related: (member, relationship condition specification) pairs."""
        connection = self.f.create_entity(
            "IfcStructuralCurveConnection",
            GlobalId=self.guid(),
            Name=name,
            ObjectPlacement=self.placement,
            Representation=self._topology("Edge", self._edge(a, b)),
            AppliedCondition=self.condition(condition, "edge"),
            Axis=self.direction(axis),
        )
        for member, spec in related:
            self.f.create_entity(
                "IfcRelConnectsStructuralMember",
                GlobalId=self.guid(),
                RelatingStructuralMember=member,
                RelatedStructuralConnection=connection,
                AppliedCondition=self.condition(spec, "edge"),
            )
        self.items.append(connection)
        return connection

    def point_connection(self, name, p, condition, related):
        """related: (member, condition specification) pairs, or (member, specification, place) triples for a
        relationship with an eccentricity, joined to the member at x along it, or at a point in its local axes."""
        connection = self.f.create_entity(
            "IfcStructuralPointConnection",
            GlobalId=self.guid(),
            Name=name,
            ObjectPlacement=self.placement,
            Representation=self._topology("Vertex", self.vertex(p)),
            AppliedCondition=self.condition(condition, "node"),
        )
        for member, spec, *eccentric in related:
            attributes = {}
            entity = "IfcRelConnectsStructuralMember"
            if eccentric:
                (place,) = eccentric
                place = place if isinstance(place, tuple) else (place, 0.0, 0.0)
                entity = "IfcRelConnectsWithEccentricity"
                attributes["ConnectionConstraint"] = self.f.create_entity(
                    "IfcConnectionPointEccentricity", PointOnRelatingElement=self.point(place)
                )
            self.f.create_entity(
                entity,
                GlobalId=self.guid(),
                RelatingStructuralMember=member,
                RelatedStructuralConnection=connection,
                AppliedCondition=self.condition(spec, "node"),
                **attributes,
            )
        self.items.append(connection)
        return connection

    def load_case(self, name, actions, self_weight=None):
        """actions: (item, kind, values) with kind "planar" (FX FY FZ in Pa, global), "line" (FX FY FZ in N / m,
        global) or "point" (FX FY FZ in N, and MX MY MZ in N m where there are any); a fourth element "projected" gives a planar or line load per projected
        area or length. self_weight: the case's SelfWeightCoefficients, such as (0, 0, -1)."""
        f = self.f
        case = f.create_entity(
            "IfcStructuralLoadCase",
            GlobalId=self.guid(),
            Name=name,
            PredefinedType="LOAD_CASE",
            ActionType="PERMANENT_G",
            ActionSource="DEAD_LOAD_G",
            Coefficient=1.0,
            SelfWeightCoefficients=self_weight,
        )
        group = f.create_entity(
            "IfcStructuralLoadGroup",
            GlobalId=self.guid(),
            Name="LG " + name,
            PredefinedType="LOAD_GROUP",
            ActionType="PERMANENT_G",
            ActionSource="DEAD_LOAD_G",
            Coefficient=1.0,
        )
        f.create_entity("IfcRelAssignsToGroup", GlobalId=self.guid(), RelatedObjects=[group], RelatingGroup=case)
        related = []
        for item, kind, (x, y, z, *moment), *how in actions:
            length = "PROJECTED_LENGTH" if how == ["projected"] else "TRUE_LENGTH"
            if kind == "planar":
                load = f.create_entity("IfcStructuralLoadPlanarForce", PlanarForceX=x, PlanarForceY=y, PlanarForceZ=z)
                action = f.create_entity(
                    "IfcStructuralPlanarAction",
                    GlobalId=self.guid(),
                    Name=name,
                    AppliedLoad=load,
                    GlobalOrLocal="GLOBAL_COORDS",
                    DestabilizingLoad=False,
                    ProjectedOrTrue=length,
                    PredefinedType="CONST",
                )
            elif kind == "line":
                load = f.create_entity("IfcStructuralLoadLinearForce", LinearForceX=x, LinearForceY=y, LinearForceZ=z)
                action = f.create_entity(
                    "IfcStructuralLinearAction",
                    GlobalId=self.guid(),
                    Name=name,
                    AppliedLoad=load,
                    GlobalOrLocal="GLOBAL_COORDS",
                    DestabilizingLoad=False,
                    ProjectedOrTrue=length,
                    PredefinedType="CONST",
                )
            else:
                moments = dict(zip(("MomentX", "MomentY", "MomentZ"), moment))
                load = f.create_entity("IfcStructuralLoadSingleForce", ForceX=x, ForceY=y, ForceZ=z, **moments)
                action = f.create_entity(
                    "IfcStructuralPointAction",
                    GlobalId=self.guid(),
                    Name=name,
                    AppliedLoad=load,
                    GlobalOrLocal="GLOBAL_COORDS",
                    DestabilizingLoad=False,
                )
            f.create_entity(
                "IfcRelConnectsStructuralActivity",
                GlobalId=self.guid(),
                RelatingElement=item,
                RelatedStructuralActivity=action,
            )
            related.append(action)
        if related:
            f.create_entity("IfcRelAssignsToGroup", GlobalId=self.guid(), RelatedObjects=related, RelatingGroup=group)
        self.cases.append(case)

    def load_combination(self, name, factors):
        """A combination of the load cases made so far, each by its factor, in turn."""
        combination = self.f.create_entity(
            "IfcStructuralLoadGroup",
            GlobalId=self.guid(),
            Name=name,
            PredefinedType="LOAD_COMBINATION",
            ActionType="NOTDEFINED",
            ActionSource="NOTDEFINED",
        )
        for case, factor in zip(self.cases, factors, strict=True):
            self.f.create_entity(
                "IfcRelAssignsToGroupByFactor",
                GlobalId=self.guid(),
                RelatedObjects=[case],
                RelatingGroup=combination,
                Factor=factor,
            )
        self.cases.append(combination)

    def finish(self) -> ifcopenshell.file:
        self.f.create_entity(
            "IfcRelAssignsToGroup", GlobalId=self.guid(), RelatedObjects=self.items, RelatingGroup=self.model
        )
        self.model.LoadedBy = self.cases
        return self.f


def _dof(spec: str):
    """The six values (dx dy dz drx dry drz) of a condition specification, or None for "none"."""
    if spec == "none":
        return None
    kind, *values = spec.split(":")
    if kind == "pinned":
        return [True] * 3 + [False] * 3
    if kind == "fixed":
        return [True] * 6
    if kind == "rotspring":
        return [True] * 3 + [float(values[0])] * 3
    if kind == "spring":
        return [float(values[0])] * 3 + [float(values[1])] * 3
    if kind == "dof":
        # For example "dof:t,f,k=1e7,t,f,f".
        out = []
        for v in values[0].split(","):
            out.append(True if v == "t" else False if v == "f" else float(v[2:]))
        return out
    raise ValueError(f"Unknown condition {spec!r}")


def box(
    joint: str, support: str, cases=("LC1", "LC2"), master: bool = True, first: str | None = None
) -> ifcopenshell.file:
    """A closed box of four walls and a roof, joined along its eight edges and supported along the wall bases.

    Each joint is a curve connection related to its two panels. Where the joint condition releases a direction,
    the first panel (a wall at a vertical joint, the roof at a roof joint) is rigid to the joint, a relationship
    without a condition, and the second carries the joint condition. Otherwise, and always with master False, both
    carry it; a released direction is then reached by nothing. Each base support is a curve connection carrying
    the support condition, related to its wall without a condition (fully tied). LC1 is ROOF_PRESSURE down on the
    roof, LC2 WALL_PRESSURE on the south wall. first, if given, is the first panel's condition at every joint."""
    if first is None:
        first = "none" if master and False in (_dof(joint) or []) else joint
    b = Builder(f"Box {joint} / {support}")
    X, Y, H = BOX_X, BOX_Y, BOX_H
    P = {
        "b0": (0, 0, 0),
        "b1": (X, 0, 0),
        "b2": (X, Y, 0),
        "b3": (0, Y, 0),
        "t0": (0, 0, H),
        "t1": (X, 0, H),
        "t2": (X, Y, H),
        "t3": (0, Y, H),
    }
    panels = {
        "Wall S": (["b0", "b1", "t1", "t0"], (0, -1, 0), (1, 0, 0)),
        "Wall E": (["b1", "b2", "t2", "t1"], (1, 0, 0), (0, 1, 0)),
        "Wall N": (["b2", "b3", "t3", "t2"], (0, 1, 0), (-1, 0, 0)),
        "Wall W": (["b3", "b0", "t0", "t3"], (-1, 0, 0), (0, -1, 0)),
        "Roof": (["t0", "t1", "t2", "t3"], (0, 0, 1), (1, 0, 0)),
    }
    m = {name: b.panel(name, [P[k] for k in keys], n, x, BOX_T) for name, (keys, n, x) in panels.items()}
    for a, c, m1, m2, axis in (
        ("b1", "t1", "Wall S", "Wall E", (1, -1, 0)),
        ("b2", "t2", "Wall E", "Wall N", (1, 1, 0)),
        ("b3", "t3", "Wall N", "Wall W", (-1, 1, 0)),
        ("b0", "t0", "Wall W", "Wall S", (-1, -1, 0)),
    ):
        b.curve_connection(f"Joint {m1}-{m2}", P[a], P[c], axis, "none", [(m[m1], first), (m[m2], joint)])
    for a, c, wall, axis in (
        ("t0", "t1", "Wall S", (0, -1, 1)),
        ("t1", "t2", "Wall E", (1, 0, 1)),
        ("t2", "t3", "Wall N", (0, 1, 1)),
        ("t3", "t0", "Wall W", (-1, 0, 1)),
    ):
        b.curve_connection(f"Joint Roof-{wall}", P[a], P[c], axis, "none", [(m["Roof"], first), (m[wall], joint)])
    for a, c, wall in (("b0", "b1", "Wall S"), ("b1", "b2", "Wall E"), ("b2", "b3", "Wall N"), ("b3", "b0", "Wall W")):
        b.curve_connection(f"Support {wall}", P[a], P[c], (0, 0, 1), support, [(m[wall], "none")])
    loads = {
        "LC1": [(m["Roof"], "planar", (0.0, 0.0, -ROOF_PRESSURE))],
        "LC2": [(m["Wall S"], "planar", (0.0, WALL_PRESSURE, 0.0))],
    }
    for case in cases:
        b.load_case(case, loads[case])
    return b.finish()


# A square plate simply supported on its four edges, under a uniform pressure: one load case.
PLATE_A, PLATE_T, PLATE_PRESSURE = 4.0, 0.1, 10.0e3


def plate(
    post: float | None = None,
    edge_offset: float = 0.0,
    level: float = 0.0,
    past: float = 0.0,
    cross: str | None = None,
) -> ifcopenshell.file:
    """The plate lies at z = level. With post, a pinned point support under the plate's centre, that far below it.
    With edge_offset, the support along the first edge is drawn that far outside it, as a file written with
    rounding can draw it. With past, the support along the first edge runs that far past both its corners. With
    cross, two pinned line supports cross under the plate's centre, stopping half a metre short of its edges:
    "through" draws each as one line, "halves" as two lines meeting at the centre."""
    b = Builder("Simply supported plate")
    a, z = PLATE_A, level
    corners = [(0, 0, z), (a, 0, z), (a, a, z), (0, a, z)]
    panel = b.panel("Plate", corners, (0, 0, 1), (1, 0, 0), PLATE_T)
    for i, (p, q) in enumerate(zip(corners, corners[1:] + corners[:1])):
        if i == 0:
            p, q = (p[0] - past, p[1] - edge_offset, p[2]), (q[0] + past, q[1] - edge_offset, q[2])
        b.curve_connection(f"Edge {i}", p, q, (0, 0, 1), "pinned", [(panel, "none")])
    if post is not None:
        b.point_connection("Post", (a / 2, a / 2, z - post), "pinned", [(panel, "none")])
    if cross is not None:
        c, e = a / 2, 0.5
        lines = [((e, c, z), (a - e, c, z)), ((c, e, z), (c, a - e, z))]
        if cross == "halves":
            lines = [(p, (c, c, z)) for p, _ in lines] + [((c, c, z), q) for _, q in lines]
        for i, (p, q) in enumerate(lines):
            b.curve_connection(f"Cross {i}", p, q, (0, 0, 1), "pinned", [(panel, "none")])
    b.load_case("LC1", [(panel, "planar", (0.0, 0.0, -PLATE_PRESSURE))])
    return b.finish()


# Two panels at a right angle on one curve joint: a wall clamped at its base and a slab cantilevered from its
# top. Poisson's ratio is zero, so that each panel bends as a beam of the panel's width.
L_WIDTH, L_SPAN, L_HEIGHT, L_T, L_PRESSURE = 2.0, 3.0, 3.0, 0.2, 10.0e3
STRIP = {"E": 30.0e9, "nu": 0.0, "rho": 2500.0}


def l_panels(slab_condition: str = "fixed", mark: bool = False, self_weight: bool = False) -> ifcopenshell.file:
    """The slab's relationship to the joint takes slab_condition; the wall's is fully tied. With mark, the wall
    also has a point connection on its top edge, a third of the way along the joint, tied to the wall alone: it
    carries nothing, and puts a vertex inside the joint's line on the wall's side only. With self_weight, LC1 is
    the panels' own weight, SelfWeightCoefficients (0, 0, -1), in place of the slab's pressure."""
    b = Builder("Two panels at a right angle", material=STRIP)
    w, s, h = L_WIDTH, L_SPAN, L_HEIGHT
    wall = b.panel("Wall", [(0, 0, 0), (w, 0, 0), (w, 0, h), (0, 0, h)], (0, -1, 0), (1, 0, 0), L_T)
    slab = b.panel("Slab", [(0, 0, h), (w, 0, h), (w, s, h), (0, s, h)], (0, 0, 1), (1, 0, 0), L_T)
    b.curve_connection("Base", (0, 0, 0), (w, 0, 0), (0, 0, 1), "fixed", [(wall, "none")])
    b.curve_connection("Joint", (0, 0, h), (w, 0, h), (0, -1, 1), "none", [(wall, "none"), (slab, slab_condition)])
    if mark:
        b.point_connection("Mark", (w / 3, 0, h), "none", [(wall, "none")])
    if self_weight:
        b.load_case("LC1", [], self_weight=(0.0, 0.0, -1.0))
    else:
        b.load_case("LC1", [(slab, "planar", (0.0, 0.0, -L_PRESSURE))])
    return b.finish()


def walls_loop(looped: bool = True) -> ifcopenshell.file:
    """A wall on a wall, the lower clamped at its base, and a slab tied to the top of the lower and the foot of the
    upper over the first half of their joint line. Looped, the walls are also tied to each other along the whole
    line, so over the first half each relation repeats the two others: a loop of ties along a stretch. Not looped,
    the walls' tie covers the second half only, which the looped one is equivalent to, every tie being rigid."""
    b = Builder("Two walls and a slab tied in a loop along a line", material=STRIP)
    w, s, h = L_WIDTH, L_SPAN, L_HEIGHT
    lower = b.panel("Lower", [(0, 0, 0), (2 * w, 0, 0), (2 * w, 0, h), (0, 0, h)], (0, -1, 0), (1, 0, 0), L_T)
    upper = b.panel("Upper", [(0, 0, h), (2 * w, 0, h), (2 * w, 0, 2 * h), (0, 0, 2 * h)], (0, -1, 0), (1, 0, 0), L_T)
    slab = b.panel("Slab", [(0, 0, h), (w, 0, h), (w, s, h), (0, s, h)], (0, 0, 1), (1, 0, 0), L_T)
    b.curve_connection("Base", (0, 0, 0), (2 * w, 0, 0), (0, 0, 1), "fixed", [(lower, "none")])
    start = 0 if looped else w
    b.curve_connection("Walls", (start, 0, h), (2 * w, 0, h), (0, -1, 0), "none", [(lower, "none"), (upper, "fixed")])
    b.curve_connection("Slab lower", (0, 0, h), (w, 0, h), (0, -1, 1), "none", [(lower, "none"), (slab, "fixed")])
    b.curve_connection("Slab upper", (0, 0, h), (w, 0, h), (0, -1, 1), "none", [(upper, "none"), (slab, "fixed")])
    b.load_case("LC1", [(slab, "planar", (0.0, 0.0, -L_PRESSURE))])
    return b.finish()


STOREY_W, STOREY_S, STOREY_H, STOREY_PRESSURE = 2.0, 3.0, 3.0, 10.0e3


def storeys() -> ifcopenshell.file:
    """A wall that is one member over two storeys, clamped at its base, with a floor framing into it at mid-height
    and a roof at its top, each held up along its far edge by a line support, "Far floor" and "Far roof", under a
    pressure on both. Poisson's ratio is zero and nothing varies along the wall."""
    b = Builder("A wall over two storeys", material=STRIP)
    w, s, h = STOREY_W, STOREY_S, STOREY_H
    wall = b.panel("Wall", [(0, 0, 0), (w, 0, 0), (w, 0, 2 * h), (0, 0, 2 * h)], (0, -1, 0), (1, 0, 0), L_T)
    b.curve_connection("Base", (0, 0, 0), (w, 0, 0), (0, 0, 1), "fixed", [(wall, "none")])
    slabs = []
    for name, z in (("floor", h), ("roof", 2 * h)):
        slab = b.panel(name.title(), [(0, 0, z), (w, 0, z), (w, s, z), (0, s, z)], (0, 0, 1), (1, 0, 0), L_T)
        related = [(wall, "none"), (slab, "fixed")]
        b.curve_connection(f"Joint {name}", (0, 0, z), (w, 0, z), (0, -1, 1), "none", related)
        b.curve_connection(f"Far {name}", (0, s, z), (w, s, z), (0, 0, 1), "dof:f,f,t,f,f,f", [(slab, "none")])
        slabs.append((slab, "planar", (0.0, 0.0, -STOREY_PRESSURE)))
    b.load_case("LC1", slabs)
    return b.finish()


STRIP_W, STRIP_A, STRIP_B, STRIP_PRESSURE = 1.0, 3.0, 2.0, 10.0e3


def clamped_strip() -> ifcopenshell.file:
    """A slab clamped on a line inside it, STRIP_A from one edge and STRIP_B from the other, all its edges free: two
    cantilevers under a uniform pressure. Poisson's ratio is zero, so that each bends as a beam of its width."""
    b = Builder("A slab clamped on a line inside it", material=STRIP)
    w, a, l = STRIP_W, STRIP_A, STRIP_A + STRIP_B
    slab = b.panel("Slab", [(0, 0, 0), (w, 0, 0), (w, l, 0), (0, l, 0)], (0, 0, 1), (1, 0, 0), L_T)
    b.curve_connection("Clamp", (0, a, 0), (w, a, 0), (0, 0, 1), "fixed", [(slab, "none")])
    b.load_case("LC1", [(slab, "planar", (0.0, 0.0, -STRIP_PRESSURE))])
    return b.finish()


# A cantilever slab SLOT_L long and SLOT_W wide, clamped at x = 0, with an opening through it from SLOT_FROM to SLOT_TO
# that leaves a leg at either side, under a uniform pressure. Poisson's ratio is zero, so that it bends as a beam of the
# width the opening leaves.
SLOT_L, SLOT_W, SLOT_FROM, SLOT_TO, SLOT_OPEN, SLOT_PRESSURE = 6.0, 1.2, 2.0, 4.0, 0.6, 2.0e3


def slotted_strip(rib=None, self_weight=False) -> ifcopenshell.file:
    """The slab. rib: the side of a square beam along its axis, joined to it all along the line, which the opening
    interrupts. With self_weight, a second load case is the members' own."""
    b = Builder("A cantilever slab with an opening", material=STRIP)
    l, w = SLOT_L, SLOT_W
    low, high = (w - SLOT_OPEN) / 2, (w + SLOT_OPEN) / 2
    opening = [(SLOT_FROM, low, 0), (SLOT_TO, low, 0), (SLOT_TO, high, 0), (SLOT_FROM, high, 0)]
    corners = [(0, 0, 0), (l, 0, 0), (l, w, 0), (0, w, 0)]
    slab = b.panel("Slab", corners, (0, 0, 1), (1, 0, 0), L_T, openings=[opening])
    b.curve_connection("Clamp", (0, 0, 0), (0, w, 0), (0, 0, 1), "fixed", [(slab, "none")])
    if rib is not None:
        profile = b.f.create_entity("IfcRectangleProfileDef", ProfileType="AREA", ProfileName="Rib", XDim=rib, YDim=rib)
        beam = b.beam("Rib", (0, w / 2, 0), (l, w / 2, 0), (0, 0, 1), profile)
        b.curve_connection("Axis", (0, w / 2, 0), (l, w / 2, 0), (0, 0, 1), "none", [(slab, "none"), (beam, "none")])
    b.load_case("LC1", [(slab, "planar", (0.0, 0.0, -SLOT_PRESSURE))])
    if self_weight:
        b.load_case("LC2", [], self_weight=(0.0, 0.0, -1.0))
    return b.finish()


# A square slab WELL_A wide on a surface support that leaves out an opening WELL_OPEN wide in its middle, as a raft over
# a pit: over the opening the slab is a square plate clamped along its edges.
WELL_A, WELL_OPEN, WELL_T, WELL_PRESSURE = 4.0, 2.0, 0.1, 10.0e3


def slab_over_a_pit(pieces: bool = False) -> ifcopenshell.file:
    """pieces: the support drawn as four around the pit, without an opening."""
    b = Builder("A slab over a pit")
    a, low, high = WELL_A, (WELL_A - WELL_OPEN) / 2, (WELL_A + WELL_OPEN) / 2
    corners = [(0, 0, 0), (a, 0, 0), (a, a, 0), (0, a, 0)]
    pit = [(low, low, 0), (high, low, 0), (high, high, 0), (low, high, 0)]
    slab = b.panel("Slab", corners, (0, 0, 1), (1, 0, 0), WELL_T)
    if pieces:
        for k, (x0, y0, x1, y1) in enumerate(
            [(0, 0, a, low), (0, high, a, a), (0, low, low, high), (high, low, a, high)]
        ):
            piece = [(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)]
            b.surface_connection(f"Ground {k}", piece, (0, 0, 1), (1, 0, 0), "pinned", [(slab, "none")])
    else:
        b.surface_connection("Ground", corners, (0, 0, 1), (1, 0, 0), "pinned", [(slab, "none")], openings=[pit])
    b.load_case("LC1", [(slab, "planar", (0.0, 0.0, -WELL_PRESSURE))])
    return b.finish()


# A slab POST_X by POST_Y, clamped along x = 0 and held up at a point by a post whose head is POST_ARM below it, under a
# uniform pressure. Its local axes are turned a quarter: x along global y, y against global x.
POST_X, POST_Y, POST_ARM, POST_PRESSURE = 4.0, 3.0, 0.3, 3.0e3


def slab_on_a_post(x: float, y: float, arm: float = POST_ARM) -> ifcopenshell.file:
    """The slab, with the post at (x, y): joined to it with an eccentricity, or without an arm directly. The post holds
    its point upwards alone, so that the arm changes nothing."""
    b = Builder("A slab on a post")
    corners = [(0, 0, 0), (POST_X, 0, 0), (POST_X, POST_Y, 0), (0, POST_Y, 0)]
    slab = b.panel("Slab", corners, (0, 0, 1), (0, 1, 0), L_T)
    b.curve_connection("Wall", (0, 0, 0), (0, POST_Y, 0), (0, 0, 1), "fixed", [(slab, "none")])
    related = (slab, "none", (y, -x, 0.0)) if arm else (slab, "none")
    b.point_connection("Post", (x, y, -arm), "dof:f,f,t,f,f,f", [related])
    b.load_case("LC1", [(slab, "planar", (0.0, 0.0, -POST_PRESSURE))])
    return b.finish()


# A cantilever beam under a load at its tip, which stands on a spring: SPRING_SHARE of the beam's own stiffness there,
# 3 E I / L^3, and against it, so that the tip sinks by 1 / (1 + SPRING_SHARE) times what it would alone.
SPRING_L, SPRING_SIDE, SPRING_LOAD, SPRING_SHARE = 3.0, 0.2, 5.0e3, -0.4


def cantilever_on_a_spring(joined: bool = False, share: float = SPRING_SHARE) -> ifcopenshell.file:
    """joined: the spring is in the relationship of the beam to a fixed connection, and not in the connection's own
    condition."""
    b = Builder("A cantilever on a spring")
    l = SPRING_L
    profile = b.f.create_entity(
        "IfcRectangleProfileDef", ProfileType="AREA", ProfileName="Square", XDim=SPRING_SIDE, YDim=SPRING_SIDE
    )
    spring = f"dof:f,f,k={share * 3 * CONCRETE['E'] * SPRING_SIDE**4 / 12 / l**3},f,f,f"
    beam = b.beam("Beam", (0, 0, 0), (l, 0, 0), (0, 0, 1), profile)
    b.point_connection("Root", (0, 0, 0), "fixed", [(beam, "none")])
    b.point_connection("Tip", (l, 0, 0), *(("fixed", [(beam, spring)]) if joined else (spring, [(beam, "none")])))
    b.load_case("LC1", [(beam, "line", (0.0, 0.0, -SPRING_LOAD))])
    return b.finish()


# Timber, whose shear modulus is a sixteenth of its modulus of elasticity, and not the 1 / 2(1 + nu) of an isotropic
# material: three cantilever beams of a solid and a hollow rectangle and an I-shape, each twisted by a moment at its
# tip; and a square plate TIMBER_A wide, held up at three corners and loaded at the fourth in LC1, which twists it
# evenly, and sheared evenly in its plane by a load along each edge in LC2.
TIMBER = {"E": 11.0e9, "nu": 0.3, "G": 0.69e9, "rho": 420.0}
TIMBER_L, TIMBER_X, TIMBER_Y, TIMBER_WALL, TIMBER_TWIST = 3.0, 0.1, 0.3, 0.02, 1.0e3
TIMBER_A, TIMBER_T, TIMBER_CORNER, TIMBER_SHEAR = 2.0, 0.1, 1.0e3, 20.0e3


def timber(material: dict = TIMBER, x_axis: tuple = (1, 0, 0)) -> ifcopenshell.file:
    """x_axis: the plate's local x, along which, and across it, its material has the shear modulus."""
    b = Builder("Timber beams and a plate", material=material)
    l, x, y, t, a = TIMBER_L, TIMBER_X, TIMBER_Y, TIMBER_WALL, TIMBER_A
    shapes = {
        "Solid": ("IfcRectangleProfileDef", {"XDim": x, "YDim": y}),
        "Hollow": ("IfcRectangleHollowProfileDef", {"XDim": x, "YDim": y, "WallThickness": t}),
        "I": (
            "IfcIShapeProfileDef",
            {"OverallWidth": x, "OverallDepth": y, "WebThickness": t, "FlangeThickness": t},
        ),
    }
    tips = []
    for k, (name, (kind, sizes)) in enumerate(shapes.items()):
        profile = b.f.create_entity(kind, ProfileType="AREA", ProfileName=name, **sizes)
        beam = b.beam(name, (0, -1 - k, 0), (l, -1 - k, 0), (0, 0, 1), profile)
        b.point_connection(f"Root {name}", (0, -1 - k, 0), "fixed", [(beam, "none")])
        tips.append(b.point_connection(f"Tip {name}", (l, -1 - k, 0), "none", [(beam, "none")]))
    corners = [(0, 0, 0), (a, 0, 0), (a, a, 0), (0, a, 0)]
    plate = b.panel("Plate", corners, (0, 0, 1), x_axis, TIMBER_T)
    edges = [
        b.curve_connection(f"Edge {k}", p, q, (0, 0, 1), "none", [(plate, "none")])
        for k, (p, q) in enumerate(zip(corners, corners[1:] + corners[:1]))
    ]
    held = ("dof:t,t,t,f,f,f", "dof:f,t,t,f,f,f", "none", "dof:f,f,t,f,f,f")
    posts = [
        b.point_connection(f"Corner {k}", corner, condition, [(plate, "none")])
        for k, (corner, condition) in enumerate(zip(corners, held))
    ]
    twist = [(tip, "point", (0.0, 0.0, 0.0, TIMBER_TWIST, 0.0, 0.0)) for tip in tips]
    b.load_case("LC1", [(posts[2], "point", (0.0, 0.0, -TIMBER_CORNER)), *twist])
    along = [(1, 0), (0, 1), (1, 0), (0, 1)]
    ways = [-1, 1, 1, -1]
    shear = [
        (edge, "line", (way * u * TIMBER_SHEAR, way * v * TIMBER_SHEAR, 0.0))
        for edge, way, (u, v) in zip(edges, ways, along)
    ]
    b.load_case("LC2", shear)
    return b.finish()


T_CROSS_X = 1.4  # not a multiple of the test's mesh size, so that only a split puts a node there


def t_walls() -> ifcopenshell.file:
    """A slab on a main wall along its front edge and on a cross wall under it at T_CROSS_X, the walls clamped at
    their bases: the cross wall meets the main wall in a T. The cross wall's top joint, its base and its joint
    with the main wall all end inside the main wall's top joint or its base, each line lying wholly on the
    members it relates. Every relationship is fully tied."""
    b = Builder("A slab on two walls in a T", material=STRIP)
    s, h = L_SPAN, L_HEIGHT
    x, w = T_CROSS_X, L_WIDTH
    main = b.panel("Main", [(0, 0, 0), (2 * w, 0, 0), (2 * w, 0, h), (0, 0, h)], (0, -1, 0), (1, 0, 0), L_T)
    cross = b.panel("Cross", [(x, 0, 0), (x, s, 0), (x, s, h), (x, 0, h)], (1, 0, 0), (0, 1, 0), L_T)
    slab = b.panel("Slab", [(0, 0, h), (2 * w, 0, h), (2 * w, s, h), (0, s, h)], (0, 0, 1), (1, 0, 0), L_T)
    b.curve_connection("Base", (0, 0, 0), (2 * w, 0, 0), (0, 0, 1), "fixed", [(main, "none")])
    b.curve_connection("Cross base", (x, 0, 0), (x, s, 0), (0, 0, 1), "fixed", [(cross, "none")])
    b.curve_connection("Joint", (0, 0, h), (2 * w, 0, h), (0, -1, 1), "none", [(main, "none"), (slab, "fixed")])
    b.curve_connection("Cross top", (x, 0, h), (x, s, h), (1, 0, 1), "none", [(cross, "none"), (slab, "fixed")])
    b.curve_connection("Corner", (x, 0, 0), (x, 0, h), (1, -1, 0), "none", [(main, "none"), (cross, "fixed")])
    b.load_case("LC1", [(slab, "planar", (0.0, 0.0, -L_PRESSURE))])
    return b.finish()


# A wall standing on springs along its base, under a uniform vertical load in its plane: one load case. The
# support's axes are x along the base, y across the wall and z up; it is sprung up and down with KZ and along
# the base with the much softer KX, and holds the wall across and against turning about the base.
WALL_L, WALL_H, WALL_T, WALL_LOAD = 6.0, 3.0, 0.2, 10.0e3
WALL_KZ, WALL_KX = 1.0e7, 1.0e4


def wall_on_springs() -> ifcopenshell.file:
    b = Builder("Wall on springs")
    l, h = WALL_L, WALL_H
    wall = b.panel("Wall", [(0, 0, 0), (l, 0, 0), (l, 0, h), (0, 0, h)], (0, -1, 0), (1, 0, 0), WALL_T)
    b.curve_connection(
        "Base", (0, 0, 0), (l, 0, 0), (0, 0, 1), f"dof:k={WALL_KX},t,k={WALL_KZ},t,f,f", [(wall, "none")]
    )
    b.load_case("LC1", [(wall, "planar", (0.0, 0.0, -WALL_LOAD))])
    return b.finish()


# Two walls one on the other, the lower one clamped at its base. The upper wall's relationship to the joint is
# sprung with JOINT_K along its own y axis, which is vertical; all else is tied. The joint's own axes differ (its
# y is across the walls), so a spring written in the joint's axes would act across the walls instead.
STACK_L, STACK_H, STACK_T, STACK_LOAD, JOINT_K = 6.0, 1.5, 0.2, 10.0e3, 1.0e7


def stacked_walls() -> ifcopenshell.file:
    b = Builder("Stacked walls")
    l, h = STACK_L, STACK_H
    lower = b.panel("Lower", [(0, 0, 0), (l, 0, 0), (l, 0, h), (0, 0, h)], (0, -1, 0), (1, 0, 0), STACK_T)
    upper = b.panel("Upper", [(0, 0, h), (l, 0, h), (l, 0, 2 * h), (0, 0, 2 * h)], (0, -1, 0), (1, 0, 0), STACK_T)
    b.curve_connection("Base", (0, 0, 0), (l, 0, 0), (0, 0, 1), "fixed", [(lower, "none")])
    b.curve_connection(
        "Joint", (0, 0, h), (l, 0, h), (0, 0, 1), "none", [(lower, "none"), (upper, f"dof:t,k={JOINT_K},t,t,t,t")]
    )
    b.load_case("LC1", [(upper, "planar", (0.0, 0.0, -STACK_LOAD))])
    return b.finish()


# A frame of a column and a beam, rigidly joined, the column clamped at its base and the beam loaded at its tip:
# one load case. Square sections, so that the bending stiffness does not depend on the section's axes. With
# overrun, the beam starts that far behind the knee, as a file written with rounding can draw it.
FRAME_SPAN, FRAME_HEIGHT, FRAME_SIDE, FRAME_LOAD = 3.0, 4.0, 0.3, 10.0e3


def frame(overrun: float = 0.0) -> ifcopenshell.file:
    b = Builder("Frame")
    l, h = FRAME_SPAN, FRAME_HEIGHT
    profile = b.f.create_entity(
        "IfcRectangleProfileDef", ProfileType="AREA", ProfileName="Square", XDim=FRAME_SIDE, YDim=FRAME_SIDE
    )
    column = b.beam("Column", (0, 0, 0), (0, 0, h), (1, 0, 0), profile)
    beam = b.beam("Beam", (-overrun, 0, h), (l, 0, h), (0, 0, 1), profile)
    b.point_connection("Base", (0, 0, 0), "fixed", [(column, "none")])
    b.point_connection("Knee", (0, 0, h), "none", [(column, "none"), (beam, "none")])
    tip = b.point_connection("Tip", (l, 0, h), "none", [(beam, "none")])
    b.load_case("LC1", [(tip, "point", (0.0, 0.0, -FRAME_LOAD))])
    return b.finish()


# A beam over two equal spans on three pinned supports, the first also holding its twist, with a point load at the
# middle of each span: the end supports carry 5/16 of a load each and the middle one 11/8. With beside, the middle
# support is drawn that far beside the beam, as a file written with rounding can draw it. With crossing, the middle
# support is a line support across the beam, 2 long, drawn that far above it; with sleeper as well, a second beam
# lies along the whole line support, tied to it, and carries nothing.
SPANS_L, SPANS_LOAD = 3.0, 10.0e3


def two_spans(beside: float = 0.0, crossing: bool = False, sleeper: bool = False) -> ifcopenshell.file:
    b = Builder("Two spans")
    l = SPANS_L
    profile = b.f.create_entity(
        "IfcRectangleProfileDef", ProfileType="AREA", ProfileName="Square", XDim=FRAME_SIDE, YDim=FRAME_SIDE
    )
    beam = b.beam("Beam", (0, 0, 0), (2 * l, 0, 0), (0, 0, 1), profile)
    b.point_connection("A", (0, 0, 0), "dof:t,t,t,t,f,f", [(beam, "none")])
    if crossing:
        a, c = (l, -1.0, beside), (l, 1.0, beside)
        related = [(beam, "none")] + ([(b.beam("Sleeper", a, c, (0, 0, 1), profile), "none")] if sleeper else [])
        b.curve_connection("B", a, c, (0, 0, 1), "pinned", related)
    else:
        b.point_connection("B", (l, beside, 0), "pinned", [(beam, "none")])
    b.point_connection("C", (2 * l, 0, 0), "pinned", [(beam, "none")])
    loads = [
        b.point_connection(name, (x, 0, 0), "none", [(beam, "none")]) for name, x in (("P1", l / 2), ("P2", 1.5 * l))
    ]
    b.load_case("LC1", [(point, "point", (0.0, 0.0, -SPANS_LOAD)) for point in loads])
    return b.finish()


# A beam pinned at one end, its other end lying along part of a fixed line support that runs on past it, with a
# point load at the middle of its span: the line support clamps the beam where it starts, so the end support
# carries 5/16 of the load and the line support 11/16. With rest, a second beam lies along the rest of the line
# and carries nothing; without, the line runs past the beam alone.
PROPPED_L, PROPPED_S, PROPPED_PAST, PROPPED_LOAD = 3.0, 1.0, 1.0, 10.0e3


def propped_beam(rest: bool = True) -> ifcopenshell.file:
    b = Builder("Propped beam")
    l, s = PROPPED_L, PROPPED_S
    profile = b.f.create_entity(
        "IfcRectangleProfileDef", ProfileType="AREA", ProfileName="Square", XDim=FRAME_SIDE, YDim=FRAME_SIDE
    )
    beam = b.beam("Beam", (0, 0, 0), (l + s, 0, 0), (0, 0, 1), profile)
    b.point_connection("A", (0, 0, 0), "dof:t,t,t,t,f,f", [(beam, "none")])
    related = [(beam, "none")]
    if rest:
        related.append((b.beam("Rest", (l + s, 0, 0), (l + s + PROPPED_PAST, 0, 0), (0, 0, 1), profile), "none"))
    b.curve_connection("B", (l, 0, 0), (l + s + PROPPED_PAST, 0, 0), (0, 0, 1), "fixed", related)
    load = b.point_connection("P", (l / 2, 0, 0), "none", [(beam, "none")])
    b.load_case("LC1", [(load, "point", (0.0, 0.0, -PROPPED_LOAD))])
    return b.finish()


# A beam on two supports with a point connection in its middle, under a point load there in the first load case and
# under a load by length in the second, and a combination of the two.
JOINTED_L, JOINTED_LOAD, JOINTED_LINE_LOAD, JOINTED_FACTORS = 4.0, 10.0e3, 5.0e3, (1.35, 1.5)


def jointed_beam() -> ifcopenshell.file:
    b = Builder("Beam with a joint between its ends")
    l = JOINTED_L
    profile = b.f.create_entity(
        "IfcRectangleProfileDef", ProfileType="AREA", ProfileName="Square", XDim=FRAME_SIDE, YDim=FRAME_SIDE
    )
    beam = b.beam("Beam", (0, 0, 0), (l, 0, 0), (0, 0, 1), profile)
    b.point_connection("A", (0, 0, 0), "dof:t,t,t,t,f,f", [(beam, "none")])
    b.point_connection("B", (l, 0, 0), "dof:f,t,t,f,f,f", [(beam, "none")])
    joint = b.point_connection("Joint", (l / 2, 0, 0), "none", [(beam, "none")])
    b.load_case("LC1", [(joint, "point", (0.0, 0.0, -JOINTED_LOAD))])
    b.load_case("LC2", [(beam, "line", (0.0, 0.0, -JOINTED_LINE_LOAD))])
    b.load_combination("ULS", JOINTED_FACTORS)
    return b.finish()


# Two beams end to end along a fixed line support, each joined to it by a spring of SPRUNG_K by length along z
# (rigid along x and y and in twist), under a uniform load: each settles by SPRUNG_LOAD / SPRUNG_K everywhere. Beams
# of another length than SPRUNG_L may be meshed into segments that are not whole binary fractions of a metre.
SPRUNG_L, SPRUNG_K, SPRUNG_LOAD = 2.0, 1.0e7, 10.0e3


def sprung_beams(length: float = SPRUNG_L) -> ifcopenshell.file:
    b = Builder("Two beams on a sprung line")
    l = length
    profile = b.f.create_entity(
        "IfcRectangleProfileDef", ProfileType="AREA", ProfileName="Square", XDim=FRAME_SIDE, YDim=FRAME_SIDE
    )
    beams = [b.beam(name, (x, 0, 0), (x + l, 0, 0), (0, 0, 1), profile) for name, x in (("Left", 0), ("Right", l))]
    relation = f"dof:t,t,k={SPRUNG_K},t,f,f"
    b.curve_connection("Line", (0, 0, 0), (2 * l, 0, 0), (0, 0, 1), "fixed", [(beam, relation) for beam in beams])
    b.load_case("LC1", [(beam, "line", (0.0, 0.0, -SPRUNG_LOAD)) for beam in beams])
    return b.finish()


# A beam whose root lies on a surface support holding its translations, with a point load at its tip. A point
# connection at the root holds its twist alone, which the surface support does not.
ROOTED_L, ROOTED_C, ROOTED_LOAD = 3.0, 1.0, 10.0e3


def rooted_beam(support="pinned", relation="none") -> ifcopenshell.file:
    b = Builder("Beam rooted on a surface support")
    l, c = ROOTED_L, ROOTED_C
    profile = b.f.create_entity(
        "IfcRectangleProfileDef", ProfileType="AREA", ProfileName="Square", XDim=FRAME_SIDE, YDim=FRAME_SIDE
    )
    beam = b.beam("Beam", (0, 0, 0), (l, 0, 0), (0, 0, 1), profile)
    ground = [(0, -0.5, 0), (c, -0.5, 0), (c, 0.5, 0), (0, 0.5, 0)]
    b.surface_connection("Ground", ground, (0, 0, 1), (1, 0, 0), support, [(beam, relation)])
    b.point_connection("Twist", (0, 0, 0), "dof:f,f,f,t,f,f", [(beam, "none")])
    tip = b.point_connection("Tip", (l, 0, 0), "none", [(beam, "none")])
    b.load_case("LC1", [(tip, "point", (0.0, 0.0, -ROOTED_LOAD))])
    return b.finish()


# A slab cantilevered from two surface supports side by side, holding its translations, the first under
# x = 0 to 1 and the second under x = 1 to 2, under a uniform pressure. With held, a curve support along its edge at
# x = 0, a curve support across the border of the two at y = 1, from x = 0 to 1.5, and a post at (0.5, 0.5) also
# hold it, on nodes the surface supports hold; without, the same connections hold nothing and only join the slab,
# so that the mesh is the same. Both have a column under the slab at (1.5, 1.5), pinned at its foot. With past, the
# first surface support runs that far past the slab's edge at x = 0.
GROUND_X, GROUND_Y, GROUND_T, GROUND_PRESSURE = 4.0, 2.0, 0.2, 10.0e3


def grounded_slab(held: bool = True, past: float = 0.0) -> ifcopenshell.file:
    b = Builder("Slab on two surface supports")
    x, y = GROUND_X, GROUND_Y
    slab = b.panel("Slab", [(0, 0, 0), (x, 0, 0), (x, y, 0), (0, y, 0)], (0, 0, 1), (1, 0, 0), GROUND_T)
    for name, (x0, x1) in (("Ground 1", (-past, 1.0)), ("Ground 2", (1.0, 2.0))):
        corners = [(x0, 0, 0), (x1, 0, 0), (x1, y, 0), (x0, y, 0)]
        b.surface_connection(name, corners, (0, 0, 1), (1, 0, 0), "pinned", [(slab, "none")])
    condition = "pinned" if held else "none"
    b.curve_connection("Edge", (0, 0, 0), (0, y, 0), (0, 0, 1), condition, [(slab, "none")])
    b.curve_connection("Line", (0, y / 2, 0), (1.5, y / 2, 0), (0, 0, 1), condition, [(slab, "none")])
    b.point_connection("Post", (0.5, 0.5, 0), condition, [(slab, "none")])
    profile = b.f.create_entity(
        "IfcRectangleProfileDef", ProfileType="AREA", ProfileName="Square", XDim=FRAME_SIDE, YDim=FRAME_SIDE
    )
    column = b.beam("Column", (1.5, 1.5, -3.0), (1.5, 1.5, 0), (1, 0, 0), profile)
    b.point_connection("Joint", (1.5, 1.5, 0), "none", [(slab, "none"), (column, "none")])
    b.point_connection("Foot", (1.5, 1.5, -3.0), "pinned", [(column, "none")])
    b.load_case("LC1", [(slab, "planar", (0.0, 0.0, -GROUND_PRESSURE))])
    return b.finish()


# The frame with a hinge at the knee: the column is rigid to the knee connection and the beam pinned to it. The
# beam's tip support also holds its twist. A horizontal load at the knee is shared by the column bending and the
# beam's axial stiffness. With column "pinned" both members are pinned to the knee, whose rotations are then
# reached by no member. With beam_offset, the beam starts that far from the knee and is joined to it with an
# eccentricity, which unifies the knee with the beam's end on all six degrees of freedom.
HINGE_SPAN, HINGE_HEIGHT, HINGE_SIDE, HINGE_LOAD = 3.0, 4.0, 0.3, 10.0e3


def hinged_frame(cases=("LC1",), beam_offset=0.0, column="none") -> ifcopenshell.file:
    b = Builder("Hinged frame")
    l, h = HINGE_SPAN, HINGE_HEIGHT
    profile = b.f.create_entity(
        "IfcRectangleProfileDef", ProfileType="AREA", ProfileName="Square", XDim=HINGE_SIDE, YDim=HINGE_SIDE
    )
    column_member = b.beam("Column", (0, 0, 0), (0, 0, h), (1, 0, 0), profile)
    beam = b.beam("Beam", (beam_offset, 0, h), (l, 0, h), (0, 0, 1), profile)
    b.point_connection("Base", (0, 0, 0), "fixed", [(column_member, "none")])
    to_beam = (beam, "pinned", 0.0) if beam_offset else (beam, "pinned")
    knee = b.point_connection("Knee", (0, 0, h), "none", [(column_member, column), to_beam])
    b.point_connection("Tip", (l, 0, h), "dof:t,t,t,t,f,f", [(beam, "none")])
    for i, case in enumerate(cases):
        b.load_case(case, [(knee, "point", (HINGE_LOAD * (i + 1), 0.0, 0.0))])
    return b.finish()


# A column on a sprung foot, loaded at its top by SWAY_LOAD along x in one load case and along y in another. Its
# relationship to the base turns on springs: SWAY_KY about its own y axis, which is across x, and SWAY_KZ about its own
# z axis, which is x; the stiffnesses differ, so that a spring written in other axes shows. With arm, the column starts
# that far above the base and is joined to it with an eccentricity, the springs being at the column's foot. With ground,
# the base itself also turns on springs of SWAY_GROUND to the ground, where it is clamped otherwise. With beside, the
# base is drawn that far beside the column's foot, as a file written with rounding can draw it. With turned, the
# relationship's condition is turned a quarter about the column and its two stiffnesses swapped, the same springs.
SWAY_H, SWAY_SIDE, SWAY_KY, SWAY_KZ, SWAY_GROUND, SWAY_LOAD = 4.0, 0.3, 2.0e7, 1.0e7, 3.0e7, 10.0e3


def sprung_column(arm=0.0, ground=False, beside=0.0, turned=False) -> ifcopenshell.file:
    b = Builder("Column on a sprung foot")
    profile = b.f.create_entity(
        "IfcRectangleProfileDef", ProfileType="AREA", ProfileName="Square", XDim=SWAY_SIDE, YDim=SWAY_SIDE
    )
    column = b.beam("Column", (0, 0, arm), (0, 0, SWAY_H), (1, 0, 0), profile)
    support = f"dof:t,t,t,k={SWAY_GROUND},k={SWAY_GROUND},t" if ground else "fixed"
    about_y, about_z = (SWAY_KZ, SWAY_KY) if turned else (SWAY_KY, SWAY_KZ)
    foot = (column, f"dof:t,t,t,t,k={about_y},k={about_z}")
    base = b.point_connection("Base", (beside, 0, 0), support, [(*foot, 0.0) if arm else foot])
    if turned:
        (relation,) = base.ConnectsStructuralMembers
        relation.ConditionCoordinateSystem = b.f.create_entity(
            "IfcAxis2Placement3D",
            Location=b.point((0, 0, 0)),
            Axis=b.direction((0, -1, 0)),
            RefDirection=b.direction((1, 0, 0)),
        )
    top = b.point_connection("Top", (0, 0, SWAY_H), "none", [(column, "none")])
    b.load_case("LC1", [(top, "point", (SWAY_LOAD, 0.0, 0.0))])
    b.load_case("LC2", [(top, "point", (0.0, SWAY_LOAD, 0.0))])
    return b.finish()


# Cantilevers rising at INCLINE_ANGLES degrees from the horizontal, side by side, each clamped at its foot and
# carrying a vertical line load per length projected along the load, that is per horizontal length: one load
# case. Each carries INCLINE_LOAD times its length times the cosine of its angle.
INCLINE_ANGLES, INCLINE_LENGTH, INCLINE_SIDE, INCLINE_LOAD, INCLINE_SPACING = (30.0, 45.0, 60.0), 4.0, 0.3, 5.0e3, 2.0


def inclined_cantilevers(angles=INCLINE_ANGLES, load=(0.0, 0.0, -INCLINE_LOAD)) -> ifcopenshell.file:
    b = Builder("Inclined cantilevers")
    profile = b.f.create_entity(
        "IfcRectangleProfileDef", ProfileType="AREA", ProfileName="Square", XDim=INCLINE_SIDE, YDim=INCLINE_SIDE
    )
    actions = []
    for i, angle in enumerate(angles):
        y, a = i * INCLINE_SPACING, math.radians(angle)
        foot, top = (0.0, y, 0.0), (INCLINE_LENGTH * math.cos(a), y, INCLINE_LENGTH * math.sin(a))
        member = b.beam(f"Cantilever {angle:g}", foot, top, (0, 1, 0), profile)
        b.point_connection(f"Foot {angle:g}", foot, "fixed", [(member, "none")])
        b.point_connection(f"Top {angle:g}", top, "none", [(member, "none")])
        actions.append((member, "line", load, "projected"))
    b.load_case("LC1", actions)
    return b.finish()


# A panel rising at TILT_ANGLE degrees from the horizontal, clamped along its lower edge, under a vertical pressure
# per area projected along the load, that is per plan area: one load case. It carries TILT_PRESSURE times its
# area times the cosine of its angle.
TILT_ANGLE, TILT_WIDTH, TILT_DEPTH, TILT_T, TILT_PRESSURE = 30.0, 2.0, 3.0, 0.2, 4.0e3


def tilted_panel(angle=TILT_ANGLE) -> ifcopenshell.file:
    b = Builder("Tilted panel")
    a, w, d = math.radians(angle), TILT_WIDTH, TILT_DEPTH
    rise = (0.0, d * math.cos(a), d * math.sin(a))
    corners = [(0.0, 0.0, 0.0), (w, 0.0, 0.0), (w, *rise[1:]), (0.0, *rise[1:])]
    panel = b.panel("Panel", corners, (0.0, -math.sin(a), math.cos(a)), (1, 0, 0), TILT_T)
    b.curve_connection("Base", corners[0], corners[1], (0, 0, 1), "fixed", [(panel, "none")])
    b.load_case("LC1", [(panel, "planar", (0.0, 0.0, -TILT_PRESSURE), "projected")])
    return b.finish()


# A level load-transfer panel, DECK_X by DECK_Y, under DECK_LOAD downwards in the first load case and DECK_UPLIFT upwards
# in the second, and a combination of the two, with a beam along each of the given sides (S and N, along x, E and W,
# along y), free to turn in bending at its supports and held in twist there. The other sides have a connection to the
# panel alone. With hang, the panel runs on past the beams S and N by that much.
DECK_X, DECK_Y, DECK_LOAD, DECK_UPLIFT, DECK_FACTORS = 7.5, 5.0, 3.0e3, 1.0e3, (1.35, 1.5)


def deck(sides="SENW", hang=0.0) -> ifcopenshell.file:
    b = Builder("Deck")
    x, y = DECK_X, DECK_Y
    profile = b.f.create_entity(
        "IfcRectangleProfileDef", ProfileType="AREA", ProfileName="Square", XDim=FRAME_SIDE, YDim=FRAME_SIDE
    )
    panel = b.transfer_panel(
        "Deck", [(0, -hang, 0), (x, -hang, 0), (x, y + hang, 0), (0, y + hang, 0)], (0, 0, 1), (1, 0, 0)
    )
    ends = {
        "S": ((0, 0, 0), (x, 0, 0)),
        "E": ((x, 0, 0), (x, y, 0)),
        "N": ((x, y, 0), (0, y, 0)),
        "W": ((0, y, 0), (0, 0, 0)),
    }
    beams = {side: b.beam(f"Beam {side}", *ends[side], (0, 0, 1), profile) for side in sides}
    for corner, (one, two) in {(0, 0, 0): "SW", (x, 0, 0): "SE", (x, y, 0): "NE", (0, y, 0): "NW"}.items():
        here = [(beams[side], "dof:t,t,t,t,f,f") for side in (one, two) if side in beams]
        if here:
            b.point_connection(f"Support {one}{two}", corner, "fixed", here)
    for side, (start, end) in ends.items():
        beam = [(beams[side], "none")] if side in beams else []
        b.curve_connection(f"Edge {side}", start, end, (0, 0, 1), "none", [(panel, "none"), *beam])
    b.load_case("LC1", [(panel, "planar", (0.0, 0.0, -DECK_LOAD))])
    b.load_case("LC2", [(panel, "planar", (0.0, 0.0, DECK_UPLIFT))])
    b.load_combination("ULS", DECK_FACTORS)
    return b.finish()


# A load-transfer panel that stands out by CANOPY_D from the top of a wall, CANOPY_X long and CANOPY_H high, clamped at
# its foot. First load case: CANOPY_LOAD downwards on the panel, which bends the wall by its moment about the wall's top.
# Second: a load by length along the connection at the wall's top, at right angles to the wall. Third: self-weight, with
# the panel's own, CANOPY_T thick. Poisson's ratio is zero, so that the wall bends as a strip does.
CANOPY_X, CANOPY_D, CANOPY_H, CANOPY_T, CANOPY_LOAD, CANOPY_PUSH = 2.0, 1.5, 3.0, 0.05, 2.0e3, 1.0e3


def canopy() -> ifcopenshell.file:
    b = Builder("Canopy", {**CONCRETE, "nu": 0.0})
    x, d, h = CANOPY_X, CANOPY_D, CANOPY_H
    wall = b.panel("Wall", [(0, 0, 0), (x, 0, 0), (x, 0, h), (0, 0, h)], (0, -1, 0), (1, 0, 0), BOX_T)
    corners = [(0, 0, h), (x, 0, h), (x, d, h), (0, d, h)]
    panel = b.transfer_panel("Panel", corners, (0, 0, 1), (1, 0, 0), CANOPY_T)
    b.curve_connection("Foot", (0, 0, 0), (x, 0, 0), (0, 0, 1), "fixed", [(wall, "none")])
    top = b.curve_connection("Top", (0, 0, h), (x, 0, h), (0, 0, 1), "none", [(wall, "none"), (panel, "none")])
    b.load_case("LC1", [(panel, "planar", (0.0, 0.0, -CANOPY_LOAD))])
    b.load_case("LC2", [(top, "line", (0.0, CANOPY_PUSH, 0.0))])
    b.load_case("LC3", [], self_weight=(0.0, 0.0, -1.0))
    return b.finish()


# A load-transfer panel, SPAN_X by SPAN_Y, that spans from a pinned line support, joined to no member, to a beam on two
# supports. Loads act on connections joined to the panel alone: SPAN_POINT downwards at a third of the span from the line
# support, in the first load case, and SPAN_LINE downwards along a line across the span, in the second.
SPAN_X, SPAN_Y, SPAN_POINT, SPAN_LINE = 4.0, 3.0, 9.0e3, 2.0e3


def spanning_panel() -> ifcopenshell.file:
    b = Builder("Spanning panel")
    x, y = SPAN_X, SPAN_Y
    profile = b.f.create_entity(
        "IfcRectangleProfileDef", ProfileType="AREA", ProfileName="Square", XDim=FRAME_SIDE, YDim=FRAME_SIDE
    )
    panel = b.transfer_panel("Panel", [(0, 0, 0), (x, 0, 0), (x, y, 0), (0, y, 0)], (0, 0, 1), (1, 0, 0))
    beam = b.beam("Beam", (0, y, 0), (x, y, 0), (0, 0, 1), profile)
    for name, at in (("Left", 0), ("Right", x)):
        b.point_connection(name, (at, y, 0), "fixed", [(beam, "dof:t,t,t,t,f,f")])
    b.curve_connection("Ground", (0, 0, 0), (x, 0, 0), (0, 0, 1), "pinned", [(panel, "none")])
    b.curve_connection("Bearing", (0, y, 0), (x, y, 0), (0, 0, 1), "none", [(beam, "none"), (panel, "none")])
    post = b.point_connection("Post", (x / 4, y / 3, 0), "none", [(panel, "none")])
    partition = b.curve_connection("Partition", (x / 2, 0, 0), (x / 2, y, 0), (0, 0, 1), "none", [(panel, "none")])
    b.load_case("LC1", [(post, "point", (0.0, 0.0, -SPAN_POINT))])
    b.load_case("LC2", [(partition, "line", (0.0, 0.0, -SPAN_LINE))])
    return b.finish()


def turned(ifc_file: ifcopenshell.file, decimals: int, pitch: float = 35.0, yaw: float = 25.0) -> ifcopenshell.file:
    """A model of surfaces turned in space, with its coordinates rounded to some decimals of a metre, as a file gives a
    sloped roof or a wall at an angle: the corners of a face then lie a little off one plane. Its planar loads turn with
    it, as loads in the surfaces' local axes. A condition in global axes is to hold all directions alike."""
    a, c = math.radians(pitch), math.radians(yaw)
    slope = [[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]]
    plan = [[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]]
    turn = [[sum(p * s for p, s in zip(row, column)) for column in zip(*slope)] for row in plan]

    def moved(vector):
        return [sum(t * v for t, v in zip(row, vector)) for row in turn]

    local = {c.PointOnRelatingElement for c in ifc_file.by_type("IfcConnectionPointEccentricity")}
    for point in ifc_file.by_type("IfcCartesianPoint"):
        place = point.Coordinates if point in local else moved(point.Coordinates)
        point.Coordinates = [round(v, decimals) for v in place]
    for direction in ifc_file.by_type("IfcDirection"):
        direction.DirectionRatios = moved(direction.DirectionRatios)
    for action in ifc_file.by_type("IfcStructuralPlanarAction"):
        action.GlobalOrLocal = "LOCAL_COORDS"
    return ifc_file


def every_kind() -> ifcopenshell.file:
    """A model with a value of every kind ifc2ca reads, for the reading of units, not for an analysis: lengths (its
    topology and placements, a thickness, an I-shape's dimensions and an eccentricity), section values stated in a
    property set, a modulus and a density, springs at a point, along a line and over a surface, and point, line and
    planar loads with moments, under self-weight."""
    b = Builder("Every kind of value")
    f = b.f
    profile = f.create_entity(
        "IfcIShapeProfileDef",
        ProfileType="AREA",
        ProfileName="I",
        OverallWidth=0.15,
        OverallDepth=0.3,
        WebThickness=0.0071,
        FlangeThickness=0.0107,
    )
    # MomentOfInertiaZ and TorsionalConstantX come from the shape.
    f.create_entity(
        "IfcProfileProperties",
        Name="Pset_ProfileMechanical",
        ProfileDefinition=profile,
        Properties=[
            b._property("CrossSectionArea", 5.38e-3, "IfcAreaMeasure"),
            b._property("MomentOfInertiaY", 8.36e-5, "IfcMomentOfInertiaMeasure"),
            b._property("WarpingConstant", 1.26e-7, "IfcWarpingConstantMeasure"),
        ],
    )
    beam = b.beam("Beam", (0, 0, 0), (4, 0, 0), (0, 0, 1), profile)
    corners = [(0, 1, 0), (4, 1, 0), (4, 3, 0), (0, 3, 0)]
    slab = b.panel("Slab", corners, (0, 0, 1), (1, 0, 0), 0.2)
    b.point_connection("Spring", (0, 0, 0), "spring:1e7:1e6", [(beam, "none")])
    b.point_connection("Offset", (4, 0, -0.3), "pinned", [(beam, "none", 4.0)])
    point = b.point_connection("Point", (2, 0, 0), "none", [(beam, "none")])
    b.curve_connection("Edge", (0, 3, 0), (4, 3, 0), (0, 0, 1), "dof:k=1e6,t,k=2e6,t,f,k=3e5", [(slab, "none")])
    b.surface_connection("Ground", corners, (0, 0, 1), (1, 0, 0), "spring:5e6:0", [(slab, "none")])
    actions = [(point, "point", (1e3, 0.0, -5e3)), (beam, "line", (0.0, 0.0, -2e3))]
    b.load_case("LC1", actions + [(slab, "planar", (0.0, 0.0, -3e3), "projected")], self_weight=(0.0, 0.0, -1.0))
    for load in f.by_type("IfcStructuralLoadSingleForce"):
        load.MomentY = 2e3
    for load in f.by_type("IfcStructuralLoadLinearForce"):
        load.LinearMomentX = 500.0
    return b.finish()


# Every kind of value restated (restated): its measure type and what one of its new unit is in SI.
RESTATED = (
    ("IfcLengthMeasure", 1e-3),
    ("IfcPlaneAngleMeasure", math.pi / 180),
    ("IfcForceMeasure", 1e3),
    ("IfcTorqueMeasure", 1e3),
    ("IfcLinearForceMeasure", 1e3),
    ("IfcLinearMomentMeasure", 1e3),
    ("IfcPlanarForceMeasure", 1e3),
    ("IfcModulusOfElasticityMeasure", 1e6),
    ("IfcShearModulusMeasure", 1e6),
    ("IfcMassDensityMeasure", 1e3),
    ("IfcAreaMeasure", 1e-6),
    ("IfcMomentOfInertiaMeasure", 1e-12),
    ("IfcWarpingConstantMeasure", 1e-18),
    ("IfcLinearStiffnessMeasure", 1e6),
    ("IfcRotationalStiffnessMeasure", 1e3),
    ("IfcModulusOfLinearSubgradeReactionMeasure", 1e3),
    ("IfcModulusOfRotationalSubgradeReactionMeasure", 1e3),
    ("IfcModulusOfSubgradeReactionMeasure", 1e3),
)


def restated(ifc_file: ifcopenshell.file) -> ifcopenshell.file:
    """A copy of the model with every value restated, and the project's units changed to match: lengths in mm,
    angles in degrees, forces in kN, moments in kN.m, line loads in kN/m and kN.m/m, pressures in kN/m2, moduli in
    N/mm2, densities in t/m3, section values in mm2, mm4 and mm6, and springs in kN/mm, kN.m/rad, kN/m2, kN/rad and
    kN/m3. Each value is written to 12 digits, as a file states it: 0.3 m as 300 mm. ifc2ca must read it as the
    original."""
    f = ifcopenshell.file.from_string(ifc_file.to_string())

    def restate(value, factor):
        if isinstance(value, tuple):
            return tuple(restate(v, factor) for v in value)
        return float(f"{value / factor:.12g}")

    for measure, factor in RESTATED:
        for element, attribute, value in list(ifcopenshell.util.unit.iter_element_and_attributes_per_type(f, measure)):
            if isinstance(value, ifcopenshell.entity_instance):
                value.wrappedValue = restate(value.wrappedValue, factor)
            else:
                setattr(element, attribute.name(), restate(value, factor))

    def si(kind, name, prefix=None):
        return f.create_entity("IfcSIUnit", UnitType=kind, Name=name, Prefix=prefix)

    def derived(kind, *elements):
        return f.create_entity(
            "IfcDerivedUnit",
            UnitType=kind,
            Elements=[f.create_entity("IfcDerivedUnitElement", Unit=u, Exponent=e) for u, e in elements],
        )

    mm, m, kn, n, rad = (
        si("LENGTHUNIT", "METRE", "MILLI"),
        si("LENGTHUNIT", "METRE"),
        si("FORCEUNIT", "NEWTON", "KILO"),
        si("FORCEUNIT", "NEWTON"),
        si("PLANEANGLEUNIT", "RADIAN"),
    )
    degree = f.create_entity(
        "IfcConversionBasedUnit",
        Dimensions=f.create_entity("IfcDimensionalExponents", 0, 0, 0, 0, 0, 0, 0),
        UnitType="PLANEANGLEUNIT",
        Name="degree",
        ConversionFactor=f.create_entity(
            "IfcMeasureWithUnit",
            ValueComponent=f.create_entity("IfcPlaneAngleMeasure", math.pi / 180),
            UnitComponent=rad,
        ),
    )
    units = [
        mm,
        degree,
        kn,
        derived("TORQUEUNIT", (kn, 1), (m, 1)),
        derived("LINEARFORCEUNIT", (kn, 1), (m, -1)),
        derived("LINEARMOMENTUNIT", (kn, 1), (m, 1), (m, -1)),
        derived("PLANARFORCEUNIT", (kn, 1), (m, -2)),
        derived("MODULUSOFELASTICITYUNIT", (n, 1), (mm, -2)),
        derived("SHEARMODULUSUNIT", (n, 1), (mm, -2)),
        derived("MASSDENSITYUNIT", (si("MASSUNIT", "GRAM", "MEGA"), 1), (m, -3)),
        si("AREAUNIT", "SQUARE_METRE", "MILLI"),
        derived("MOMENTOFINERTIAUNIT", (mm, 4)),
        derived("WARPINGCONSTANTUNIT", (mm, 6)),
        derived("LINEARSTIFFNESSUNIT", (kn, 1), (mm, -1)),
        derived("ROTATIONALSTIFFNESSUNIT", (kn, 1), (m, 1), (rad, -1)),
        derived("MODULUSOFLINEARSUBGRADEREACTIONUNIT", (kn, 1), (m, -2)),
        derived("MODULUSOFROTATIONALSUBGRADEREACTIONUNIT", (kn, 1), (rad, -1)),
        derived("MODULUSOFSUBGRADEREACTIONUNIT", (kn, 1), (m, -3)),
    ]
    (assignment,) = f.by_type("IfcUnitAssignment")
    kinds = {unit.UnitType for unit in units}
    assignment.Units = [u for u in assignment.Units if getattr(u, "UnitType", None) not in kinds] + units
    return f
