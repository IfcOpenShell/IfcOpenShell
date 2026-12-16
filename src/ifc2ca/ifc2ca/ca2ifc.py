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


def get_item_data(model, name, item):
    if item["geometry_type"] == "Edge":
        cell_tags, cell_block = None, None
        for i, cell_block in enumerate(model.cells):
            if cell_block.type == "line":
                cell_tags = model.cell_data["cell_tags"][i]
                break
        assert cell_tags is not None and cell_block is not None
        rows = []
        for i_row, i in enumerate(cell_tags):
            if i == 0:
                continue
            tags = model.cell_tags[i]
            for tag in tags:
                if tag == name:
                    # print(i_row, i)
                    rows.append(i_row)
                    break

        points = list(set(flatten([cell_block.data[c] for c in rows])))
        points.sort(key=lambda p: np.linalg.norm(model.points[p] - np.array(item["origin"])))
        coords = [model.points[p].tolist() for p in points]
        local_coords = [[float(np.linalg.norm(model.points[p] - np.array(item["origin"])))] for p in points]

        return {
            "name": name,
            "points": points,
            "coords": coords,
            "local_coords": local_coords,
        }

    elif item["geometry_type"] == "Face":
        triangle_cell_tags = None
        quad_cell_tags = None
        points, cell_block = [], None
        for i, cell_block in enumerate(model.cells):
            if cell_block.type == "triangle":
                triangle_cell_tags = model.cell_data["cell_tags"][i]
                break

        if triangle_cell_tags is not None:
            rows = []
            for i_row, i in enumerate(triangle_cell_tags):
                if i == 0:
                    continue
                tags = model.cell_tags[i]
                for tag in tags:
                    if tag == name:
                        # print(i_row, i)
                        rows.append(i_row)
                        break
            if not len(rows):
                points = []
            else:
                assert cell_block is not None
                points = list(flatten([cell_block.data[c] for c in rows]))

        cell_block = None
        for i, cell_block in enumerate(model.cells):
            if cell_block.type == "quad":
                quad_cell_tags = model.cell_data["cell_tags"][i]
                break

        if quad_cell_tags is not None:
            rows = []
            for i_row, i in enumerate(quad_cell_tags):
                if i == 0:
                    continue
                tags = model.cell_tags[i]
                for tag in tags:
                    if tag == name:
                        # print(i_row, i)
                        rows.append(i_row)
                        break
            if len(rows):
                assert cell_block is not None and points is not None
                points.extend(list(flatten([cell_block.data[c] for c in rows])))

        points = list(set(points))
        points.sort()
        coords = [model.points[p].tolist() for p in points]
        local_coords = [
            np.array(item["orientation"]).dot(model.points[p] - np.array(item["origin"])).tolist()[:2] for p in points
        ]

        return {
            "name": name,
            "points": points,
            "coords": coords,
            "local_coords": local_coords,
        }


def get_item_result_data(model, field_label, name, item, field_type):
    points = get_item_data(model, name, item)["points"]
    if field_type == "InternalForces":
        if item["geometry_type"] == "Edge":
            return {
                "N": [float(model.point_data[field_label][p][0]) for p in points],
                "VY": [float(model.point_data[field_label][p][1]) for p in points],
                "VZ": [float(model.point_data[field_label][p][2]) for p in points],
                "MT": [float(model.point_data[field_label][p][3]) for p in points],
                "MFY": [float(model.point_data[field_label][p][4]) for p in points],
                "MFZ": [float(model.point_data[field_label][p][5]) for p in points],
            }

        elif item["geometry_type"] == "Face":
            if len(model.point_data[field_label][points[0]]) == 8:
                offset = 0
            elif len(model.point_data[field_label][points[0]]) == 14:
                offset = 6
            else:
                assert False, (
                    f"Internal force field with {len(model.point_data[field_label][points[0]])} field values for {field_label} and {item['Name']} "
                )

            return {
                "NXX": [float(model.point_data[field_label][p][offset + 0]) for p in points],
                "NYY": [float(model.point_data[field_label][p][offset + 1]) for p in points],
                "NXY": [float(model.point_data[field_label][p][offset + 2]) for p in points],
                "MXX": [float(model.point_data[field_label][p][offset + 3]) for p in points],
                "MYY": [float(model.point_data[field_label][p][offset + 4]) for p in points],
                "MXY": [float(model.point_data[field_label][p][offset + 5]) for p in points],
                "QX": [float(model.point_data[field_label][p][offset + 6]) for p in points],
                "QY": [float(model.point_data[field_label][p][offset + 7]) for p in points],
            }

    if field_type == "Displacements":
        return {
            "DX": [float(model.point_data[field_label][p][0]) for p in points],
            "DY": [float(model.point_data[field_label][p][1]) for p in points],
            "DZ": [float(model.point_data[field_label][p][2]) for p in points],
            "DRX": [float(model.point_data[field_label][p][3]) for p in points],
            "DRY": [float(model.point_data[field_label][p][4]) for p in points],
            "DRZ": [float(model.point_data[field_label][p][5]) for p in points],
        }


