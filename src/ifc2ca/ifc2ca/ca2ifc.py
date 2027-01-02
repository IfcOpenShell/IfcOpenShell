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

import itertools

import ifcopenshell as ios
import meshlane
import numpy as np

from .units import Units, column_unit

flatten = itertools.chain.from_iterable

# Results written to IFC, CSV and JSON keep this many significant digits: a change of 5e-10 of each value at most,
# far below the millionth of the load the run's checks allow, in shorter files. Ifc2CA.read_results returns every
# digit.
WRITTEN_DIGITS = 9


def written(value):
    """A float to WRITTEN_DIGITS significant digits; each item of a list or tuple likewise. Anything else, such as an
    integer node number or a name, as it is."""
    if isinstance(value, (list, tuple)):
        return type(value)(written(v) for v in value)
    if isinstance(value, float):
        return float(f"{value:.{WRITTEN_DIGITS}g}")
    return value


def _tagged_cells(model, cell_type: str, name: str):
    """The first block of cells of this type in the mesh, and the rows of its cells that the named group tags;
    None and no rows where the mesh has no such cells."""
    for i, cell_block in enumerate(model.cells):
        if cell_block.type == cell_type:
            cell_tags = model.cell_data["cell_tags"][i]
            rows = [i_row for i_row, tag in enumerate(cell_tags) if tag != 0 and name in model.cell_tags[tag]]
            return cell_block, rows
    return None, []


def _edge_points(model, name: str, origin: np.ndarray) -> list:
    """The nodes of the line cells of a curve member's group, from the one nearest its origin."""
    cell_block, rows = _tagged_cells(model, "line", name)
    assert cell_block is not None
    points = list(set(flatten([cell_block.data[c] for c in rows])))
    points.sort(key=lambda p: np.linalg.norm(model.points[p] - origin))
    return points


def _face_points(model, name: str) -> list:
    """The nodes of the triangle and quadrangle cells of a surface member's group, in the order of their numbers."""
    points = []
    for cell_type in ("triangle", "quad"):
        cell_block, rows = _tagged_cells(model, cell_type, name)
        if rows:
            points.extend(flatten([cell_block.data[c] for c in rows]))
    return sorted(set(points))


def get_item_data(model, name, item):
    """The mesh nodes of a member's group, with their coordinates and their places on the member: the distance
    from its origin on a curve member, x and y in its own axes on a surface member. None for any other item."""
    origin = np.array(item["origin"])
    if item["geometry_type"] == "Edge":
        points = _edge_points(model, name, origin)
        local_coords = [[float(np.linalg.norm(model.points[p] - origin))] for p in points]
    elif item["geometry_type"] == "Face":
        points = _face_points(model, name)
        local_coords = [np.array(item["orientation"]).dot(model.points[p] - origin).tolist()[:2] for p in points]
    else:
        return None
    return {
        "name": name,
        "points": points,
        "coords": [model.points[p].tolist() for p in points],
        "local_coords": local_coords,
    }


def _columns(values, points: list, names: tuple) -> dict:
    """The named components of a field at the given nodes, one list per name."""
    return {name: [float(values[p][k]) for p in points] for k, name in enumerate(names)}


def get_item_displacements(model, field_label, name, item):
    """The displacements at the nodes of a member's group (get_item_data), DX to DRZ, one list per component."""
    points = get_item_data(model, name, item)["points"]
    return _columns(model.point_data[field_label], points, ("DX", "DY", "DZ", "DRX", "DRY", "DRZ"))


