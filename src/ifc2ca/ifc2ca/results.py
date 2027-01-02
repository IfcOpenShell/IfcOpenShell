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

"""Results of a Code_Aster run read from its MED file, as rows for CSV or JSON.

Each row is a dict. Displacements and internal forces have one row per member, case and mesh node of the
member; reactions have one row per case and support point. The internal forces at a node are the mean over the
member's own elements that meet there, with a row for each side of the node where a connection may make them jump
(internal_forces.member_sides). The elements of the surface members have one row each, the same in every case.
Values are as Code_Aster wrote them, in SI units, with every digit; Ifc2CA.read_results gives them in the IFC file's
units (units.Units.row), and the command line writes them to CSV or JSON with nine significant digits
(ca2ifc.written).

A support's reaction at a point is the sum of the constraint forces (REAC_NODA) over every mesh node at that
point, where the ties between a connection's node and the members' nodes cancel and the restraints to the ground
remain, less the force of the springs to the ground at the supports' own connection nodes: a sprung support reacts
through its spring. That force is the internal force (FORC_NODA) of those nodes. Where a relationship joins the support
to a member by springs, the internal force holds theirs as well, which is no part of the reaction, and the force of the
springs to the ground is their stiffness times the displacement of the node. Points shared by two supports, such as a
corner, are one row naming both. A support joined to a member with an eccentricity also adds the nodes at the member's
end of the rigid link, moved to the support point, so that the link's ties cancel as the ones at the point do.
"""

from __future__ import annotations

import meshlane
import numpy as np

from . import internal_forces
from .ca2ifc import _tagged_cells, field_labels, get_item_data, get_item_displacements, getGroupName
from .connectivity import has_springs, spring_stiffnesses
from .runtime import _node_lengths

FIELDS = ("Displacements", "InternalForces", "Reactions", "SolutionEquilibrium", "LoadConversion", "SurfaceElements")
# A residual or a difference above this fraction of the load is reported as a warning after a run.
EQUILIBRIUM_TOLERANCE = 1e-6
REACTIONS = ("FX", "FY", "FZ", "MX", "MY", "MZ")


def _cases(data: dict, scope: str) -> list[dict]:
    return data["load_cases"] if scope == "LC" else data["load_combinations"]


def member_rows(result, data: dict, scope: str, field: str, forces=None) -> list[dict]:
    """Displacements or internal forces of every member, per case and node of the member; for the internal forces,
    forces are those of the run's elements (internal_forces.element_forces)."""
    cases = _cases(data, scope)
    rows = []
    for member in data["members"]:
        group = getGroupName(member["ref_id"])
        info = get_item_data(result, group, member)
        edge = member["geometry_type"] == "Edge"
        place = {int(node): i for i, node in enumerate(info["points"])}
        if field == "InternalForces":
            nodes, by_case = internal_forces.member_forces(result, forces, group, member)
        else:
            labels = field_labels(result, "MODEL_DISP", len(cases))
            nodes, by_case = list(place), [get_item_displacements(result, k, group, member) for k in labels]
        for case, values in zip(cases, by_case, strict=True):
            for i, node in enumerate(nodes):
                coords, local = info["coords"][place[node]], info["local_coords"][place[node]]
                row = {
                    "result": field,
                    "case": case["Name"],
                    "item": member["Name"],
                    "global_id": member.get("GlobalId"),
                    "node": node,
                    "x": coords[0],
                    "y": coords[1],
                    "z": coords[2],
                }
                row.update({"s": local[0]} if edge else {"u": local[0], "v": local[1]})
                row.update({name: column[i] for name, column in values.items()})
                rows.append(row)
    return rows


def surface_element_rows(result, data: dict) -> list[dict]:
    """The elements of every surface member, a row each: its nodes in order round it, and for each of them the row,
    from 0, of the member's internal forces in a case that holds the forces on the element's side of the node."""
    rows = []
    for member in data["members"]:
        if member["geometry_type"] != "Face":
            continue
        group = getGroupName(member["ref_id"])
        sides = internal_forces.member_sides(result, group, member)
        row_of = {place: row for row, (_, side) in enumerate(sides) for place in side}
        for cell_type, cell, nodes in internal_forces.member_cells(result, group, member):
            rows.append(
                {
                    "result": "SurfaceElements",
                    "item": member["Name"],
                    "global_id": member.get("GlobalId"),
                    "nodes": nodes,
                    "rows": [row_of[cell_type, cell, corner] for corner in range(len(nodes))],
                }
            )
    return rows