def results_to_ifc(ifc_file, ifc_model, rmed_path, global_case, field_types, data):
    """Write the results of one run's file into the IFC file, in its units (units.py), as Code_Aster's results and
    the model's data are in SI. A kind of result the file assigns no unit, such as a moment per length, is written
    in SI and its SI unit is added to the file's units. Returns the rows written, in the same units."""
    if not rmed_path.exists():
        print(f"Med file with results not found for case_instant: {global_case}")
        return []

    units = Units(ifc_file)
    result = meshlane.read(rmed_path, "med")
    parsed_data = []
    if global_case == "LC":
        model_cases = data["load_cases"]
    elif global_case == "COMB":
        model_cases = data["load_combinations"]
    else:
        assert False, global_case

    # Get or create result cases to store result groups
    result_cases = [{} for _ in model_cases]
    for iCase, case_instance in enumerate(model_cases):
        caseInstance = ifc_file.by_id(case_instance["id"])
        if caseInstance.SourceOfResultGroup:
            result_cases[iCase]["case_instance"] = caseInstance.SourceOfResultGroup[0]
            result_cases[iCase]["assignment"] = result_cases[iCase]["case_instance"].IsGroupedBy
        else:
            result_cases[iCase]["case_instance"] = ifc_file.create_entity(
                "IfcStructuralResultGroup",
                **{
                    "GlobalId": ios.guid.new(),
                    "Name": "Results for " + case_instance["Name"],
                    "TheoryType": "FIRST_ORDER_THEORY",
                    "ResultForLoadGroup": ifc_file.by_id(case_instance["id"]),
                    "IsLinear": True,
                },
            )

            result_cases[iCase]["assignment"] = ifc_file.create_entity(
                "IfcRelAssignsToGroup",
                **{
                    "GlobalId": ios.guid.new(),
                    "RelatedObjects": [],
                    "RelatingGroup": result_cases[iCase]["case_instance"],
                },
            )

            if ifc_model.HasResults:
                ifc_model.HasResults += tuple([result_cases[iCase]["case_instance"]])
            else:
                ifc_model.HasResults = tuple([result_cases[iCase]["case_instance"]])

    for field in field_types:
        if field == "InternalForces":
            parsed_data = parsed_data + internal_forces_to_ifc(
                ifc_file, result, model_cases, result_cases, data["members"], units
            )
        elif field == "Displacements":
            parsed_data = parsed_data + displacements_to_ifc(
                ifc_file, result, model_cases, result_cases, data["members"], units
            )
        elif field == "Reactions":
            parsed_data = parsed_data + reactions_to_ifc(
                ifc_file, result, model_cases, result_cases, data, global_case, units
            )

    units.assign_written()
    return parsed_data