def results_to_ifc(ifc_file, ifc_model, rmed_path, global_case, field_types, data):
    """Write the results of one run's file into the IFC file, in its units (units.py), as Code_Aster's results and
    the model's data are in SI. A kind of result the file assigns no unit, such as a moment per length, is written
    in the unit it is read in (units.MADE_OF), which is added to the file's units. Returns the rows written, in the
    same units."""
    if not rmed_path.exists():
        print(f"Med file with results not found for case_instant: {global_case}")
        return []

    # internal_forces imports this module, so it is imported when the function runs.
    from . import internal_forces

    units = Units(ifc_file)
    result = meshlane.read(rmed_path, "med")
    if global_case == "LC":
        model_cases = data["load_cases"]
    elif global_case == "COMB":
        model_cases = data["load_combinations"]
    else:
        assert False, global_case

    # Read before the file gets its result groups, as a run without them is refused.
    named = "InternalForces" in field_types
    forces = internal_forces.element_forces(rmed_path, result, data, global_case) if named else None
    result_cases = [_case_result_group(ifc_file, ifc_model, case) for case in model_cases]
    rows = []
    for field in field_types:
        if field == "InternalForces":
            members = data["members"]
            rows = rows + internal_forces_to_ifc(ifc_file, result, forces, model_cases, result_cases, members, units)
        elif field == "Displacements":
            rows = rows + displacements_to_ifc(ifc_file, result, model_cases, result_cases, data["members"], units)
        elif field == "Reactions":
            rows = rows + reactions_to_ifc(ifc_file, result, model_cases, result_cases, data, global_case, units)

    units.assign_written()
    return rows


def _case_result_group(ifc_file, ifc_model, case: dict) -> dict:
    """The result group of a load case or combination (case_instance), made and added to the model's results
    where the case has none, and the assignment the result groups of each kind of result are added to."""
    load_group = ifc_file.by_id(case["id"])
    if load_group.SourceOfResultGroup:
        group = load_group.SourceOfResultGroup[0]
        if group.IsGroupedBy:
            return {"case_instance": group, "assignment": group.IsGroupedBy[0]}
    else:
        group = ifc_file.create_entity(
            "IfcStructuralResultGroup",
            GlobalId=ios.guid.new(),
            Name="Results for " + case["Name"],
            TheoryType="FIRST_ORDER_THEORY",
            ResultForLoadGroup=load_group,
            IsLinear=True,
        )
        ifc_model.HasResults = (*(ifc_model.HasResults or ()), group)
    assignment = ifc_file.create_entity(
        "IfcRelAssignsToGroup", GlobalId=ios.guid.new(), RelatedObjects=[], RelatingGroup=group
    )
    return {"case_instance": group, "assignment": assignment}


def _remove_result_group(ifc_file, group) -> None:
    """Remove a result group that ifc2ca wrote (_result_group), with its reactions, their connections to the items and
    the loads that nothing else refers to. Two reactions, or two nodes of one, may share a load, where another tool has
    merged the equal entities of the file."""

    def remove(entities):
        # The newest first, as the removal of an entity takes longer the more entities came after it.
        by_id = {entity.id(): entity for entity in entities}
        for number in sorted(by_id, reverse=True):
            ifc_file.remove(by_id[number])

    assignments = group.IsGroupedBy
    items = [item for assignment in assignments for item in assignment.RelatedObjects]
    reactions = [item for item in items if item.is_a("IfcStructuralReaction")]
    connections = [connection for reaction in reactions for connection in reaction.AssignedToStructuralItem]
    loads = [reaction.AppliedLoad for reaction in reactions if reaction.AppliedLoad]
    values = [v for load in loads if load.is_a("IfcStructuralLoadConfiguration") for v in load.Values]
    remove([group, *assignments, *connections, *reactions])
    # The loads once their reactions are gone, and the values once their configurations are.
    remove([load for load in loads if not ifc_file.get_total_inverses(load)])
    remove([value for value in values if not ifc_file.get_total_inverses(value)])


def _result_group(ifc_file, case_assignment, object_type: str, prefix: str, case_name: str):
    """A result group of one kind of result for one case, named by the prefix and the case, added to the case's result
    group (case_assignment) in the place of the one an earlier run wrote there, whatever the case's name was then;
    returns its assignment, which the reactions of that kind are added to."""
    for earlier in case_assignment.RelatedObjects:
        if (
            earlier.is_a("IfcStructuralResultGroup")
            and earlier.ObjectType == object_type
            and (earlier.Name or "").startswith(prefix)
        ):
            _remove_result_group(ifc_file, earlier)
    group = ifc_file.create_entity(
        "IfcStructuralResultGroup",
        GlobalId=ios.guid.new(),
        ObjectType=object_type,
        Name=prefix + case_name,
        TheoryType="FIRST_ORDER_THEORY",
        IsLinear=True,
    )
    assignment = ifc_file.create_entity(
        "IfcRelAssignsToGroup", GlobalId=ios.guid.new(), RelatedObjects=[], RelatingGroup=group
    )
    case_assignment.RelatedObjects += (group,)
    return assignment