def support_points(result, data: dict, tolerance: float) -> list[dict]:
    """The points where supports are, each with the supports there, all mesh nodes at the point, the supports' own
    connection nodes there, and the far ends of the supports' eccentric links: the nodes at each end and its offset
    from the point. The own nodes of a support joined to a member by springs are left out, and its springs to the ground
    given instead, each a node and its stiffness (_ground_springs). A surface support's points are the nodes of its
    members inside it."""
    points = np.asarray(result.points, dtype=float)
    links, inside, sprung = _relation_groups(data)
    # Every node, and every support point found, in cells of the tolerance's size: a surface support has a point
    # at each node of its members inside it.
    cells, found_cells = {}, {}
    for i, cell in enumerate(map(tuple, np.floor(points / tolerance).astype(int))):
        cells.setdefault(cell, []).append(i)

    found = []
    for conn in data["connections"]:
        if not conn.get("appliedCondition"):
            continue
        # A surface support holds the nodes of its members inside it, as its own nodes are not tied to them.
        face = conn["geometry_type"] == "Face"
        groups = inside.get(conn["ref_id"], []) if face else [getGroupName(conn["ref_id"])]
        springs = _ground_springs(result, points, conn) if conn["ref_id"] in sprung and not face else None
        for group in groups:
            if group not in result.point_sets:
                raise ValueError(f"The result file has no node group {group} for {conn['ref_id']}")
        for node in [n for group in groups for n in np.asarray(result.point_sets[group]).tolist()]:
            point = _point_at(points, node, cells, found_cells, found, tolerance)
            if conn not in point["supports"]:
                point["supports"].append(conn)
                point["link_ends"] += _link_ends(result, points, conn, links.get(conn["ref_id"], []), node, tolerance)
            # Two supports meeting at a point can share a node; its spring counts once. A surface support's nodes
            # are its members', whose forces are not the support's.
            if springs is None:
                if not face and node not in point["support_nodes"]:
                    point["support_nodes"].append(node)
            elif node in springs:
                point["springs"].append((node, springs[node]))
    return found


def _ground_springs(result, points: np.ndarray, conn: dict) -> dict[int, np.ndarray]:
    """The springs of a point or curve support to the ground: for each of its nodes, the 6 by 6 stiffness in global
    axes of the spring there, which along a curve is the stiffness by length times the length of line the node stands
    for, as the command file gives it (runtime.line_spring_occurrences). Empty for a support without springs."""
    stiffnesses = spring_stiffnesses(conn["appliedCondition"])
    if not any(stiffnesses):
        return {}
    axes = np.kron(np.eye(2), np.asarray(conn["orientation"], dtype=float))
    stiffness = axes.T @ np.diag(stiffnesses) @ axes
    group = getGroupName(conn["ref_id"])
    if conn["geometry_type"] == "Vertex":
        return {int(node): stiffness for node in result.point_sets[group]}
    segments, rows = _tagged_cells(result, "line", group)
    if not rows:
        raise ValueError(f"The result file has no segments of {group} for {conn['ref_id']}")
    _, lengths = _node_lengths(points, segments.data, lambda _: rows, {"line": group})
    return {node: stiffness * length for node, length in lengths.items()}


def _relation_groups(data: dict) -> tuple[dict, dict, set]:
    """Per support connection, the node groups the mesh gives its relations to members: the far end of each
    eccentric link, and the nodes of each member inside it, for a surface support. And the connections joined to a
    member by springs."""
    links, inside, sprung = {}, {}, set()
    for member in data["members"]:
        for rel in member["connections"]:
            if has_springs(rel.get("appliedCondition")):
                sprung.add(rel["related_connection"])
            if rel["eccentricity"]:
                end = getGroupName(rel["related_connection"]) + "_0DC_" + getGroupName(member["ref_id"])
                links.setdefault(rel["related_connection"], []).append(end)
            else:
                group = getGroupName(member["ref_id"]) + "_2DC_" + getGroupName(rel["related_connection"])
                inside.setdefault(rel["related_connection"], []).append(group)
    return links, inside, sprung