def reactions_to_ifc(ifc_file, result, model_cases, result_root_cases, data, scope, units=None):
    """One reaction per support connection and case, in global axes: an IfcStructuralPointReaction at a point
    support, an IfcStructuralCurveReaction along a curve support and an IfcStructuralSurfaceReaction over a surface
    support, with one value per support point. A point shared by two supports is written with the first of them.
    Returns the rows of results.reaction_rows, in the file's units as the reactions are written."""
    from .connectivity import model_tolerance
    from .results import REACTIONS, reaction_rows, support_points

    units = units or Units(ifc_file)
    tolerance = model_tolerance(data)
    rows = [units.row(row) for row in reaction_rows(result, data, scope, tolerance)]
    points = support_points(result, data, tolerance)
    owner = {id(point): point["supports"][0] for point in points}
    for i_case, case_instance in enumerate(model_cases):
        group = ifc_file.create_entity(
            "IfcStructuralResultGroup",
            GlobalId=ios.guid.new(),
            ObjectType="SUPPORT_REACTION",
            Name="Reactions for " + case_instance["Name"],
            TheoryType="FIRST_ORDER_THEORY",
            IsLinear=True,
        )
        assignment = ifc_file.create_entity(
            "IfcRelAssignsToGroup", GlobalId=ios.guid.new(), RelatedObjects=[], RelatingGroup=group
        )
        result_root_cases[i_case]["assignment"].RelatedObjects += (group,)
        case_rows = rows[i_case * len(points) : (i_case + 1) * len(points)]
        for conn in data["connections"]:
            mine = [(point, row) for point, row in zip(points, case_rows) if owner[id(point)] is conn]
            if not mine:
                continue
            name = f"Reactions for {case_instance['Name']} on {conn['Name']}"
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
                reaction = ifc_file.create_entity(
                    "IfcStructuralPointReaction",
                    GlobalId=ios.guid.new(),
                    Name=name,
                    GlobalOrLocal="GLOBAL_COORDS",
                    AppliedLoad=loads[0],
                )
            elif conn["geometry_type"] == "Face":
                # Each support point by its x and y in the surface's own axes, from the origin of its plane.
                origin = np.array(conn["origin"], dtype=float)
                axes = np.array(conn["orientation"], dtype=float)[:2]
                reaction = ifc_file.create_entity(
                    "IfcStructuralSurfaceReaction",
                    GlobalId=ios.guid.new(),
                    Name=name,
                    GlobalOrLocal="GLOBAL_COORDS",
                    PredefinedType="DISCRETE",
                    AppliedLoad=ifc_file.create_entity(
                        "IfcStructuralLoadConfiguration",
                        Name=name,
                        Values=loads,
                        Locations=[
                            tuple(
                                written(units.write(float(v), "LENGTHUNIT"))
                                for v in axes @ (point["coordinates"] - origin)
                            )
                            for point, _ in mine
                        ],
                    ),
                )
            else:
                start = np.array(conn["geometry"][0], dtype=float)
                reaction = ifc_file.create_entity(
                    "IfcStructuralCurveReaction",
                    GlobalId=ios.guid.new(),
                    Name=name,
                    GlobalOrLocal="GLOBAL_COORDS",
                    PredefinedType="DISCRETE",
                    AppliedLoad=ifc_file.create_entity(
                        "IfcStructuralLoadConfiguration",
                        Name=name,
                        Values=loads,
                        Locations=[
                            (written(units.write(float(np.linalg.norm(point["coordinates"] - start)), "LENGTHUNIT")),)
                            for point, _ in mine
                        ],
                    ),
                )
            assignment.RelatedObjects += (reaction,)
            ifc_file.create_entity(
                "IfcRelConnectsStructuralActivity",
                GlobalId=ios.guid.new(),
                RelatingElement=ifc_file.by_id(conn["id"]),
                RelatedStructuralActivity=reaction,
            )
    return rows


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
    """An item's result values (get_item_result_data) in the file's units, each by its column's kind of quantity
    (units.column_unit), to WRITTEN_DIGITS."""
    return {key: written(units.write(column, column_unit(key))) for key, column in values.items()}