def _reaction(ifc_file, entity_type: str, item_id: int, assignment, **attributes):
    """A reaction on a member or connection, added to its result group's assignment and connected to the item."""
    reaction = ifc_file.create_entity(entity_type, GlobalId=ios.guid.new(), **attributes)
    assignment.RelatedObjects += (reaction,)
    ifc_file.create_entity(
        "IfcRelConnectsStructuralActivity",
        GlobalId=ios.guid.new(),
        RelatingElement=ifc_file.by_id(item_id),
        RelatedStructuralActivity=reaction,
    )
    return reaction


def reactions_to_ifc(ifc_file, result, model_cases, result_root_cases, data, scope, units=None):
    """One reaction per support connection and case, in global axes: an IfcStructuralPointReaction at a point
    support, an IfcStructuralCurveReaction along a curve support and an IfcStructuralSurfaceReaction over a surface
    support, with one value per support point. A point shared by two supports is written with the first of them.
    Returns the rows of results.reaction_rows, in the file's units as the reactions are written."""
    # results imports this module, so its names are imported when the function runs.
    from .connectivity import model_tolerance
    from .results import reaction_rows, support_points

    units = units or Units(ifc_file)
    tolerance = model_tolerance(data)
    rows = [units.row(row) for row in reaction_rows(result, data, scope, tolerance)]
    points = support_points(result, data, tolerance)
    owner = {id(point): point["supports"][0] for point in points}
    for i_case, case_instance in enumerate(model_cases):
        assignment = _result_group(
            ifc_file,
            result_root_cases[i_case]["assignment"],
            "SUPPORT_REACTION",
            "Reactions for ",
            case_instance["Name"],
        )
        case_rows = rows[i_case * len(points) : (i_case + 1) * len(points)]
        for conn in data["connections"]:
            mine = [(point, row) for point, row in zip(points, case_rows) if owner[id(point)] is conn]
            if mine:
                name = f"Reactions for {case_instance['Name']} on {conn['Name']}"
                _support_reaction(ifc_file, units, conn, name, mine, assignment)
    return rows


def _support_reaction(ifc_file, units, conn: dict, name: str, mine: list, assignment):
    """The reaction of a support connection in one case, with an IfcStructuralLoadSingleForce for each of its
    support points and their rows (mine): the one force at a point support, and along a curve or over a surface a
    load configuration that places each force (_support_locations)."""
    from .results import REACTIONS

    loads = [
        ifc_file.create_entity(
            "IfcStructuralLoadSingleForce",
            Name=name,
            **dict(
                zip(
                    ("ForceX", "ForceY", "ForceZ", "MomentX", "MomentY", "MomentZ"),
                    (written(row[k]) for k in REACTIONS),
                )
            ),
        )
        for _, row in mine
    ]
    if conn["geometry_type"] == "Vertex":
        entity_type, attributes = "IfcStructuralPointReaction", {"AppliedLoad": loads[0]}
    else:
        entity_type = (
            "IfcStructuralSurfaceReaction" if conn["geometry_type"] == "Face" else "IfcStructuralCurveReaction"
        )
        configuration = ifc_file.create_entity(
            "IfcStructuralLoadConfiguration", Name=name, Values=loads, Locations=_support_locations(units, conn, mine)
        )
        attributes = {"PredefinedType": "DISCRETE", "AppliedLoad": configuration}
    _reaction(ifc_file, entity_type, conn["id"], assignment, Name=name, GlobalOrLocal="GLOBAL_COORDS", **attributes)