def _near(table: dict, place: np.ndarray, tolerance: float):
    """The entries of a table by cell of the tolerance's size in the cell of the place and the 26 around it."""
    cell = np.floor(place / tolerance).astype(int)
    for offset in np.ndindex(3, 3, 3):
        yield from table.get(tuple(cell + np.array(offset) - 1), ())


def _point_at(points: np.ndarray, node: int, cells: dict, found_cells: dict, found: list, tolerance: float) -> dict:
    """The support point found within the tolerance of a node, or a new one at the node, with every mesh node
    there, added to those found."""
    place = points[node]
    point = next(
        (p for p in _near(found_cells, place, tolerance) if np.linalg.norm(p["coordinates"] - place) <= tolerance),
        None,
    )
    if point is None:
        nodes = sorted(i for i in _near(cells, place, tolerance) if np.linalg.norm(points[i] - place) <= tolerance)
        point = {"coordinates": place, "nodes": nodes}
        point.update({name: [] for name in ("supports", "support_nodes", "springs", "link_ends")})
        found.append(point)
        found_cells.setdefault(tuple(np.floor(place / tolerance).astype(int)), []).append(point)
    return point


def _link_ends(result, points: np.ndarray, conn: dict, ends: list[str], node: int, tolerance: float) -> list[dict]:
    """The far ends of a support's eccentric links, by their node groups: the nodes at each and its offset from
    the support's node."""
    link_ends = []
    for end in ends:
        if end not in result.point_sets:
            raise ValueError(f"The result file has no node group {end} for {conn['ref_id']}")
        far = points[np.asarray(result.point_sets[end])[0]]
        at = np.flatnonzero(np.linalg.norm(points - far, axis=1) <= tolerance).tolist()
        link_ends.append({"nodes": at, "offset": far - points[node]})
    return link_ends


def reaction_rows(result, data: dict, scope: str, tolerance: float) -> list[dict]:
    """The reaction of the supports at each support point, per case, in global axes: forces and moments the
    supports apply to the structure."""
    cases = _cases(data, scope)
    reactions = field_labels(result, "REACTIONS", len(cases))
    forces = field_labels(result, "NODAL_FORCES", len(cases))
    displacements = field_labels(result, "MODEL_DISP", len(cases))
    rows = []
    points = support_points(result, data, tolerance)
    for i, case in enumerate(cases):
        constraint = np.asarray(result.point_data[reactions[i]], dtype=float)
        internal = np.asarray(result.point_data[forces[i]], dtype=float)
        for point in points:
            value = constraint[point["nodes"], :6].sum(axis=0) - internal[point["support_nodes"], :6].sum(axis=0)
            for node, stiffness in point["springs"]:
                value -= stiffness @ result.point_data[displacements[i]][node, :6]
            for end in point["link_ends"]:
                force = constraint[end["nodes"], :3].sum(axis=0)
                value[:3] += force
                value[3:] += constraint[end["nodes"], 3:6].sum(axis=0) + np.cross(end["offset"], force)
            row = {
                "result": "Reactions",
                "case": case["Name"],
                "item": "; ".join(conn["Name"] or "" for conn in point["supports"]),
                "global_id": "; ".join(conn.get("GlobalId") or "" for conn in point["supports"]),
                "x": float(point["coordinates"][0]),
                "y": float(point["coordinates"][1]),
                "z": float(point["coordinates"][2]),
            }
            row.update({name: float(v) for name, v in zip(REACTIONS, value)})
            rows.append(row)
    return rows


