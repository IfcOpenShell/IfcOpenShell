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
import logging
from pathlib import Path

import numpy as np
from jinja2 import Environment, FileSystemLoader

from . import runtime
from .connectivity import (
    DOF_NAMES,
    _dofs,
    _kind,
    check_gaps,
    find_free_directions,
    free_connections_report,
    has_springs,
    held_on_face,
    line_stretches,
    model_tolerance,
    partial_line_relations,
    plan_line_ties,
    plan_springs,
    plan_ties,
    spring_stiffnesses,
)
from .load_transfer import loads_along
from .member_data import shear_factor, shell_law, with_torsion_factor

logger = logging.getLogger(__name__)

# The cases a command file runs, by label: the data's list of them, and the unit their results are written to.
CASES = {"LC": ("load_cases", 80), "COMB": ("load_combinations", 81)}


def _of_kind(items, kind):
    """The items whose topology is of the kind: Vertex, Edge or Face."""
    return [item for item in items if item["geometry_type"] == kind]


def _loaded(items, kind):
    """The items whose topology is of the kind and that carry loads."""
    return [item for item in items if item["geometry_type"] == kind and item["loads"] is not None]


def _box(conn, grow=0.0):
    """The lowest and the highest corner of the box of a connection's topology, grown by `grow` along each axis."""
    points = np.array(conn["geometry"], dtype=float).reshape(-1, 3)
    return points.min(axis=0) - grow, points.max(axis=0) + grow


def _meets_any(conn, boxes):
    """Whether the box of a connection's topology meets one of the boxes, each (lowest corner, highest corner)."""
    low, high = _box(conn)
    return any(np.all(low <= top) and np.all(bottom <= high) for bottom, top in boxes)