def _support_locations(units, conn: dict, mine: list) -> list[tuple]:
    """Where each support point's force applies, in the file's length unit: on a surface its x and y in the
    surface's own axes, from the origin of its plane, and along a curve its distance from the curve's start."""
    if conn["geometry_type"] == "Face":
        origin = np.array(conn["origin"], dtype=float)
        axes = np.array(conn["orientation"], dtype=float)[:2]
        return [
            tuple(written(units.write(float(v), "LENGTHUNIT")) for v in axes @ (point["coordinates"] - origin))
            for point, _ in mine
        ]
    start = np.array(conn["geometry"][0], dtype=float)
    return [
        (written(units.write(float(np.linalg.norm(point["coordinates"] - start)), "LENGTHUNIT")),) for point, _ in mine
    ]


def field_labels(result, name, count):
    """The labels of a result field, one per instant. A field of a single instant is read without its index."""
    labels = [f"{name}[{i}] - {i + 1}" for i in range(count)]
    if count == 1 and labels[0] not in result.point_data and name in result.point_data:
        return [name]
    return labels


def _item_in_file_units(info, units):
    """An item's nodes (get_item_data) with their positions in the file's length unit, along the item to
    WRITTEN_DIGITS."""
    info["coords"] = units.write(info["coords"], "LENGTHUNIT")
    info["local_coords"] = written(units.write(info["local_coords"], "LENGTHUNIT"))
    return info


def _values_in_file_units(values, units):
    """An item's result values in the file's units, each by its column's kind of quantity
    (units.column_unit), to WRITTEN_DIGITS."""
    return {key: written(units.write(column, column_unit(key))) for key, column in values.items()}


# Per result written on the members: the ObjectType of its result groups, the start of their names, and the axes of
# its values.
_MEMBER_RESULTS = {
    "InternalForces": ("INTERNAL_FORCE", "Internal Forces for ", "LOCAL_COORDS"),
    "Displacements": ("GLOBAL_DISPLACEMENT", "Global Displacements for ", "GLOBAL_COORDS"),
}
_DISPLACEMENT = (
    "IfcStructuralLoadSingleDisplacement",
    (
        "DisplacementX",
        "DisplacementY",
        "DisplacementZ",
        "RotationalDisplacementRX",
        "RotationalDisplacementRY",
        "RotationalDisplacementRZ",
    ),
    ("DX", "DY", "DZ", "DRX", "DRY", "DRZ"),
)
# Per result and kind of member: the entity of the value at each node, its attributes, and the columns they hold.
# A surface member's forces and moments are per length.
_NODE_VALUES = {
    ("InternalForces", "Edge"): (
        "IfcStructuralLoadSingleForce",
        ("ForceX", "ForceY", "ForceZ", "MomentX", "MomentY", "MomentZ"),
        ("N", "VY", "VZ", "MT", "MFY", "MFZ"),
    ),
    ("InternalForces", "Face"): (
        "IfcStructuralLoadLinearForce",
        ("LinearForceX", "LinearForceY", "LinearForceZ", "LinearMomentX", "LinearMomentY", "LinearMomentZ"),
        ("NXX", "NYY", "NXY", "MXX", "MYY", "MXY"),
    ),
    ("Displacements", "Edge"): _DISPLACEMENT,
    ("Displacements", "Face"): _DISPLACEMENT,
}


def internal_forces_to_ifc(ifc_file, result, forces, model_cases, result_root_cases, items, units=None):
    """The internal forces of every member, per case, in the file's units, from those of its elements
    (internal_forces.member_forces), one value at each node, as IFC allows one at a place: on a curve member an
    IfcStructuralLoadSingleForce (N, VY and VZ as forces, MT, MFY and MFZ as moments), and of a surface member an
    IfcStructuralLoadLinearForce, as its forces and moments are per length (NXX, NYY and NXY as LinearForceX to Z,
    MXX, MYY and MXY as LinearMomentX to Z)."""
    from .internal_forces import member_forces

    units = units or Units(ifc_file)
    values = [member_forces(result, forces, getGroupName(item["ref_id"]), item, by_side=False)[1] for item in items]
    return _member_results_to_ifc(
        ifc_file, result, model_cases, result_root_cases, items, units, "InternalForces", values
    )