def internal_forces_to_ifc(ifc_file, result, model_cases, result_root_cases, items, units=None):
    """The internal forces of every member, per case, in the file's units: at each node of a curve member an
    IfcStructuralLoadSingleForce (N, VY and VZ as forces, MT, MFY and MFZ as moments), and of a surface member an
    IfcStructuralLoadLinearForce, as its forces and moments are per length (NXX, NYY and NXY as LinearForceX to Z,
    MXX, MYY and MXY as LinearMomentX to Z)."""
    units = units or Units(ifc_file)
    result_cases = [dict() for _ in model_cases]
    field_cases = field_labels(result, "ELEMENT_FORCE", len(result_cases))

    # Create Result Groups for load case_instance combinations
    for iCase, case_instance in enumerate(model_cases):
        result_cases[iCase]["case_instance"] = ifc_file.create_entity(
            "IfcStructuralResultGroup",
            **{
                "ObjectType": "INTERNAL_FORCE",
                "GlobalId": ios.guid.new(),
                "Name": "Internal Forces for " + case_instance["Name"],
                "TheoryType": "FIRST_ORDER_THEORY",
                "IsLinear": True,
            },
        )

        result_cases[iCase]["assignment"] = ifc_file.create_entity(
            "IfcRelAssignsToGroup",
            **{
                "GlobalId": ios.guid.new(),
                "RelatedObjects": [],
                "RelatingGroup": result_cases[iCase]["case_instance"],
            },
        )

        result_root_cases[iCase]["assignment"].RelatedObjects += (result_cases[iCase]["case_instance"],)

    data = []
    for _, item in enumerate(items):
        group_name = getGroupName(item["ref_id"])
        name = item["Name"]
        info = _item_in_file_units(get_item_data(result, group_name, item), units)
        assert len(info["coords"]) >= 2
        for iCase, field_case in enumerate(field_cases):
            forces = get_item_result_data(result, field_case, group_name, item, field_type="InternalForces")
            forces = _values_in_file_units(forces, units)
            reaction = ifc_file.create_entity(
                "IfcStructuralCurveReaction" if item["geometry_type"] == "Edge" else "IfcStructuralSurfaceReaction",
                **{
                    "GlobalId": ios.guid.new(),
                    "Name": "Internal Forces for " + model_cases[iCase]["Name"] + f" on {name}",
                    # "AppliedLoad": load["ifcLoad"],
                    "GlobalOrLocal": "LOCAL_COORDS",
                    "PredefinedType": "DISCRETE",
                },
            )
            result_cases[iCase]["assignment"].RelatedObjects += (reaction,)

            ifc_file.create_entity(
                "IfcRelConnectsStructuralActivity",
                **{
                    "GlobalId": ios.guid.new(),
                    "RelatingElement": ifc_file.by_id(item["id"]),
                    "RelatedStructuralActivity": reaction,
                },
            )

            reaction.AppliedLoad = ifc_file.create_entity(
                "IfcStructuralLoadConfiguration",
                **{
                    "Name": "Internal Forces for " + model_cases[iCase]["Name"] + f" on {name}",
                    "Values": [],
                    "Locations": tuple([tuple(node) for node in info["local_coords"]]),
                },
            )

            if item["geometry_type"] == "Edge":
                for iNode, node in enumerate(info["coords"]):
                    location = f"({node[0]}, {node[1]}, {node[2]})"
                    distance = info["local_coords"][iNode][0]

                    N = forces["N"][iNode]
                    VY = forces["VY"][iNode]
                    VZ = forces["VZ"][iNode]
                    MT = forces["MT"][iNode]
                    MFY = forces["MFY"][iNode]
                    MFZ = forces["MFZ"][iNode]

                    data.append([name, f"LCC-{iCase + 1} @ {distance}", location, N, VY, VZ, MT, MFY, MFZ])

                    pointValue = ifc_file.create_entity(
                        "IfcStructuralLoadSingleForce",
                        **{
                            "Name": "Internal Forces for " + model_cases[iCase]["Name"] + f" @ {distance} on {name}",
                            "ForceX": N,
                            "ForceY": VY,
                            "ForceZ": VZ,
                            "MomentX": MT,
                            "MomentY": MFY,
                            "MomentZ": MFZ,
                        },
                    )
                    reaction.AppliedLoad.Values += (pointValue,)

            elif item["geometry_type"] == "Face":
                for iNode, node in enumerate(info["coords"]):
                    location = f"({node[0]}, {node[1]}, {node[2]})"
                    distance = tuple(info["local_coords"][iNode])

                    NXX = forces["NXX"][iNode]
                    NYY = forces["NYY"][iNode]
                    NXY = forces["NXY"][iNode]
                    MXX = forces["MXX"][iNode]
                    MYY = forces["MYY"][iNode]
                    MXY = forces["MXY"][iNode]

                    data.append([name, f"LCC-{iCase + 1} @ {distance}", location, NXX, NYY, NXY, MXX, MYY, MXY])

                    pointValue = ifc_file.create_entity(
                        "IfcStructuralLoadLinearForce",
                        **{
                            "Name": "Internal Forces for " + model_cases[iCase]["Name"] + f" @ {distance} on {name}",
                            "LinearForceX": NXX,
                            "LinearForceY": NYY,
                            "LinearForceZ": NXY,
                            "LinearMomentX": MXX,
                            "LinearMomentY": MYY,
                            "LinearMomentZ": MXY,
                        },
                    )
                    reaction.AppliedLoad.Values += (pointValue,)

    return data