def _holder_link(liaisons, to, point):
    """The translation rows written of the liaisons, as runtime.plan_surface_ties takes a holder's links, from a node
    to `to` (None: the ground): at a point, the rows kept there; along a line, each row with the groups it is left
    out on. A line's row that its mesh leaves without a node holds none of the nodes the plan meets, as all of them
    are left out of it."""
    rows = [i for i, name in enumerate(liaisons["names"]) if _kind(name) == "T" and (liaisons["keep"][i] or not point)]
    return {
        "to": to,
        "axes": [tuple(float(v) for v in liaisons["axes"][i]) for i in rows],
        "sans": [[] if point else list(liaisons["sans"][i]) for i in rows],
    }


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

        A row is tied when its value is True, and sprung when it is a stiffness. Each row records its
        name, so that a relation found redundant at a point can be left out there (see connectivity.py)."""
        rows = {"names": [], "axes": [], "sans": [], "keep": []}
        for i, name in enumerate(DOF_NAMES):
            value = condition.get(name)
            if isinstance(value, bool) and value:
                rows["names"].append(name)
                rows["axes"].append(tuple(orientation[i % 3]))
                rows["sans"].append([])
                rows["keep"].append(True)
        return rows, spring_stiffnesses(condition)

    @classmethod
    def _tie_rows(cls, connections):
        """Every tie row that is written, as one equation over node pairs, c1 . D(node 1) + c2 . D(node 2) = 0:
        (connection's group, own, group 1, group 2, terms 1, terms 2, groups left out), each side a tuple of
        (degree of freedom, coefficient). A connection's own rows (its support) tie its nodes alone, so side 2
        is empty. A relation's rows tie the member's nodes to the connection's; `own` is False for an eccentric
        relation, whose member nodes are not at the connection. The command file plans the rows of surface
        supports itself (_surface_plan), and leaves out, on its mesh, the rows of lines that hold no node
        (runtime.line_tie_occurrences)."""
        rows = []
        for conn in connections:
            if conn["geometry_type"] not in ("Vertex", "Edge"):
                continue
            point = conn["geometry_type"] == "Vertex"
            group = conn["liaisons"]["groupNames"][0]
            for terms, sans in cls._written_rows(conn["liaisons"], point):
                rows.append((conn["groupName"], True, group, group, terms, (), sans))
            for rel in conn["related_members"]:
                own = not rel["eccentricity"]
                group1, group2 = rel["liaisons"]["groupNames"][0], rel["liaisons"]["groupNames"][3]
                for terms, sans in cls._written_rows(rel["liaisons"], point):
                    rows.append((conn["groupName"], own, group1, group2, terms[:3], terms[3:], sans))
        return rows

    @staticmethod
    def _written_rows(liaisons, point):
        """(terms, groups left out) of each row of the liaisons that is written, each term a (degree of freedom,
        coefficient): at a point, the rows kept there (connectivity.plan_ties); along a line, every row, with the
        groups it is left out at."""
        return [
            (tuple(zip(liaisons["dofs"][i], liaisons["coeffs"][i])), () if point else tuple(liaisons["sans"][i]))
            for i in range(len(liaisons["coeffs"]))
            if not point or liaisons["keep"][i]
        ]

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
    def _equation(side1, side2):
        """The keywords of an equation in LIAISON_GROUP, from its sides in short form (_short): DDL_1 and
        COEF_MULT_1, the degrees of freedom and coefficients of side 1, and DDL_2 and COEF_MULT_2, those of side 2."""
        return {
            "DDL_1": tuple(dof for dof, _ in side1),
            "DDL_2": tuple(dof for dof, _ in side2),
            "COEF_MULT_1": tuple(float(c) for _, c in side1),
            "COEF_MULT_2": tuple(float(c) for _, c in side2),
        }

    @staticmethod
    def _near_connections(connections, tolerance):
        """For each connection's group, the groups of the connections whose boxes, grown by the tolerance, meet
        its own (itself included)."""
        names, lows, highs = [], [], []
        for conn in connections:
            if conn["geometry_type"] in ("Vertex", "Edge"):
                low, high = _box(conn, tolerance)
                names.append(conn["groupName"])
                lows.append(low)
                highs.append(high)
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
        (runtime.plan_surface_ties): {"holders": the translation rows written near the supports that may hold the
        same nodes, "supports": the supports' rows}. None without rows of surface supports."""
        supports = self._surface_supports(connections)
        if not supports:
            return None
        boxes = [_box(conn, tolerance) for conn in _of_kind(connections, "Face")]
        return {"holders": self._surface_holders(connections, boxes), "supports": supports}

    def _surface_supports(self, connections):
        """The rows of each relationship to a surface connection, as runtime.plan_surface_ties takes the supports:
        {"node": the member, "group": its nodes inside the connection, "rows": [{"axis", "DDL_1", "DDL_2",
        "COEF_MULT_1", "COEF_MULT_2"}]}, each row holding the nodes to the ground along its axis. A relationship
        without rows is left out."""
        supports = []
        for conn in _of_kind(connections, "Face"):
            for rel in conn["related_members"]:
                liaisons = rel["liaisons"]
                rows = [self._support_row(liaisons, i) for i in range(len(liaisons["names"]))]
                if rows:
                    node = ("member", rel["relating_member"])
                    supports.append({"node": node, "group": rel["groupName1"], "rows": rows})
        return supports

    def _support_row(self, liaisons, i):
        """Row i of a relationship to a surface connection, holding the member's nodes to the ground along its axis."""
        terms = tuple(zip(liaisons["dofs"][i], liaisons["coeffs"][i]))
        side1, side2 = self._short(terms, tuple((dof, 0.0) for dof, _ in terms))
        return {"axis": tuple(float(v) for v in liaisons["axes"][i]), **self._equation(side1, side2)}

    @staticmethod
    def _surface_holders(connections, boxes):
        """The translation rows written near the surface supports, whose boxes are given, as runtime.plan_surface_ties
        takes the holders: each point or curve connection's own rows to the ground, and the rows of each relation to
        it that ties the member's nodes there to the connection's."""
        holders = []
        for conn in connections:
            if conn["geometry_type"] not in ("Vertex", "Edge") or not _meets_any(conn, boxes):
                continue
            point = conn["geometry_type"] == "Vertex"
            node = ("conn", conn["ref_id"])
            links = [_holder_link(conn["liaisons"], None, point)]
            holders.append({"node": node, "group": conn["groupName"], "links": links})
            for rel in conn["related_members"]:
                if not rel["eccentricity"]:
                    member = ("member", rel["relating_member"])
                    links = [_holder_link(rel["liaisons"], node, point)]
                    holders.append({"node": member, "group": rel["groupName1"], "links": links})
        return holders

    @staticmethod
    def _runtime_source():
        """The source of runtime.py after its licence header, which the command file carries already."""
        lines = inspect.getsource(runtime).splitlines()
        return "\n".join(lines[next(i for i, line in enumerate(lines) if line.startswith('"""')) :])

    def _ties(self, connections, tolerance):
        """The LIAISON_GROUP occurrences of the tie rows, in short form (see _short). Rows of the same equation
        share an occurrence, which Code_Aster pairs node to node by position, when their connections lie
        further apart than the tolerance: each node's nearest partner is then its own. A row of an eccentric
        relation has an occurrence of its own. One occurrence holds many rows, so the Code_Aster command
        AFFE_CHAR_MECA reads a few hundred occurrences in place of tens of thousands. Each occurrence keeps its
        rows as "pairs", (group 1, group 2, groups left out), for the command file to plan those left out at some
        nodes on its mesh (runtime.line_tie_occurrences)."""
        near = self._near_connections(connections, tolerance)
        ties, open_ties = [], {}
        for conn, own, group1, group2, terms1, terms2, sans in self._tie_rows(connections):
            side1, side2 = self._short(terms1, terms2 or tuple((dof, 0.0) for dof, _ in terms1))
            # The occurrences open to a row of this equation; an eccentric relation's row opens one of its own.
            shared = open_ties.setdefault((group1 == group2, side1, side2), []) if own else []
            tie = next((tie for tie in shared if not near[conn] & tie["connections"]), None)
            if tie is None:
                tie = {"connections": set(), "groups1": [], "groups2": [], "sans": set(), "pairs": []}
                tie.update(side1=side1, side2=side2)
                shared.append(tie)
                ties.append(tie)
            tie["connections"].add(conn)
            tie["groups1"].append(group1)
            tie["groups2"].append(group2)
            tie["sans"].update(sans)
            tie["pairs"].append((group1, group2, tuple(sans)))
        for tie in ties:
            tie["sans"] = tuple(sorted(tie["sans"]))
            tie.pop("connections")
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
        no result, and named in a warning. A load along such a direction (connectivity.loaded_free_directions), a
        relationship joining a member to a connection its topology does not reach (connectivity.relation_gaps), or
        a connection lying partly off its members (connectivity.off_members_report) raises FreeConnectionsError,
        naming it; with check_connections False it is logged as a warning and the model is written as it is."""
        data = self.data
        self._name_groups(partial_line_relations(data))
        self._warn_surface_springs()
        self._restrain_free_directions()
        tie_points = plan_ties(data)
        check_gaps(data, check_connections)
        return tie_points

    def _name_groups(self, partial):
        """Name each connection's group and each relationship's groups, and give each its rows (calculateRestraints,
        calculateConstraints), a relationship to a surface connection the rows holding the member's nodes inside it to
        the ground (_face_rows). Each connection gets "related_members", the relationships to it in the members'
        order. partial: connectivity.partial_line_relations."""
        connections = self.data["connections"]
        for conn in connections:
            conn["related_members"] = []
            conn["groupName"] = self.getGroupName(conn["ref_id"])
            self.calculateRestraints(conn)
        by_ref_id = {}
        for conn in connections:
            by_ref_id.setdefault(conn["ref_id"], conn)
        for member in self.data["members"]:
            for rel in member["connections"]:
                conn = by_ref_id[rel["related_connection"]]
                self._name_relation(rel, conn, partial)
                self.calculateConstraints(rel)
                if conn["geometry_type"] == "Face":
                    self._face_rows(conn, rel)
                conn["related_members"].append(rel)

    def _name_relation(self, rel, conn, partial):
        """Name a relationship's groups: groupName1, the member's nodes at the connection; groupName2, the nodes
        they are tied to, the connection's, the line's where the member meets part of it, or those at the far end of
        an eccentric relation's rigid arm; and springGroupName, the segments its springs are written on, or None."""
        member, connection = self.getGroupName(rel["relating_member"]), self.getGroupName(rel["related_connection"])
        kind = conn["geometry_type"]
        rel["conn_string"] = {"Vertex": "_0DC_", "Edge": "_1DC_", "Face": "_2DC_"}.get(kind)
        # Zero-length segments between the member and the connection, written by the Salome script.
        sprung = kind in ("Vertex", "Edge") and has_springs(rel["appliedCondition"])
        rel["springGroupName"] = member + "_1DS_" + connection if sprung else None
        rel["groupName1"] = member + rel["conn_string"] + connection
        if rel["eccentricity"]:
            rel["groupName2"] = connection + "_0DC_" + member
            rel["index"] = len(conn["related_members"]) + 1
            rel["unifiedGroupName"] = connection + "_0DC_%g" % rel["index"]
        else:
            rel["groupName2"] = connection
            if rel["relating_member"] in partial.get(conn["ref_id"], ()):
                # The line's nodes where the member meets it, grouped by the Salome script.
                rel["groupName2"] += "_1DC_" + member

    def _warn_surface_springs(self):
        """Warn of the surface connections with springs, to the ground or in a relationship: their springs are not
        written yet, and their members are held only along the directions both conditions hold rigidly."""
        sprung = [
            conn
            for conn in _of_kind(self.data["connections"], "Face")
            if any(conn["stiffnesses"]) or any(has_springs(rel["appliedCondition"]) for rel in conn["related_members"])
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

    def _restrain_free_directions(self):
        """Restrain the directions of the connections' nodes that no relation, restraint or spring reaches
        (connectivity.find_free_directions), naming them in a warning. A relationship's springs are written at a
        point connection and along a curve connection."""
        data = self.data
        find_free_directions(data, lambda rel: bool(rel["springGroupName"]))
        held = free_connections_report(data)
        if held:
            logger.warning(
                "\n".join(
                    [
                        f"The model leaves directions of {len(held)} connection(s) that no member, restraint or "
                        "spring reaches, which Code_Aster cannot solve. ifc2ca restrains them, which changes no "
                        "result while no load acts along them. Restrain them in the model instead: make one of "
                        "the connection's relationships rigid in them, restrain the connection, or give them a "
                        "spring:",
                        *held,
                    ]
                )
            )
        for conn in data["connections"]:
            self._restrain(conn, conn["free_directions"])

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
            "groupNames": (group, group, group),
            "coeffs": [tuple(axis) for axis in held],
            "dofs": [("DX", "DY", "DZ") for _ in held],
        }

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

    def create_comm(self, path, cases, check_connections: bool = True):
        """Write the command file. It reads no mesh, so that it runs on any mesh of the model: what depends on the
        mesh, the length each node of a line with springs stands for, what each takes of the loads along the line, the
        rows left out at nodes that other rows hold, and whether a point has two coordinates or three, the command file
        works out on the mesh Code_Aster reads (runtime.py). cases: the cases it runs in turn, LC for the load cases and
        COMB for the load combinations. check_connections: see prepare."""
        on_mesh, ties = self._mesh_plans(self.prepare(check_connections))
        rigid_links = self._rigid_links()
        cases = [case for case in cases if case in CASES]
        with Path(path).open("w") as f:
            f.write(self._render("start_process"))
            f.write(self._render("read_mesh", **on_mesh))
            f.write(self._define_model(rigid_links))
            f.write(self._define_materials(rigid_links))
            f.write(self._define_elements(rigid_links, bool(on_mesh["line_springs"])))
            f.write(self._define_connections(rigid_links, ties, on_mesh))
            line_cases = self._line_load_cases(on_mesh["line_loads"])
            if line_cases:
                f.write(self._render("define_line_loads", cases=line_cases))
            for case in cases:
                f.write(self._define_loads(case))
            for case in cases:
                f.write(self._run_analysis(case, line_cases))
            for case in cases:
                f.write(self._export_results(case))
            f.write(self._render("finish_process"))

    def _render(self, name, **arguments):
        """A block of the command file: the template codeaster/<name>.jinja rendered with the arguments."""
        return self.env.get_template(f"codeaster/{name}.jinja").render(**arguments)

    def _mesh_plans(self, tie_points):
        """The arguments of read_mesh.jinja, what the command file works out on the mesh it reads: the points where
        relations are left out (tie_points, from prepare), the springs and the loads along lines, the rows of surface
        supports and the tie rows left out at some nodes, with runtime.py's source where there is any of them. And the
        tie rows written as they are (_ties)."""
        data = self.data
        plan_line_ties(data, line_stretches(data))
        line_springs = plan_springs(data)
        tolerance = model_tolerance(data)
        surface = self._surface_plan(data["connections"], tolerance)
        # Rows left out at some nodes are planned on the mesh; the others are written as they are.
        ties = self._ties(data["connections"], tolerance)
        line_ties = [
            {"pairs": tie["pairs"], **self._equation(tie["side1"], tie["side2"])} for tie in ties if tie["sans"]
        ]
        line_loads = self._line_loads()
        planned = tie_points or surface or line_ties or line_springs or line_loads
        on_mesh = {
            "runtime": self._runtime_source() if planned else None,
            "tie_points": tie_points,
            "line_springs": line_springs,
            "line_loads": line_loads,
            "surface": surface,
            "line_ties": line_ties,
            "tolerance": tolerance,
        }
        return on_mesh, [tie for tie in ties if not tie["sans"]]

    def _materials(self):
        """The materials as the command file writes them: {"law", "values", "groupNames"}, the groups of the members each
        is assigned to. A material whose shear modulus is its own has a law for the shells of each thickness, as the
        elastic one takes the shear modulus from E and nu; its beams keep that one (_profiles)."""
        members = {member["ref_id"]: member for member in self.data["members"]}
        written = []
        for material in self.data["db"]["materials"].values():
            properties = material["properties"]
            density = {"RHO": properties.get("MassDensity") or 0.0}
            elastic = {"E": properties["YoungModulus"], "NU": properties["PoissonRatio"]}
            by_law = {}
            for ref in material["related_members"]:
                own = shear_factor(material) != 1.0 and members[ref]["geometry_type"] == "Face"
                by_law.setdefault(members[ref]["Thickness"] if own else None, []).append(self.getGroupName(ref))
            for thickness, groups in by_law.items():
                law, values = ("ELAS", elastic) if thickness is None else ("ELAS_COQUE", shell_law(material, thickness))
                written.append({"law": law, "values": values | density, "groupNames": tuple(groups)})
        return written

    def _profiles(self):
        """The profiles as the command file writes them, with "groupNames", the groups of the members each is assigned
        to. The beams of a material whose shear modulus is its own get their profile with its torsional constant times
        the modulus over the one Code_Aster takes, which enters a beam's torsion alone."""
        factors = {
            ref: shear_factor(material)
            for material in self.data["db"]["materials"].values()
            for ref in material["related_members"]
        }
        written = []
        for profile in self.data["db"]["profiles"].values():
            by_factor = {}
            for ref in profile["related_members"]:
                by_factor.setdefault(factors[ref], []).append(self.getGroupName(ref))
            for factor, groups in by_factor.items():
                section = profile if factor == 1.0 else with_torsion_factor(profile, factor)
                written.append({**section, "groupNames": tuple(groups)})
        return written

    def _rigid_links(self):
        """The groups of the eccentric relations' rigid arms. Each connection gets "unifiedGroupNames": its own group
        and the groups its eccentric relations unify with its node (LIAISON_UNIF), empty without eccentric
        relations."""
        links = []
        for conn in self.data["connections"]:
            eccentric = [rel for rel in conn["related_members"] if rel["eccentricity"]]
            group = self.getGroupName(conn["ref_id"])
            conn["unifiedGroupNames"] = [rel["unifiedGroupName"] for rel in eccentric]
            if eccentric:
                conn["unifiedGroupNames"] = (group, *conn["unifiedGroupNames"])
            links += [self.getGroupName(rel["relating_member"]) + "_1DR_" + group for rel in eccentric]
        return tuple(links)

    def _group_names(self, items, kind, suffix=""):
        """The groups of the items whose topology is of the kind, each name with the suffix."""
        return tuple(self.getGroupName(item["ref_id"]) + suffix for item in _of_kind(items, kind))

    def _define_model(self, rigid_links):
        """The block giving each group its elements: shells, beams, discrete elements on the point cells of the
        point and curve connections and on the segments of the relationships' springs, and beams for the rigid arms."""
        members, connections = self.data["members"], self.data["connections"]
        springs = tuple(
            rel["springGroupName"] for conn in connections for rel in conn["related_members"] if rel["springGroupName"]
        )
        return self._render(
            "define_model",
            faceGroupNames=self._group_names(members, "Face"),
            edgeGroupNames=self._group_names(members, "Edge"),
            point0DGroupNames=self._group_names(connections, "Vertex", "_0D"),
            point1DGroupNames=self._group_names(connections, "Edge", "_0D") + springs,
            rigidLinkGroupNames=rigid_links,
        )

    def _define_materials(self, rigid_links):
        """The block of the materials, each assigned to the groups of its members, and the rigid arms' material."""
        return self._render(
            "define_materials", enumerate=enumerate, materials=self._materials(), rigidLinkGroupNames=rigid_links
        )

    def _define_elements(self, rigid_links, line_springs):
        """The block of the elements' characteristics: the beams' sections and axes, the shells' thicknesses and the
        discrete elements' stiffnesses and axes. line_springs: whether the command file works out springs along
        lines on its mesh."""
        members, connections = self.data["members"], self.data["connections"]
        return self._render(
            "define_elements",
            tuple=tuple,
            getGroupName=self.getGroupName,
            profiles=self._profiles(),
            rigidLinkGroupNames=rigid_links,
            beamElements=_of_kind(members, "Edge"),
            shellElements=_of_kind(members, "Face"),
            vertexConnections=_of_kind(connections, "Vertex"),
            edgeConnections=_of_kind(connections, "Edge"),
            line_springs=line_springs,
        )

    def _define_connections(self, rigid_links, ties, on_mesh):
        """The block of the relations: the tie rows written as they are, then those worked out on the mesh, the
        nodes each eccentric relation unifies, and its rigid arm."""
        return self._render(
            "define_connections",
            tuple=tuple,
            rigidLinkGroupNames=rigid_links,
            ties=ties,
            line_ties=bool(on_mesh["line_ties"]),
            surface=on_mesh["surface"],
            unifiedConnections=[conn for conn in self.data["connections"] if len(conn["unifiedGroupNames"]) > 1],
        )

    def _line_loads(self):
        """The loads along curve connections, as runtime.line_load_occurrences takes them (load_transfer.loads_along).
        Code_Aster has no element along a connection to load, so its nodes take them."""
        count = len(self.data["load_cases"])
        lines = [(conn, loads_along(conn, count)) for conn in _of_kind(self.data["connections"], "Edge")]
        return [{"line": conn["groupName"], **line} for conn, line in lines if line["loads"]]

    @staticmethod
    def _line_load_cases(lines):
        """The load cases with loads along curve connections, by their place among the load cases, from 0."""
        loads = [load["values"] for line in lines for load in line["loads"]]
        return sorted({k for values in loads for k, value in enumerate(values) if any(value)})

    def _run_analysis(self, case, line_cases):
        """The block that solves a case's instants: the relations, the case's loads, and the loads along curve
        connections of each load case, times its factor in each combination, or at its own instant alone."""
        labels = self.data[CASES[case][0]]
        if case == "LC":
            factors = {k: [float(k == instant) for instant in range(len(labels))] for k in line_cases}
        else:
            factors = {k: [float(combination["factors"][k]) for combination in labels] for k in line_cases}
        return self._render(
            "run_analysis",
            tuple=tuple,
            analysis_time=f"analysis_time_{case}",
            load=f"load_{case}" if self._has_loads() else None,
            res_Bld=f"res_Bld_{case}",
            time=self._instants(case),
            line_factors=factors,
        )

    def _instants(self, case):
        """The instants of a case, one for each of its load cases (LC) or load combinations (COMB)."""
        return tuple(float(t) for t in range(1, len(self.data[CASES[case][0]]) + 1))

    def _has_loads(self):
        """Whether any item carries loads _define_loads writes."""
        members, connections = self.data["members"], self.data["connections"]
        kinds = (_loaded(connections, "Vertex"), _loaded(members, "Edge"), _loaded(members + connections, "Face"))
        return any(kinds)

    def _define_loads(self, case):
        """The block of a case's instants and loads, one instant for each of its load cases (LC) or load
        combinations (COMB): the loads at point connections, along curve members, and over surface members and
        connections. Those along curve connections are written apart (_line_loads)."""
        members, connections = self.data["members"], self.data["connections"]
        count = len(self.data[CASES[case][0]])
        return self._render(
            "define_loads",
            tuple=tuple,
            analysis_time=f"analysis_time_{case}",
            load=f"load_{case}",
            load_key=f"loads{case}",
            start=1.0,
            end=float(count),
            steps=count - 1,
            getGroupName=self.getGroupName,
            time=self._instants(case),
            has_loads=self._has_loads(),
            vertexLoadElements=_loaded(connections, "Vertex"),
            edgeLoadElements=_loaded(members, "Edge"),
            faceLoadElements=_loaded(members + connections, "Face"),
        )

    def _export_results(self, case):
        """The block writing a case's results to its MED file: the fields at the nodes, and the forces of each element of
        the members at its own nodes. The elements of springs and rigid arms belong to no member and are left out."""
        members = self.data["members"]
        return self._render(
            "export_results",
            unit_number=CASES[case][1],
            res_Bld=f"res_Bld_{case}",
            edgeGroupNames=self._group_names(members, "Edge"),
            faceGroupNames=self._group_names(members, "Face"),
        )