def displacements_to_ifc(ifc_file, result, model_cases, result_root_cases, items, units=None):
    """The displacements of every member's nodes, per case, in the file's length and angle units."""
    units = units or Units(ifc_file)
    labels = field_labels(result, "MODEL_DISP", len(model_cases))
    values = [
        [get_item_displacements(result, label, getGroupName(item["ref_id"]), item) for label in labels]
        for item in items
    ]
    return _member_results_to_ifc(
        ifc_file, result, model_cases, result_root_cases, items, units, "Displacements", values
    )


def _member_results_to_ifc(ifc_file, result, model_cases, result_root_cases, items, units, field_type, values):
    """The InternalForces or Displacements of every member, per case, from their values by member and case: a result
    group of the kind for each case, and for each member and case a reaction whose load configuration holds a value at
    each of the member's nodes (_node_values). Returns a row per member, case and node."""
    object_type, prefix, axes = _MEMBER_RESULTS[field_type]
    assignments = [
        _result_group(ifc_file, result_root_cases[i_case]["assignment"], object_type, prefix, case["Name"])
        for i_case, case in enumerate(model_cases)
    ]

    rows = []
    for item, by_case in zip(items, values, strict=True):
        group_name = getGroupName(item["ref_id"])
        info = _item_in_file_units(get_item_data(result, group_name, item), units)
        assert len(info["coords"]) >= 2
        for i_case, in_si in enumerate(by_case):
            in_file_units = _values_in_file_units(in_si, units)
            title = prefix + model_cases[i_case]["Name"]
            reaction = _reaction(
                ifc_file,
                "IfcStructuralCurveReaction" if item["geometry_type"] == "Edge" else "IfcStructuralSurfaceReaction",
                item["id"],
                assignments[i_case],
                Name=title + f" on {item['Name']}",
                GlobalOrLocal=axes,
                PredefinedType="DISCRETE",
            )
            reaction.AppliedLoad = ifc_file.create_entity(
                "IfcStructuralLoadConfiguration",
                Name=title + f" on {item['Name']}",
                Values=[],
                Locations=tuple([tuple(node) for node in info["local_coords"]]),
            )
            node_values = _NODE_VALUES[field_type, item["geometry_type"]]
            case = f"LCC-{i_case + 1}"
            rows += _node_values(ifc_file, reaction, in_file_units, info, item, case, title, node_values)
    return rows


def _node_values(ifc_file, reaction, values: dict, info: dict, item: dict, case: str, title: str, node_values):
    """Add to a member's reaction in one case the value at each of its nodes, as the entity and attributes of
    _NODE_VALUES give; returns a row per node: the member's name, the case and the node's place on the member, the
    node's coordinates, and the values."""
    entity_type, attributes, columns = node_values
    rows = []
    for i_node, node in enumerate(info["coords"]):
        location = f"({node[0]}, {node[1]}, {node[2]})"
        if item["geometry_type"] == "Edge":
            distance = info["local_coords"][i_node][0]
        else:
            distance = tuple(info["local_coords"][i_node])
        components = [values[column][i_node] for column in columns]
        rows.append([item["Name"], f"{case} @ {distance}", location, *components])
        value = ifc_file.create_entity(
            entity_type, Name=title + f" @ {distance} on {item['Name']}", **dict(zip(attributes, components))
        )
        reaction.AppliedLoad.Values += (value,)
    return rows


def getGroupName(name):
    """The name of a member's or connection's group in the mesh, from its ref_id: the capitals of its class after
    IfcStructural, and its id, as CM_14 for IfcStructuralCurveMember|14. Any other name as it is."""
    if "|" in name:
        info = name.split("|")
        sortName = "".join(c for c in info[0] if c.isupper())
        return f"{sortName[2:]}_{info[1]}"
    else:
        return name