def displacements_to_ifc(ifc_file, result, model_cases, result_root_cases, items, units=None):
    """The displacements of every member's nodes, per case, in the file's length and angle units."""
    units = units or Units(ifc_file)
    result_cases = [dict() for _ in model_cases]
    field_cases = field_labels(result, "MODEL_DISP", len(result_cases))

    # Create Result Groups for load case_instance combinations
    for iCase, case_instance in enumerate(model_cases):
        result_cases[iCase]["case_instance"] = ifc_file.create_entity(
            "IfcStructuralResultGroup",
            **{
                "ObjectType": "GLOBAL_DISPLACEMENT",
                "GlobalId": ios.guid.new(),
                "Name": "Global Displacements for " + case_instance["Name"],
                "TheoryType": "FIRST_ORDER_THEORY",
                "IsLinear": True,
            },
        )

        result_cases[iCase]["assignment"] = ifc_file.create_entity(
            "IfcRelAssignsToGroup",
            **{
                "GlobalId": ios.guid.new(),
                "RelatedObjects": [],
                "RelatingGroup": result_cases[iCase]["case_instance"],
            },
        )

        result_root_cases[iCase]["assignment"].RelatedObjects += (result_cases[iCase]["case_instance"],)

    data = []
    for _, item in enumerate(items):
        group_name = getGroupName(item["ref_id"])
        name = item["Name"]
        info = _item_in_file_units(get_item_data(result, group_name, item), units)
        assert len(info["coords"]) >= 2
        for iCase, case_instance in enumerate(field_cases):
            displacements = get_item_result_data(result, case_instance, group_name, item, field_type="Displacements")
            displacements = _values_in_file_units(displacements, units)
            reaction = ifc_file.create_entity(
                "IfcStructuralCurveReaction" if item["geometry_type"] == "Edge" else "IfcStructuralSurfaceReaction",
                **{
                    "GlobalId": ios.guid.new(),
                    "Name": "Global Displacements for " + model_cases[iCase]["Name"] + f" on {name}",
                    "GlobalOrLocal": "GLOBAL_COORDS",
                    "PredefinedType": "DISCRETE",
                },
            )
            result_cases[iCase]["assignment"].RelatedObjects += (reaction,)

            ifc_file.create_entity(
                "IfcRelConnectsStructuralActivity",
                **{
                    "GlobalId": ios.guid.new(),
                    "RelatingElement": ifc_file.by_id(item["id"]),
                    "RelatedStructuralActivity": reaction,
                },
            )

            reaction.AppliedLoad = ifc_file.create_entity(
                "IfcStructuralLoadConfiguration",
                **{
                    "Name": "Global Displacements for " + model_cases[iCase]["Name"] + f" on {name}",
                    "Values": [],
                    "Locations": tuple([tuple(node) for node in info["local_coords"]]),
                },
            )

            if item["geometry_type"] == "Edge":
                for iNode, node in enumerate(info["coords"]):
                    location = f"({node[0]}, {node[1]}, {node[2]})"
                    distance = info["local_coords"][iNode][0]

                    DX = displacements["DX"][iNode]
                    DY = displacements["DY"][iNode]
                    DZ = displacements["DZ"][iNode]
                    DRX = displacements["DRX"][iNode]
                    DRY = displacements["DRY"][iNode]
                    DRZ = displacements["DRZ"][iNode]

                    data.append([name, f"LCC-{iCase + 1} @ {distance}", location, DX, DY, DZ, DRX, DRY, DRZ])

                    pointValue = ifc_file.create_entity(
                        "IfcStructuralLoadSingleDisplacement",
                        **{
                            "Name": "Global Displacements for "
                            + model_cases[iCase]["Name"]
                            + f" @ {distance} on {name}",
                            "DisplacementX": DX,
                            "DisplacementY": DY,
                            "DisplacementZ": DZ,
                            "RotationalDisplacementRX": DRX,
                            "RotationalDisplacementRY": DRY,
                            "RotationalDisplacementRZ": DRZ,
                        },
                    )
                    reaction.AppliedLoad.Values += (pointValue,)

            elif item["geometry_type"] == "Face":
                for iNode, node in enumerate(info["coords"]):
                    location = f"({node[0]}, {node[1]}, {node[2]})"
                    distance = tuple(info["local_coords"][iNode])

                    DX = displacements["DX"][iNode]
                    DY = displacements["DY"][iNode]
                    DZ = displacements["DZ"][iNode]
                    DRX = displacements["DRX"][iNode]
                    DRY = displacements["DRY"][iNode]
                    DRZ = displacements["DRZ"][iNode]

                    data.append([name, f"LCC-{iCase + 1} @ {distance}", location, DX, DY, DZ, DRX, DRY, DRZ])

                    pointValue = ifc_file.create_entity(
                        "IfcStructuralLoadSingleDisplacement",
                        **{
                            "Name": "Global Displacements for "
                            + model_cases[iCase]["Name"]
                            + f" @ {distance} on {name}",
                            "DisplacementX": DX,
                            "DisplacementY": DY,
                            "DisplacementZ": DZ,
                            "RotationalDisplacementRX": DRX,
                            "RotationalDisplacementRY": DRY,
                            "RotationalDisplacementRZ": DRZ,
                        },
                    )
                    reaction.AppliedLoad.Values += (pointValue,)

    return data


def getGroupName(name):
    if "|" in name:
        info = name.split("|")
        sortName = "".join(c for c in info[0] if c.isupper())
        return f"{sortName[2:]}_{info[1]}"
    else:
        return name
