# Ifc2CA - IFC Code_Aster utility
# Copyright (C) 2020, 2021, 2023, 2024 Ioannis P. Christovasilis <ipc@aethereng.com>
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

import inspect
import itertools
import logging
from pathlib import Path

import meshlane
import numpy as np
from jinja2 import Environment, FileSystemLoader

from . import runtime
from .connectivity import (
    DOF_NAMES,
    FreeConnectionsError,
    _complement,
    _dofs,
    _kind,
    find_free_directions,
    free_connections_report,
    gaps_report,
    has_springs,
    held_on_face,
    is_flat,
    line_stretches,
    model_tolerance,
    partial_line_relations,
    plan_line_ties,
    plan_springs,
    plan_ties,
)

logger = logging.getLogger(__name__)

flatten = itertools.chain.from_iterable

includeZeroLength1DSprings = False


class CommandFileConstructor:
    def __init__(self, data: dict):
        self.data = data
        self.env = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates"))

    def getGroupName(self, name):
        if "|" in name:
            info = name.split("|")
            sortName = "".join(c for c in info[0] if c.isupper())
            return f"{sortName[2:]}_{info[1]}"
        else:
            return name

    def _conditionRows(self, condition, orientation):
        """The tied degrees of freedom of a condition, one row each along an axis of the orientation, and the
        stiffness of each sprung degree of freedom.

        A row is tied when its value is True, and sprung when it is a positive stiffness. Each row records its
        name, so that a relation found redundant at a point can be left out there (see connectivity.py)."""
        rows = {"names": [], "axes": [], "sans": [], "keep": []}
        stiffnesses = [0.0] * len(DOF_NAMES)
        for i, name in enumerate(DOF_NAMES):
            value = condition.get(name)
            if isinstance(value, bool) and value:
                rows["names"].append(name)
                rows["axes"].append(tuple(orientation[i % 3]))
                rows["sans"].append([])
                rows["keep"].append(True)
            elif isinstance(value, float) and value > 0:
                stiffnesses[i] = value
        return rows, tuple(stiffnesses)

    def _mark_empty_edge_rows(self, edges, mesh, tie_points=(), tolerance=0.0):
        """Mark each row of a curve connection's ties that holds no node: one left out at points and stretches
        that hold all the line's nodes, as a line of one segment between two points where connections end, whose
        ties there hold both its nodes. A relation's row holds the line's nodes of its group, all of them unless the
        member meets part of the line. Code_Aster refuses a tie of no node; such a row is not written. Without the
        mesh, every row is written."""
        points = {point["name"]: np.array(point["coordinates"], dtype=float) for point in tie_points}
        for conn in edges:
            for liaisons in [conn["liaisons"]] + [rel["liaisons"] for rel in conn["related_members"]]:
                nodes = None
                if mesh is not None:
                    nodes = {int(n) for n in mesh.point_sets.get(liaisons["groupNames"][-1], ())}
                liaisons["empty"] = [
                    nodes is not None and nodes <= self._left_out(nodes, sans, mesh, points, tolerance)
                    for sans in liaisons["sans"]
                ]

    @staticmethod
    def _left_out(nodes, sans, mesh, points, tolerance):
        """The nodes of the line that the row's SANS_GROUP_NO takes out: those at its points, within the radius
        of their node groups, and those in its stretches' node groups."""
        out = set()
        for name in sans:
            if name in points:
                near = np.linalg.norm(mesh.points[sorted(nodes)] - points[name], axis=1) <= tolerance
                out |= {n for n, hit in zip(sorted(nodes), near) if hit}
            else:
                out |= {int(n) for n in mesh.point_sets.get(name, ())}
        return out

    @staticmethod
    def _tie_rows(connections):
        """Every tie row that is written, as one equation over node pairs, c1 . D(node 1) + c2 . D(node 2) = 0:
        (connection's group, own, group 1, group 2, terms 1, terms 2, groups left out), each side a tuple of
        (degree of freedom, coefficient). A connection's own rows (its support) tie its nodes alone, so side 2
        is empty. A relation's rows tie the member's nodes to the connection's; `own` is False for an eccentric
        relation, whose member nodes are not at the connection. The command file plans the rows of surface
        supports itself (_surface_plan)."""
        rows = []
        for conn in connections:
            point = conn["geometry_type"] == "Vertex"
            if conn["geometry_type"] not in ("Vertex", "Edge"):
                continue
            liaisons = conn["liaisons"]
            for i in range(len(liaisons["coeffs"])):
                if (point and not liaisons["keep"][i]) or (not point and liaisons["empty"][i]):
                    continue
                terms = tuple(zip(liaisons["dofs"][i], liaisons["coeffs"][i]))
                group = liaisons["groupNames"][0]
                sans = () if point else tuple(liaisons["sans"][i])
                rows.append((conn["groupName"], True, group, group, terms, (), sans))
            for rel in conn["related_members"]:
                liaisons = rel["liaisons"]
                for i in range(len(liaisons["coeffs"])):
                    if (point and not liaisons["keep"][i]) or (not point and liaisons["empty"][i]):
                        continue
                    terms = tuple(zip(liaisons["dofs"][i], liaisons["coeffs"][i]))
                    sans = () if point else tuple(liaisons["sans"][i])
                    group1, group2 = liaisons["groupNames"][0], liaisons["groupNames"][3]
                    rows.append(
                        (conn["groupName"], not rel["eccentricity"], group1, group2, terms[:3], terms[3:], sans)
                    )
        return rows

    @staticmethod
    def _short(terms1, terms2):
        """The equation without its terms of coefficient exactly zero, negated if need be, exactly, so that its
        first coefficient is positive: equal equations then read the same. Each side keeps one term, as
        LIAISON_GROUP asks for both."""
        side1 = tuple((dof, c) for dof, c in terms1 if c != 0.0)
        side2 = tuple((dof, c) for dof, c in terms2 if c != 0.0)
        if side1[0][1] < 0:
            side1 = tuple((dof, -c) for dof, c in side1)
            side2 = tuple((dof, -c) for dof, c in side2)
        return side1, side2 or ((side1[0][0], 0.0),)

    @staticmethod
    def _near_connections(connections, tolerance):
        """For each connection's group, the groups of the connections whose boxes, grown by the tolerance, meet
        its own (itself included)."""
        names, lows, highs = [], [], []
        for conn in connections:
            if conn["geometry_type"] in ("Vertex", "Edge"):
                points = np.array(conn["geometry"], dtype=float).reshape(-1, 3)
                names.append(conn["groupName"])
                lows.append(points.min(axis=0) - tolerance)
                highs.append(points.max(axis=0) + tolerance)
        near = {name: {name} for name in names}
        if not names:
            return near
        lows, highs = np.array(lows), np.array(highs)
        # Along x, sorted by the boxes' low ends: the boxes that may meet box i start between its low and high end.
        order = np.argsort(lows[:, 0], kind="stable")
        lows, highs = lows[order], highs[order]
        names = [names[i] for i in order]
        ends = np.searchsorted(lows[:, 0], highs[:, 0], side="right")
        for i in range(len(names)):
            others = np.arange(i + 1, ends[i])
            meet = np.all(lows[others] <= highs[i], axis=1) & np.all(lows[i] <= highs[others], axis=1)
            for j in others[meet]:
                near[names[i]].add(names[j])
                near[names[j]].add(names[i])
        return near

    def _surface_plan(self, connections, tolerance):
        """What the command file needs to plan the rows of surface supports on the mesh it reads
        (runtime.plan_surface_ties): the supports' rows, the translation rows written near them that may hold the
        same nodes, and the source of that module. None without rows of surface supports."""
        supports, boxes = [], []
        for conn in connections:
            if conn["geometry_type"] != "Face":
                continue
            for rel in conn["related_members"]:
                liaisons = rel["liaisons"]
                rows = []
                for i in range(len(liaisons["names"])):
                    terms = tuple(zip(liaisons["dofs"][i], liaisons["coeffs"][i]))
                    side1, side2 = self._short(terms, tuple((dof, 0.0) for dof, _ in terms))
                    rows.append(
                        {
                            "axis": tuple(float(v) for v in liaisons["axes"][i]),
                            "DDL_1": tuple(dof for dof, _ in side1),
                            "COEF_MULT_1": tuple(float(c) for _, c in side1),
                            "DDL_2": tuple(dof for dof, _ in side2),
                            "COEF_MULT_2": tuple(float(c) for _, c in side2),
                        }
                    )
                if rows:
                    supports.append(
                        {"node": ("member", rel["relating_member"]), "group": rel["groupName1"], "rows": rows}
                    )
            points = np.array(conn["geometry"], dtype=float).reshape(-1, 3)
            boxes.append((points.min(axis=0) - tolerance, points.max(axis=0) + tolerance))
        if not supports:
            return None

        def near(conn):
            points = np.array(conn["geometry"], dtype=float).reshape(-1, 3)
            low, high = points.min(axis=0), points.max(axis=0)
            return any(np.all(low <= top) and np.all(bottom <= high) for bottom, top in boxes)

        def written(liaisons, to, point):
            """The translation rows written of the liaisons, from a node to `to` (None: the ground)."""
            rows = [
                i
                for i, name in enumerate(liaisons["names"])
                if _kind(name) == "T" and (liaisons["keep"][i] if point else not liaisons["empty"][i])
            ]
            return {
                "to": to,
                "axes": [tuple(float(v) for v in liaisons["axes"][i]) for i in rows],
                "sans": [[] if point else list(liaisons["sans"][i]) for i in rows],
            }

        holders = []
        for conn in connections:
            if conn["geometry_type"] not in ("Vertex", "Edge") or not near(conn):
                continue
            point = conn["geometry_type"] == "Vertex"
            node = ("conn", conn["ref_id"])
            holders.append(
                {"node": node, "group": conn["groupName"], "links": [written(conn["liaisons"], None, point)]}
            )
            for rel in conn["related_members"]:
                if not rel["eccentricity"]:
                    member = ("member", rel["relating_member"])
                    links = [written(rel["liaisons"], node, point)]
                    holders.append({"node": member, "group": rel["groupName1"], "links": links})
        # The module's source after its licence header, which the command file carries already.
        lines = inspect.getsource(runtime).splitlines()
        source = "\n".join(lines[next(i for i, line in enumerate(lines) if line.startswith('"""')) :])
        return {"source": source, "holders": repr(holders), "supports": repr(supports)}

    def _ties(self, connections, tolerance):
        """The LIAISON_GROUP occurrences of the tie rows, in short form (see _short). Rows of the same equation
        share an occurrence, which Code_Aster pairs node to node by position, when their connections lie
        further apart than the tolerance: each node's nearest partner is then its own. A row of an eccentric
        relation has an occurrence of its own. One occurrence holds many rows, so the Code_Aster command
        AFFE_CHAR_MECA reads a few hundred occurrences in place of tens of thousands."""
        near = self._near_connections(connections, tolerance)
        ties, open_ties = [], {}
        for conn, own, group1, group2, terms1, terms2, sans in self._tie_rows(connections):
            side1, side2 = self._short(terms1, terms2 or tuple((dof, 0.0) for dof, _ in terms1))
            if not own:
                ties.append(
                    {"groups1": [group1], "groups2": [group2], "sans": set(sans), "side1": side1, "side2": side2}
                )
                continue
            key = (group1 == group2, side1, side2)
            for tie in open_ties.setdefault(key, []):
                if not near[conn] & tie["connections"]:
                    break
            else:
                tie = {
                    "connections": set(),
                    "groups1": [],
                    "groups2": [],
                    "sans": set(),
                    "side1": side1,
                    "side2": side2,
                }
                open_ties[key].append(tie)
                ties.append(tie)
            tie["connections"].add(conn)
            tie["groups1"].append(group1)
            tie["groups2"].append(group2)
            tie["sans"].update(sans)
        for tie in ties:
            tie["sans"] = tuple(sorted(tie["sans"]))
            tie.pop("connections", None)
        return ties

    def calculateConstraints(self, rel):
        gr1 = rel["groupName1"]
        gr2 = rel["groupName2"]
        if not rel["appliedCondition"]:
            rel["appliedCondition"] = dict.fromkeys(DOF_NAMES, True)
        liaisons, rel["stiffnesses"] = self._conditionRows(rel["appliedCondition"], rel["orientation"])
        liaisons["groupNames"] = (gr1, gr1, gr1, gr2, gr2, gr2)
        liaisons["coeffs"] = [axis + tuple(-v for v in axis) for axis in liaisons["axes"]]
        liaisons["dofs"] = [_dofs(name) * 2 for name in liaisons["names"]]
        rel["liaisons"] = liaisons

    def calculateRestraints(self, conn):
        group = self.getGroupName(conn["ref_id"])
        condition = conn["appliedCondition"] or dict.fromkeys(DOF_NAMES, False)
        liaisons, conn["stiffnesses"] = self._conditionRows(condition, conn["orientation"])
        liaisons["groupNames"] = (group, group, group)
        liaisons["coeffs"] = list(liaisons["axes"])
        liaisons["dofs"] = [_dofs(name) for name in liaisons["names"]]
        conn["liaisons"] = liaisons

    def prepare(self, check_connections: bool = True):
        """Group names, relations, and the relations left out where connections meet. Returns the points where
        relations are left out (see connectivity.plan_ties).

        A connection whose nodes have directions that no relation, restraint or spring reaches makes the model
        singular. Those directions reach nothing, so they are restrained on the connection's nodes, which changes
        no result, and named in a warning. A relationship joining a member to a connection its topology does not
        reach (connectivity.relation_gaps) raises FreeConnectionsError, naming it; with check_connections False it
        is logged as a warning and the model is written as it is."""
        data = self.data
        members = data["members"]
        connections = data["connections"]
        partial = partial_line_relations(data)
        # --> Delete this reference data and repopulate it with the objects
        # while going through members
        for conn in connections:
            conn["related_members"] = []
            conn["groupName"] = self.getGroupName(conn["ref_id"])
            self.calculateRestraints(conn)
        by_ref_id = {}
        for conn in connections:
            by_ref_id.setdefault(conn["ref_id"], conn)
        for el in members:
            for rel in el["connections"]:
                conn = by_ref_id[rel["related_connection"]]
                rel["conn_string"] = None
                if conn["geometry_type"] == "Vertex":
                    rel["conn_string"] = "_0DC_"
                    rel["springGroupName"] = (
                        self.getGroupName(rel["relating_member"])
                        + "_1DS_"
                        + self.getGroupName(rel["related_connection"])
                    )
                if conn["geometry_type"] == "Edge":
                    rel["conn_string"] = "_1DC_"
                    # Zero-length segments between the member and the connection, written by the Salome script.
                    rel["springGroupName"] = (
                        self.getGroupName(rel["relating_member"]) + "_1DS_" + self.getGroupName(conn["ref_id"])
                        if has_springs(rel["appliedCondition"])
                        else None
                    )
                if conn["geometry_type"] == "Face":
                    rel["conn_string"] = "_2DC_"
                    rel["springGroupName"] = None

                rel["groupName1"] = (
                    self.getGroupName(rel["relating_member"])
                    + rel["conn_string"]
                    + self.getGroupName(rel["related_connection"])
                )
                if rel["eccentricity"]:
                    rel["groupName2"] = (
                        self.getGroupName(rel["related_connection"])
                        + "_0DC_"
                        + self.getGroupName(rel["relating_member"])
                    )
                    rel["index"] = len(conn["related_members"]) + 1
                    rel["unifiedGroupName"] = self.getGroupName(rel["related_connection"]) + "_0DC_%g" % rel["index"]
                else:
                    rel["groupName2"] = self.getGroupName(rel["related_connection"])
                    if rel["relating_member"] in partial.get(conn["ref_id"], ()):
                        # The line's nodes where the member meets it, grouped by the Salome script.
                        rel["groupName2"] += "_1DC_" + self.getGroupName(rel["relating_member"])
                self.calculateConstraints(rel)
                if conn["geometry_type"] == "Face":
                    self._face_rows(conn, rel)
                conn["related_members"].append(rel)
        # End <--
        sprung = [
            conn
            for conn in connections
            if conn["geometry_type"] == "Face"
            and (
                any(k > 0 for k in conn["stiffnesses"])
                or any(has_springs(rel["appliedCondition"]) for rel in conn["related_members"])
            )
        ]
        if sprung:
            logger.warning(
                "\n".join(
                    [
                        f"ifc2ca does not write the springs of surface connections yet. The members of {len(sprung)} "
                        "surface connection(s) are held only in the directions that both the connection's condition "
                        "and the relationship's hold rigidly:",
                        *(f"{conn['ref_id'].replace('|', ' #')} '{conn.get('Name') or ''}'" for conn in sprung),
                    ]
                )
            )
        find_free_directions(
            data,
            lambda rel: (
                (rel["geometry_type"] == "Edge" and bool(rel["springGroupName"]))
                or (includeZeroLength1DSprings and rel["geometry_type"] == "Vertex")
            ),
        )
        held = free_connections_report(data)
        if held:
            logger.warning(
                "\n".join(
                    [
                        f"The model leaves directions of {len(held)} connection(s) that no member, restraint or "
                        "spring reaches, which Code_Aster cannot solve. ifc2ca restrains them, which changes no "
                        "result. Restrain them in the model instead: make one of the connection's relationships "
                        "rigid in them, restrain the connection, or give them a spring:",
                        *held,
                    ]
                )
            )
        for conn in connections:
            self._restrain(conn, conn["free_directions"])
            conn["alone"] = self._alone_rows(conn) if conn["ref_id"] in partial else []
        tie_points = plan_ties(data)
        gaps = gaps_report(data)
        if gaps:
            message = "\n".join(
                [f"{len(gaps)} relationship(s) join a member to a connection it does not reach:", *gaps]
            )
            if check_connections:
                raise FreeConnectionsError(message)
            logger.warning(message)
        return tie_points

    @staticmethod
    def _face_rows(conn, rel):
        """Replace a relationship's rows to a surface connection by rows holding the member's nodes inside it to the
        ground, along the directions both the connection's condition and the relationship's hold rigidly
        (connectivity.held_on_face). A surface condition holds no rotation."""
        group = rel["groupName1"]
        held = [] if rel["eccentricity"] else held_on_face(conn["liaisons"]["axes"], rel["liaisons"]["axes"])
        rel["liaisons"] = {
            "names": list(("dx", "dy", "dz")[: len(held)]),
            "axes": [tuple(axis) for axis in held],
            "sans": [[] for _ in held],
            "keep": [True for _ in held],
            "empty": [False for _ in held],
            "groupNames": (group, group, group),
            "coeffs": [tuple(axis) for axis in held],
            "dofs": [("DX", "DY", "DZ") for _ in held],
        }

    def _alone_rows(self, conn):
        """The LIAISON_GROUP occurrences holding a line's nodes that no member meets, grouped by the Salome script
        where the mesh has such nodes, in the directions the line's own rows and springs leave free: tied to
        nothing else, they would leave the model singular. They carry nothing, so this changes no result."""
        reached = {"T": [], "R": []}
        liaisons = conn["liaisons"]
        for name, axis in zip(liaisons["names"], liaisons["axes"]):
            reached[_kind(name)].append(axis)
        for i, stiffness in enumerate(conn["stiffnesses"]):
            if stiffness > 0:
                reached[_kind(DOF_NAMES[i])].append(conn["orientation"][i % 3])
        group = (conn["groupName"] + "_OFF",)
        ties = []
        for kind, dofs in (("T", ("DX", "DY", "DZ")), ("R", ("DRX", "DRY", "DRZ"))):
            for direction in _complement(reached[kind]):
                side1, side2 = self._short(tuple(zip(dofs, direction)), tuple((dof, 0.0) for dof in dofs))
                ties.append(
                    {
                        "GROUP_NO_1": group,
                        "GROUP_NO_2": group,
                        "DDL_1": tuple(dof for dof, _ in side1),
                        "DDL_2": tuple(dof for dof, _ in side2),
                        "COEF_MULT_1": tuple(float(c) for _, c in side1),
                        "COEF_MULT_2": tuple(float(c) for _, c in side2),
                        "COEF_IMPO": 0.0,
                    }
                )
        return ties

    @staticmethod
    def _restrain(conn, directions):
        """Add rows to a connection's own restraint holding its nodes along each (degrees of freedom, direction)."""
        liaisons = conn["liaisons"]
        for dofs, direction in directions:
            name = "dx" if tuple(dofs) == ("DX", "DY", "DZ") else "drx"
            liaisons["names"].append(name)
            liaisons["axes"].append(tuple(direction))
            liaisons["sans"].append([])
            liaisons["keep"].append(True)
            liaisons["coeffs"].append(tuple(direction))
            liaisons["dofs"].append(_dofs(name))

    def create_comm(self, path, cases, mesh_path=None, check_connections: bool = True):
        """Write the command file. The mesh (a MED file) is read when curve connections carry springs, for the
        length each node stands for. check_connections: see prepare."""
        self.comm_path = Path(path)
        self.cases = cases

        data = self.data
        members = data["members"]
        connections = data["connections"]
        tie_points = self.prepare(check_connections)
        edge_springs = [
            rel["springGroupName"]
            for conn in connections
            if conn["geometry_type"] == "Edge"
            for rel in conn["related_members"]
            if rel["springGroupName"]
        ]
        needs_mesh = edge_springs or any(
            conn["geometry_type"] == "Edge" and any(k > 0 for k in conn["stiffnesses"]) for conn in connections
        )
        edges = [conn for conn in connections if conn["geometry_type"] == "Edge"]
        stretches = line_stretches(data)
        left_out_at_ends = any(
            any(liaisons["sans"])
            for conn in edges
            for liaisons in [conn["liaisons"]] + [rel["liaisons"] for rel in conn["related_members"]]
        )
        reads_mesh = needs_mesh or left_out_at_ends or stretches
        mesh = meshlane.read(mesh_path, "med") if mesh_path and reads_mesh else None
        if mesh is not None:
            plan_line_ties(data, stretches, mesh.point_sets)
        spring_groups = plan_springs(data, mesh if needs_mesh else None)
        tolerance = model_tolerance(data)
        self._mark_empty_edge_rows(edges, mesh, tie_points, tolerance)
        surface = self._surface_plan(connections, tolerance)

        materials = data["db"]["materials"]
        for _, material in materials.items():
            material["groupNames"] = tuple([self.getGroupName(rel) for rel in material["related_members"]])

        profiles = data["db"]["profiles"]
        for _, profile in profiles.items():
            profile["groupNames"] = tuple([self.getGroupName(rel) for rel in profile["related_members"]])

        edgeGroupNames = tuple([self.getGroupName(el["ref_id"]) for el in members if el["geometry_type"] == "Edge"])
        faceGroupNames = tuple([self.getGroupName(el["ref_id"]) for el in members if el["geometry_type"] == "Face"])
        point0DGroupNames = tuple(
            [self.getGroupName(el["ref_id"]) + "_0D" for el in connections if el["geometry_type"] == "Vertex"]
        )
        if includeZeroLength1DSprings:
            spring1DGroupNames = tuple(
                flatten(
                    [[rel["springGroupName"] for rel in el["connections"] if rel["springGroupName"]] for el in members]
                )
            )
        point1DGroupNames = tuple(
            [self.getGroupName(el["ref_id"]) + "_0D" for el in connections if el["geometry_type"] == "Edge"]
        )

        rigidLinkGroupNames = []
        for conn in connections:
            conn["unifiedGroupNames"] = [
                rel["unifiedGroupName"] for rel in conn["related_members"] if rel["eccentricity"]
            ]
            # if not conn['appliedCondition'] and len(conn['unifiedGroupNames']) == 1:
            #     conn['appliedCondition'] = {
            #         'dx': True,
            #         'dy': True,
            #         'dz': True
            #     }
            if len(conn["unifiedGroupNames"]):
                conn["unifiedGroupNames"].insert(0, self.getGroupName(conn["ref_id"]))
                conn["unifiedGroupNames"] = tuple(conn["unifiedGroupNames"])
            rigidLinkGroupNames.extend(
                [
                    self.getGroupName(rel["relating_member"]) + "_1DR_" + self.getGroupName(conn["ref_id"])
                    for rel in conn["related_members"]
                    if rel["eccentricity"]
                ]
            )
        rigidLinkGroupNames = tuple(rigidLinkGroupNames)

        # Start of Writng Command File# Define file to write command file for code_aster
        with self.comm_path.open("w") as f:
            start_process = self.env.get_template("codeaster/start_process.jinja")
            f.write(start_process.render())

            read_mesh = self.env.get_template("codeaster/read_mesh.jinja")
            # Code_Aster takes a mesh at one z as plane, and its points as (x, y): asked only when points are written.
            writes_points = tie_points or any("coordinates" in group for group in spring_groups)
            flat = bool(writes_points) and is_flat(data, mesh_path)
            f.write(
                read_mesh.render(
                    tie_points=tie_points,
                    surface=surface,
                    alone=[tie for conn in connections for tie in conn["alone"]],
                    spring_groups=spring_groups,
                    tolerance=tolerance,
                    xyz=lambda c: tuple(c[:2]) if flat else tuple(c),
                )
            )

            define_model = self.env.get_template("codeaster/define_model.jinja")
            f.write(
                define_model.render(
                    faceGroupNames=faceGroupNames,
                    edgeGroupNames=edgeGroupNames,
                    point0DGroupNames=point0DGroupNames,
                    point0DGroupNamesPlus=point0DGroupNames
                    + (spring1DGroupNames if includeZeroLength1DSprings else tuple()),
                    point1DGroupNames=point1DGroupNames + tuple(edge_springs),
                    rigidLinkGroupNames=rigidLinkGroupNames,
                )
            )

            define_materials = self.env.get_template("codeaster/define_materials.jinja")
            f.write(
                define_materials.render(
                    enumerate=enumerate,
                    materials=materials,
                    rigidLinkGroupNames=rigidLinkGroupNames,
                )
            )

            define_elements = self.env.get_template("codeaster/define_elements.jinja")
            f.write(
                define_elements.render(
                    len=len,
                    tuple=tuple,
                    getGroupName=self.getGroupName,
                    includeZeroLength1DSprings=includeZeroLength1DSprings,
                    profiles=profiles,
                    rigidLinkGroupNames=rigidLinkGroupNames,
                    beamElements=[el for el in members if el["geometry_type"] == "Edge"],
                    shellElements=[el for el in members if el["geometry_type"] == "Face"],
                    vertexConnections=[conn for conn in connections if conn["geometry_type"] == "Vertex"],
                    edgeConnections=[conn for conn in connections if conn["geometry_type"] == "Edge"],
                    # faceConnections=[conn for conn in connections if conn["geometry_type"] == "Face"],
                )
            )

            define_connections = self.env.get_template("codeaster/define_connections.jinja")
            f.write(
                define_connections.render(
                    len=len,
                    range=range,
                    tuple=tuple,
                    rigidLinkGroupNames=rigidLinkGroupNames,
                    ties=self._ties(connections, tolerance),
                    surface=surface,
                    alone=[tie for conn in connections for tie in conn["alone"]],
                    unifiedConnections=[conn for conn in connections if len(conn["unifiedGroupNames"]) > 1],
                )
            )

            for case_instant in self.cases:
                if case_instant == "LC":
                    define_loads = self.env.get_template("codeaster/define_loads.jinja")
                    f.write(
                        define_loads.render(
                            tuple=tuple,
                            analysis_time=f"analysis_time_{case_instant}",
                            load=f"load_{case_instant}",
                            load_key=f"loads{case_instant}",
                            start=1.0,
                            end=float(len(self.data["load_cases"])),
                            steps=len(self.data["load_cases"]) - 1,
                            getGroupName=self.getGroupName,
                            time=tuple([float(t) for t in (range(1, len(self.data["load_cases"]) + 1))]),
                            vertexLoadElements=[
                                item
                                for item in connections
                                if item["geometry_type"] == "Vertex" and item["loads"] is not None
                            ],
                            edgeLoadElements=[
                                item
                                for item in members + connections
                                if item["geometry_type"] == "Edge" and item["loads"] is not None
                            ],
                            faceLoadElements=[
                                item
                                for item in members + connections
                                if item["geometry_type"] == "Face" and item["loads"] is not None
                            ],
                        )
                    )

                elif case_instant == "COMB":
                    define_loads = self.env.get_template("codeaster/define_loads.jinja")
                    f.write(
                        define_loads.render(
                            tuple=tuple,
                            analysis_time=f"analysis_time_{case_instant}",
                            load=f"load_{case_instant}",
                            load_key=f"loads{case_instant}",
                            start=1.0,
                            end=float(len(self.data["load_combinations"])),
                            steps=len(self.data["load_combinations"]) - 1,
                            getGroupName=self.getGroupName,
                            time=tuple([float(t) for t in (range(1, len(self.data["load_combinations"]) + 1))]),
                            vertexLoadElements=[
                                item
                                for item in connections
                                if item["geometry_type"] == "Vertex" and item["loads"] is not None
                            ],
                            edgeLoadElements=[
                                item
                                for item in members + connections
                                if item["geometry_type"] == "Edge" and item["loads"] is not None
                            ],
                            faceLoadElements=[
                                item
                                for item in members + connections
                                if item["geometry_type"] == "Face" and item["loads"] is not None
                            ],
                        )
                    )

            for case_instant in self.cases:
                run_analysis = self.env.get_template("codeaster/run_analysis.jinja")
                if case_instant == "LC":
                    f.write(
                        run_analysis.render(
                            analysis_time="analysis_time_LC",
                            load=f"load_{case_instant}",
                            res_Bld=f"res_Bld_{case_instant}",
                        )
                    )
                elif case_instant == "COMB":
                    f.write(
                        run_analysis.render(
                            analysis_time="analysis_time_COMB",
                            load=f"load_{case_instant}",
                            res_Bld=f"res_Bld_{case_instant}",
                        )
                    )

            for case_instant in self.cases:
                export_results = self.env.get_template("codeaster/export_results.jinja")
                if case_instant == "LC":
                    f.write(
                        export_results.render(
                            unit_number=80,
                            res_Bld=f"res_Bld_{case_instant}",
                        )
                    )
                elif case_instant == "COMB":
                    f.write(
                        export_results.render(
                            unit_number=81,
                            res_Bld=f"res_Bld_{case_instant}",
                        )
                    )

            finish_process = self.env.get_template("codeaster/finish_process.jinja")
            f.write(finish_process.render())