def solution_equilibrium_rows(result, data: dict, scope: str, tolerance: float) -> list[dict]:
    """The solution equilibrium of each case: the loads Code_Aster received against the support reactions.

    One of two checks of a run; the other is the load conversion (load_conversion_rows).

    The applied loads are the sum over all nodes of the nodal forces less the constraint forces (FORC_NODA less
    REAC_NODA, which Code_Aster defines as their difference), forces and moments about the global origin. The
    reactions are those of reaction_rows. Their sum is the residual, given relative to the applied force and, for
    moments, to the applied force times the model's extent. A residual shows a restraint or spring the support
    points do not hold, or a solve out of equilibrium. Blind to a load lost before Code_Aster: it would be missing
    from both sides."""
    cases = _cases(data, scope)
    points = np.asarray(result.points, dtype=float)
    extent = _extent(points)
    labels = zip(field_labels(result, "REACTIONS", len(cases)), field_labels(result, "NODAL_FORCES", len(cases)))
    reactions = reaction_rows(result, data, scope, tolerance)
    rows = []
    for case, (reaction_label, force_label) in zip(cases, labels):
        external = np.asarray(result.point_data[force_label], dtype=float)[:, :6]
        external = external - np.asarray(result.point_data[reaction_label], dtype=float)[:, :6]
        applied = np.concatenate(
            [external[:, :3].sum(axis=0), (external[:, 3:] + np.cross(points, external[:, :3])).sum(axis=0)]
        )
        supported = np.zeros(6)
        for row in reactions:
            if row["case"] == case["Name"]:
                force = np.array([row[k] for k in REACTIONS[:3]])
                moment = np.array([row[k] for k in REACTIONS[3:]])
                supported += np.concatenate([force, moment + np.cross([row["x"], row["y"], row["z"]], force)])
        residual = applied + supported
        load = max(float(np.linalg.norm(applied[:3])), 1e-300)
        row = {"result": "SolutionEquilibrium", "case": case["Name"]}
        row.update({f"applied_{k}": float(v) for k, v in zip(REACTIONS, applied)})
        row.update({f"reaction_{k}": float(v) for k, v in zip(REACTIONS, supported)})
        row.update({f"residual_{k}": float(v) for k, v in zip(REACTIONS, residual)})
        row["relative_force"] = float(np.linalg.norm(residual[:3])) / load
        row["relative_moment"] = float(np.linalg.norm(residual[3:])) / (load * max(extent, 1e-300))
        rows.append(row)
    return rows


def _extent(points: np.ndarray) -> float:
    """The diagonal of the box around the mesh, the length that makes a moment comparable with a force."""
    return float(np.linalg.norm(points.max(axis=0) - points.min(axis=0))) if len(points) else 1.0


def load_conversion_rows(result, data: dict, scope: str, equilibrium: list[dict]) -> list[dict]:
    """The load conversion of each case: the IFC model's own load totals against the loads Code_Aster received.

    One of two checks of a run; the other is the solution equilibrium (solution_equilibrium_rows), whose rows give
    the received loads (applied_*). The IFC totals are read from the IFC apart from the conversion (see
    Ifc2CA.get_load_totals), forces and moments about the global origin. Their difference is given relative to the
    load, the larger of the IFC force and the IFC moment over the model's extent, and for moments relative to the
    load times the extent. A difference shows a load lost, added or scaled between the IFC and Code_Aster, which the
    solution equilibrium cannot see. Blind to a load the IFC states wrongly: it is on both sides. The moment the
    load-transfer panels are known to lose, as a warning names when the model is read (load_transfer.pass_loads), is in
    the difference and not in its relative value. Empty for a model parsed before the totals were recorded."""
    cases = _cases(data, scope)
    if not all("ifc_totals" in case for case in cases):
        return []
    extent = max(_extent(np.asarray(result.points, dtype=float)), 1e-300)
    received_by_case = {row["case"]: row for row in equilibrium}
    rows = []
    for case in cases:
        stated = np.asarray(case["ifc_totals"], dtype=float)
        received = np.array([received_by_case[case["Name"]][f"applied_{k}"] for k in REACTIONS])
        difference = received - stated
        unknown = difference + np.concatenate([np.zeros(3), case.get("lost_moment", np.zeros(3))])
        load = max(float(np.linalg.norm(stated[:3])), float(np.linalg.norm(stated[3:])) / extent)
        row = {"result": "LoadConversion", "case": case["Name"]}
        row.update({f"ifc_{k}": float(v) for k, v in zip(REACTIONS, stated)})
        row.update({f"received_{k}": float(v) for k, v in zip(REACTIONS, received)})
        row.update({f"difference_{k}": float(v) for k, v in zip(REACTIONS, difference)})
        if load > 0.0:
            row["relative_force"] = float(np.linalg.norm(unknown[:3])) / load
            row["relative_moment"] = float(np.linalg.norm(unknown[3:])) / (load * extent)
        else:
            # No load in the IFC: whatever Code_Aster received is all difference.
            row["relative_force"] = float("inf") if difference[:3].any() else 0.0
            row["relative_moment"] = float("inf") if difference[3:].any() else 0.0
        rows.append(row)
    return rows


def field_rows(rmed_path, data: dict, scope: str, fields, tolerance: float) -> list[dict]:
    """The rows of one case of a run for each of the fields (FIELDS), in their order, read from its MED file."""
    result = meshlane.read(rmed_path, "med")
    rows = []
    for field in fields:
        if field == "Reactions":
            rows += reaction_rows(result, data, scope, tolerance)
        elif field == "SolutionEquilibrium":
            rows += solution_equilibrium_rows(result, data, scope, tolerance)
        elif field == "LoadConversion":
            equilibrium = solution_equilibrium_rows(result, data, scope, tolerance)
            rows += load_conversion_rows(result, data, scope, equilibrium)
        elif field == "SurfaceElements":
            rows += surface_element_rows(result, data)
        else:
            named = field == "InternalForces"
            forces = internal_forces.element_forces(rmed_path, result, data, scope) if named else None
            rows += member_rows(result, data, scope, field, forces)
    return rows


def load_conversion_line(row: dict, unit: str = "") -> str:
    """The report line of a load conversion row, its forces in the given unit."""

    def vector(prefix):
        return (
            "(" + ", ".join(f"{row[f'{prefix}_{k}']:.6g}" for k in REACTIONS[:3]) + ")" + (f" {unit}" if unit else "")
        )

    return (
        f"Load conversion {row['case']}: IFC {vector('ifc')}, received {vector('received')}, difference "
        f"{row['relative_force']:.2g} of the load (moments {row['relative_moment']:.2g})"
    )


def solution_equilibrium_line(row: dict, unit: str = "") -> str:
    """The report line of an equilibrium row, its forces in the given unit."""

    def vector(prefix):
        return (
            "(" + ", ".join(f"{row[f'{prefix}_{k}']:.6g}" for k in REACTIONS[:3]) + ")" + (f" {unit}" if unit else "")
        )

    return (
        f"Solution equilibrium {row['case']}: applied {vector('applied')}, reactions {vector('reaction')}, residual "
        f"{row['relative_force']:.2g} of the load (moments {row['relative_moment']:.2g})"
    )


def totals(rows: list[dict]) -> dict[str, np.ndarray]:
    """The sum of the reaction forces of each case, by case name: FX, FY and FZ."""
    sums: dict[str, np.ndarray] = {}
    for row in rows:
        if row["result"] == "Reactions":
            sums.setdefault(row["case"], np.zeros(3))
            sums[row["case"]] += [row["FX"], row["FY"], row["FZ"]]
    return sums


def nested_rows(rows: list[dict]) -> dict:
    """The rows of Ifc2CA.read_results nested as field, then case, then item: data["InternalForces"]["LC1"][<GlobalId>]
    holds the item's name under "item", and each other column once, as the list of its values in the order of the
    rows, which for a member is the order of its nodes. A check, which has no item, is field, then case, then its
    values: data["SolutionEquilibrium"]["LC1"]["relative_force"]. The surface elements, which have no case, are
    field, then item: data["SurfaceElements"][<GlobalId>]["nodes"] and ["rows"], whose numbers are places in the item's
    lists of internal forces. Every value of every row is kept. Rows this cannot keep apart raise ValueError: an item
    with no GlobalId, two names under one GlobalId, rows of one item with different columns, and two check rows of one
    case."""
    nested: dict = {}
    for row in rows:
        cases = nested.setdefault(row["result"], {})
        values = {key: value for key, value in row.items() if key not in ("result", "case", "item", "global_id")}
        if "item" not in row:
            if row["case"] in cases:
                raise ValueError(f"Two {row['result']} rows of {row['case']}")
            cases[row["case"]] = values
            continue
        key = row.get("global_id")
        if not key:
            raise ValueError(f"A {row['result']} row of {row['item']!r} in {row.get('case')} has no GlobalId")
        items = cases.setdefault(row["case"], {}) if "case" in row else cases
        item = items.get(key)
        if item is None:
            items[key] = item = {"item": row["item"], **{column: [] for column in values}}
        elif item["item"] != row["item"] or set(item) - {"item"} != set(values):
            raise ValueError(f"The {row['result']} rows of {key} in {row.get('case')} differ in their item or columns")
        for column, value in values.items():
            item[column].append(value)
    return nested
