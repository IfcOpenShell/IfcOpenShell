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

"""The loads of an analysis model, read from its IFC file in SI units (units.py).

The loads of each item, a member or a connection, are summed per load case from the actions on it, each over the
whole of the item, by the coefficients of its load group and its load case. The self-weight a load case states is
added to every member, and each load combination sums the load cases by its factors. The totals of each load case
as the IFC states them are read apart from that conversion, for the load conversion check after a run
(results.load_conversion_rows)."""

from __future__ import annotations

import logging
from decimal import Context, Decimal

import ifcopenshell
import ifcopenshell.util.element
import numpy as np

from .errors import Ifc2CAError, message_name, ref_id
from .member_data import parse_profile, profile_area
from .units import Units

logger = logging.getLogger(__name__)

# The acceleration of a load case's self-weight, in m/s2, as ifc2ca reads every value in SI (units.py). IFC states
# none; this is the value engineering codes use.
GRAVITY = 9.81

# Combined loads are summed exactly (two 17-digit factors give at most 34 digits).
_EXACT = Context(prec=60)

FORCES = ("FX", "FY", "FZ")
MOMENTS = ("MX", "MY", "MZ")
# The attributes of each kind of load ifc2ca reads, forces then moments.
SINGLE_FORCE = ("ForceX", "ForceY", "ForceZ", "MomentX", "MomentY", "MomentZ")
LINEAR_FORCE = ("LinearForceX", "LinearForceY", "LinearForceZ", "LinearMomentX", "LinearMomentY", "LinearMomentZ")
PLANAR_FORCE = ("PlanarForceX", "PlanarForceY", "PlanarForceZ")


def is_load_case(group: ifcopenshell.entity_instance) -> bool:
    """A load group with PredefinedType LOAD_CASE: an IfcStructuralLoadCase, or a plain IfcStructuralLoadGroup,
    which IFC also allows to be a load case."""
    return group.is_a("IfcStructuralLoadGroup") and group.PredefinedType == "LOAD_CASE"


def is_load_group(group: ifcopenshell.entity_instance) -> bool:
    """A load group with PredefinedType LOAD_GROUP, which groups actions into a load case."""
    return group.is_a("IfcStructuralLoadGroup") and group.PredefinedType == "LOAD_GROUP"


def coefficient(group: ifcopenshell.entity_instance) -> float:
    """The coefficient of a load group, load case or load combination: 1 where it states none."""
    return 1.0 if group.Coefficient is None else group.Coefficient


def load_group(action: ifcopenshell.entity_instance) -> ifcopenshell.entity_instance | None:
    """The load group of an action, or the load case it is grouped into directly, as IFC allows a LOAD_CASE to
    group actions as well as load groups. None if it is in neither."""
    if action.HasAssignments is None:
        return None
    groups = [item.RelatingGroup for item in action.HasAssignments]
    load_groups = [g for g in groups if is_load_group(g)]
    if len(load_groups):
        return load_groups[0]
    load_cases = [g for g in groups if is_load_case(g)]
    if len(load_cases):
        return load_cases[0]
    return None


def group_load_cases(group: ifcopenshell.entity_instance) -> list:
    """The load cases a load group is grouped into."""
    if group.HasAssignments is None:
        return []
    return [item.RelatingGroup for item in group.HasAssignments if is_load_case(item.RelatingGroup)]


def case_load_groups(load_case: ifcopenshell.entity_instance) -> list:
    """The load groups grouped into a load case."""
    return [item for item in ifcopenshell.util.element.get_grouped_by(load_case) if is_load_group(item)]


def group_actions(group: ifcopenshell.entity_instance) -> list:
    """The actions grouped into a load group or a load case."""
    return [item for item in ifcopenshell.util.element.get_grouped_by(group) if item.is_a("IfcStructuralAction")]


def combination_assignments(ifc_file: ifcopenshell.file, combination: ifcopenshell.entity_instance) -> list:
    """The relationships that group load cases into a load combination, with their factors where they state
    them."""
    return [rel for rel in ifc_file.by_type("IfcRelAssignsToGroup") if rel.RelatingGroup.id() == combination.id()]


def empty_loads(geometry_type: str, count: int) -> dict:
    """The loads of an item before any is added, in count load cases: no action, no load group, and each component
    zero, forces and moments at a point or along a line, forces alone over a surface. The combinations are filled
    once every case is read (add_combination_loads)."""
    if geometry_type in ["Vertex", "Edge"]:
        keys = FORCES + MOMENTS
    elif geometry_type == "Face":
        keys = FORCES
    else:
        assert False, geometry_type
    return {
        "actions": [],
        "loadGroups": [],
        "loadsLC": {key: np.zeros(count) for key in keys},
        "loadsCOMB": {key: None for key in keys},
    }


def drop_zero_components(loads: dict):
    """Leave out of an item's loads each component that is zero in every load case."""
    for key in [key for key, load in loads["loadsLC"].items() if np.max(np.abs(load)) == 0.0]:
        del loads["loadsLC"][key]
        del loads["loadsCOMB"][key]


def item_loads(units: Units, item: dict, actions: list, load_cases: list) -> dict | None:
    """The loads of an item from the actions on it, per load case: the actions read, the name of the load group of
    each case an action adds to (loadGroups), and each force and moment component per case (loadsLC), the
    components no case loads left out. None where no action is read, or none loads it. An action ifc2ca does not
    support raises Ifc2CAError (refuse_unsupported_action)."""
    if not len(actions):
        return None
    data = empty_loads(item["geometry_type"], len(load_cases))
    actions = _readable_actions(item, actions)
    if not actions:
        return None
    for action in actions:
        refuse_unsupported_action(item, action)
    for action in actions:
        _add_action_loads(units, item, action, data, load_cases)
    drop_zero_components(data)
    if len(data["loadsLC"]) == 0:
        logger.warning(
            "Actions %s for item %s not accounted for in the load assignments",
            [ref_id(action) for action in actions],
            item["ref_id"],
        )
        return None
    return data


def _readable_actions(item: dict, actions: list) -> list:
    """The actions whose loads ifc2ca reads. Those that apply an IfcStructuralLoadConfiguration are left out, with
    a warning."""
    unread = [action for action in actions if action.AppliedLoad.is_a("IfcStructuralLoadConfiguration")]
    if unread:
        logger.warning(
            "Actions %s on %s apply an IfcStructuralLoadConfiguration, which ifc2ca does not read yet, and are skipped",
            [ref_id(action) for action in unread],
            item["ref_id"],
        )
    return [action for action in actions if action not in unread]


def refuse_unsupported_action(item: dict, action: ifcopenshell.entity_instance):
    """ifc2ca applies each load over the whole of the item it acts on, and reads point loads on point
    connections only. A point action on a member, or an action with geometry of its own, raises Ifc2CAError
    naming the action, the item and what to change."""
    where = f"{message_name(ref_id(action), action.Name)} on {message_name(item['ref_id'], item.get('Name'))}"
    if action.is_a("IfcStructuralPointAction") and item["geometry_type"] != "Vertex":
        raise Ifc2CAError(
            f"{where}: a point load on a member is not supported. Put it on an IfcStructuralPointConnection "
            "at its point, joined to the member."
        )
    if action.Representation is not None:
        raise Ifc2CAError(
            f"{where}: a load with geometry of its own is not supported; ifc2ca applies a load over the whole of "
            "its item. Remove its geometry to load the whole item, or split the item where the load acts."
        )


def _add_action_loads(units: Units, item: dict, action: ifcopenshell.entity_instance, data: dict, load_cases: list):
    """Add an action's load to the item's loads in each load case it is in, by the coefficients of its load group
    and of the case, and by the share of the load that acts on the item."""
    group = load_group(action)
    if is_load_case(group):
        # An action grouped directly into its load case, whose coefficient is applied below.
        group_coeff, active_load_case_ids = 1.0, [group.id()]
    else:
        group_coeff, active_load_case_ids = coefficient(group), [lc.id() for lc in group_load_cases(group)]
    si = units.attributes(action.AppliedLoad)
    data["actions"].append(action.get_info() | {"AppliedLoad": si})
    if item["geometry_type"] in ["Vertex", "Edge"]:
        force, moment, force_share, moment_share = _point_or_line_load(item, action, si)
        components = [(FORCES, force, force_share), (MOMENTS, moment, moment_share)]
    else:
        force, force_share = _planar_load(item, action, si)
        components = [(FORCES, force, force_share)]
    for iLC, load_case in enumerate(load_cases):
        if load_case.id() not in active_load_case_ids:
            continue
        case_coeff = coefficient(load_case)
        data["loadGroups"].append(group.Name)
        for keys, values, share in components:
            for key, value in zip(keys, values):
                data["loadsLC"][key][iLC] += value * group_coeff * case_coeff * share


def _components(si: dict, names: tuple) -> list:
    """The values of a load's attributes in SI, 0 where unset."""
    return [si[name] if si[name] is not None else 0.0 for name in names]


def _to_global(values: list, orientation: np.ndarray) -> list:
    """The components of a vector given in an item's axes, in global axes."""
    vector = np.array(values)
    return [vector.dot(orientation[:, axis]) for axis in range(3)]


def _point_or_line_load(item: dict, action: ifcopenshell.entity_instance, si: dict) -> tuple:
    """The force and the moment of a point load or a load per length in global axes, and the share of each that
    acts on the item: all of it, but for a load per length of the member projected along the load (_line_share)."""
    load = action.AppliedLoad
    if action.is_a("IfcStructuralPointAction") and load.is_a("IfcStructuralLoadSingleForce"):
        linear, names = False, SINGLE_FORCE
    elif action.is_a("IfcStructuralLinearAction") and load.is_a("IfcStructuralLoadLinearForce"):
        linear, names = True, LINEAR_FORCE
    else:
        assert False, action
    force, moment = _components(si, names[:3]), _components(si, names[3:])
    if action.GlobalOrLocal == "LOCAL_COORDS":
        orientation = item["orientation"]
        return _to_global(force, orientation), _to_global(moment, orientation), 1.0, 1.0
    if linear and action.ProjectedOrTrue == "PROJECTED_LENGTH":
        axis = item["orientation"][0]
        return force, moment, _line_share(force, axis), _line_share(moment, axis)
    return force, moment, 1.0, 1.0


def _line_share(vector: list, axis: np.ndarray) -> float:
    """The share of a load per length of a member projected along the load that acts per true length. It acts on L
    sin(angle between the load and the member), so per true length it is scaled by that sine; 1 for no load. The
    clamp keeps a load along the member, whose cosine can exceed 1 by rounding, at zero."""
    if length := np.linalg.norm(np.array(vector)):
        cosine = (np.array(vector) / length).dot(axis)
        return np.sqrt(max(0.0, 1 - cosine * cosine))
    return 1.0


def _planar_load(item: dict, action: ifcopenshell.entity_instance, si: dict) -> tuple:
    """The force of a load per area in global axes, and the share of it that acts on the item: all of it, but for
    a load per area of the surface projected along the load, which acts on A |cos(angle between the load and the
    surface's normal)|."""
    assert action.is_a("IfcStructuralSurfaceAction") and action.AppliedLoad.is_a("IfcStructuralLoadPlanarForce"), action
    force = _components(si, PLANAR_FORCE)
    if action.GlobalOrLocal == "LOCAL_COORDS":
        return _to_global(force, item["orientation"]), 1.0
    if action.ProjectedOrTrue == "PROJECTED_LENGTH" and (length := np.linalg.norm(np.array(force))):
        return force, abs((np.array(force) / length).dot(item["orientation"][2]))
    return force, 1.0


def self_weight_coefficients(load_case: ifcopenshell.entity_instance) -> np.ndarray | None:
    """The load case's SelfWeightCoefficients times its coefficient, or None when it states no self-weight."""
    coefficients = getattr(load_case, "SelfWeightCoefficients", None)
    if not coefficients or not any(coefficients):
        return None
    return np.array(coefficients, dtype=float) * coefficient(load_case)


def density(units: Units, material: ifcopenshell.entity_instance) -> float:
    """The MassDensity a material states, in kg/m3, or 0 where it states none."""
    psets = units.property_sets(material).values()
    return float(next((p["MassDensity"] for p in psets if p.get("MassDensity") is not None), 0.0))


def weight_per_unit(units: Units, member: dict) -> float:
    """The weight of a member per length (a curve member: density times g times its section's area) or per
    area (a surface member: density times g times its thickness), in N/m or N/m2; zero where its material
    states no MassDensity, and for a load-transfer panel without a material or a thickness, which it may lack."""
    if member["material"] is None or member["geometry_type"] == "Face" and not member["Thickness"]:
        return 0.0
    mass_density = density(units, member["material"])
    if mass_density == 0.0:
        return 0.0
    if member["geometry_type"] == "Edge":
        return mass_density * GRAVITY * profile_area(parse_profile(units, member["profile"]))
    return mass_density * GRAVITY * member["Thickness"]


def add_self_weight(units: Units, members: list[dict], load_cases: list):
    """Add the self-weight each load case states (its SelfWeightCoefficients, the share of the weight along
    global x, y and z) to the loads of every member: a force per length along a curve member and a force per
    area over a surface member, in global axes. Code_Aster takes these as the members' other distributed
    loads are taken (FORCE_POUTRE, FORCE_COQUE), where PESANTEUR would add a second distributed load to beams
    that also carry one, which it refuses. A material that states no MassDensity raises Ifc2CAError when a case
    includes self-weight (refuse_missing_density)."""
    coefficients = [self_weight_coefficients(load_case) for load_case in load_cases]
    if not any(c is not None for c in coefficients):
        return
    refuse_missing_density(units, members, [lc for lc, c in zip(load_cases, coefficients) if c is not None])
    for member in members:
        _add_member_weight(member, weight_per_unit(units, member), coefficients)


def refuse_missing_density(units: Units, members: list[dict], weighed_cases: list):
    """Raise Ifc2CAError naming each material that states no MassDensity and its members, as the load cases that
    include self-weight (weighed_cases) cannot be worked out without their weight."""
    missing = {}
    for member in members:
        if member["geometry_type"] == "Face" and not member["Thickness"]:
            continue
        if member["material"] is not None and not density(units, member["material"]):
            missing.setdefault(member["material"], []).append(message_name(member["ref_id"], member.get("Name")))
    if not missing:
        return
    cases = ", ".join(lc.Name or f"#{lc.id()}" for lc in weighed_cases)
    lines = [
        f"Load case(s) {cases} include self-weight, and {len(missing)} material(s) state no MassDensity, so their "
        "members' weight cannot be worked out. Give each a MassDensity:",
        *(f"{message_name(ref_id(m), m.Name)}: {', '.join(names)}" for m, names in missing.items()),
    ]
    raise Ifc2CAError("\n".join(lines))


def _add_member_weight(member: dict, weight: float, coefficients: list):
    """Add a member's weight per length or area along each load case's self-weight coefficients to its forces."""
    if member["loads"] is None:
        member["loads"] = empty_loads(member["geometry_type"], len(coefficients))
    loads = member["loads"]
    for key in FORCES:
        if key not in loads["loadsLC"]:
            loads["loadsLC"][key] = np.zeros(len(coefficients))
            loads["loadsCOMB"][key] = None
    for iLC, c in enumerate(coefficients):
        if c is None:
            continue
        for axis, key in enumerate(FORCES):
            loads["loadsLC"][key][iLC] += weight * c[axis]
    drop_zero_components(loads)


def combine(factors, values) -> float:
    """Sum of each factor times its value, as the float nearest to the exact sum.

    The sum is exact, in decimal, from the shortest decimal form of each number, so the written value
    does not depend on how the platform sums floating-point numbers.
    """
    total = Decimal(0)
    for factor, value in zip(factors, values):
        total = _EXACT.add(total, _EXACT.multiply(Decimal(repr(float(factor))), Decimal(repr(float(value)))))
    return float(total)


def combination_factors(
    ifc_file: ifcopenshell.file, combination: ifcopenshell.entity_instance, load_case_ids: list[int]
) -> np.ndarray:
    """The factor of each load case in a load combination, times the combination's coefficient: its
    IfcRelAssignsToGroupByFactor's factor, or 1 where it is grouped without one, 0 where it is not grouped."""
    comb_coeff = coefficient(combination)
    comb_factors = np.zeros(len(load_case_ids))
    for assignment in combination_assignments(ifc_file, combination):
        factor = assignment.Factor if assignment.is_a("IfcRelAssignsToGroupByFactor") else 1.0
        for group in assignment.RelatedObjects:
            if group.id() in load_case_ids:
                comb_factors[load_case_ids.index(group.id())] += factor * comb_coeff
    return comb_factors


def add_combination_loads(ifc_file: ifcopenshell.file, items: list[dict], combinations: list, load_case_ids: list):
    """Fill each item's loads per load combination (loadsCOMB), each component the sum of its load cases' by the
    combination's factors (combine)."""
    for item in items:
        if item["loads"] is not None:
            for key in item["loads"]["loadsCOMB"]:
                item["loads"]["loadsCOMB"][key] = np.zeros(len(combinations))

    for iComb, comb in enumerate(combinations):
        comb_factors = combination_factors(ifc_file, comb, load_case_ids)
        for item in items:
            if item["loads"] is None:
                continue
            for key, load in item["loads"]["loadsLC"].items():
                item["loads"]["loadsCOMB"][key][iComb] = combine(comb_factors, load)


def load_totals(units: Units, items: list[dict], load_cases: list) -> list[np.ndarray]:
    """The resultant of each load case as the IFC model states it: forces FX FY FZ and moments MX MY MZ about
    the global origin, in global axes and SI units, read from the IFC apart from the conversion (item_loads), so
    that a load lost or changed between the two shows when they are compared. items are the parsed members and
    connections of the model; actions on other items are not counted, nor actions in no load group or load case.

    A point load counts at its point, a line load as its intensity times the length of its member, or the
    member's length projected along the load where the action says PROJECTED_LENGTH, at the member's middle, and
    a planar load as its intensity times the area of its surface, or its area projected along the load, at the
    surface's centroid. Local loads are turned to global axes with the item's axes."""
    by_id = {item["id"]: item for item in items}
    totals = []
    for load_case in load_cases:
        total = _actions_total(units, by_id, load_case)
        coefficients = self_weight_coefficients(load_case)
        if coefficients is not None:
            for item in items:
                if item["type"] in ("IfcStructuralCurveMember", "IfcStructuralSurfaceMember"):
                    total += self_weight_resultant(units, item, coefficients)
        totals.append(total)
    return totals


def _case_actions(load_case: ifcopenshell.entity_instance) -> list[tuple[list, float]]:
    """The actions of a load case with the coefficient of their group: those of each of its load groups, then those
    grouped into the case directly, with 1."""
    direct = [
        item for rel in load_case.IsGroupedBy or [] for item in rel.RelatedObjects if item.is_a("IfcStructuralAction")
    ]
    groups = [(group_actions(group), coefficient(group)) for group in case_load_groups(load_case)]
    return groups + [(direct, 1.0)]


def _actions_total(units: Units, by_id: dict, load_case: ifcopenshell.entity_instance) -> np.ndarray:
    """The resultant of the actions of a load case on the items given by id (load_totals)."""
    case_coeff = coefficient(load_case)
    total = np.zeros(6)
    for actions, group_coeff in _case_actions(load_case):
        for action in actions:
            rels = action.AssignedToStructuralItem
            item = by_id.get(rels[0].RelatingElement.id()) if rels else None
            if item is None:
                continue
            resultant = action_resultant(units, action, item)
            if resultant is None:
                logger.warning("Load conversion: %s is not counted in the IFC totals", ref_id(action))
                continue
            total += case_coeff * group_coeff * resultant
    return total


def _polygon(geometry: np.ndarray) -> tuple[float, np.ndarray, np.ndarray]:
    """The area, the unit normal and the centroid of a planar polygon, from a fan of triangles."""
    first = geometry[0]
    fan = [np.cross(a - first, b - first) / 2 for a, b in zip(geometry[1:-1], geometry[2:])]
    area_vector = np.sum(fan, axis=0)
    area = float(np.linalg.norm(area_vector))
    normal = area_vector / area
    weights = [float(t @ normal) for t in fan]
    centres = [(first + a + b) / 3 for a, b in zip(geometry[1:-1], geometry[2:])]
    return area, normal, sum(w * c for w, c in zip(weights, centres)) / sum(weights)


def self_weight_resultant(units: Units, member: dict, coefficients: np.ndarray) -> np.ndarray:
    """The self-weight of one member as the IFC states it: its weight per length or area times its length or
    area, along the coefficients, at its middle or centroid; force and moment about the global origin."""
    geometry = np.asarray(member["geometry"], dtype=float)
    if member["geometry_type"] == "Edge":
        size = float(np.linalg.norm(geometry[1] - geometry[0]))
        where = geometry.mean(axis=0)
    else:
        size, _, where = _polygon(geometry)
    force = weight_per_unit(units, member) * size * coefficients
    return np.concatenate([force, np.cross(where, force)])


def combination_total(combination: ifcopenshell.entity_instance, load_cases: list, case_totals: list) -> np.ndarray:
    """The resultant of a load combination: its load cases' totals by their factors and its coefficient."""
    coeff = coefficient(combination)
    total = np.zeros(6)
    for rel in combination.IsGroupedBy or []:
        factor = rel.Factor if rel.is_a("IfcRelAssignsToGroupByFactor") else 1.0
        for case in rel.RelatedObjects:
            if case in load_cases:
                total += coeff * factor * case_totals[load_cases.index(case)]
    return total


def _seen_share(direction: np.ndarray, share) -> float:
    """The share of a length or area seen from the direction of a load: sin for a line, |cos| for a plane."""
    length = np.linalg.norm(direction)
    return 1.0 if length == 0.0 else share(direction / length)


def action_resultant(units: Units, action: ifcopenshell.entity_instance, item: dict) -> np.ndarray | None:
    """The force and the moment about the global origin of one action, or None for a load not counted."""
    load = action.AppliedLoad
    axes = np.asarray(item["orientation"], dtype=float)  # rows: the item's x, y and z in global axes
    local = action.GlobalOrLocal == "LOCAL_COORDS"
    projected = getattr(action, "ProjectedOrTrue", None) == "PROJECTED_LENGTH" and not local

    si = units.attributes(load)

    def vector(names):
        values = np.array([si.get(name) or 0.0 for name in names], dtype=float)
        return axes.T @ values if local else values

    geometry = np.asarray(item["geometry"], dtype=float)
    if load.is_a("IfcStructuralLoadSingleForce") and action.is_a("IfcStructuralPointAction"):
        # A point action on a member is refused before the totals are read (refuse_unsupported_action).
        if item["geometry_type"] != "Vertex":
            return None
        force, moment, where = vector(SINGLE_FORCE[:3]), vector(SINGLE_FORCE[3:]), geometry
    elif load.is_a("IfcStructuralLoadLinearForce") and item["geometry_type"] == "Edge":
        force, moment, where = _line_total(geometry, vector(LINEAR_FORCE[:3]), vector(LINEAR_FORCE[3:]), projected)
    elif load.is_a("IfcStructuralLoadPlanarForce") and item["geometry_type"] == "Face":
        force, moment, where = _planar_total(geometry, vector(PLANAR_FORCE), projected)
    else:
        return None
    return np.concatenate([force, moment + np.cross(where, force)])


def _line_total(geometry: np.ndarray, force: np.ndarray, moment: np.ndarray, projected: bool) -> tuple:
    """The force and the moment of a load per length over its member's length, or the length projected along the
    load, and the member's middle, where they act."""
    edge = geometry[1] - geometry[0]
    length = float(np.linalg.norm(edge))
    tangent = edge / length

    def sine(unit):
        return float(np.sqrt(max(0.0, 1.0 - float(unit @ tangent) ** 2)))

    force = force * length * (_seen_share(force, sine) if projected else 1.0)
    moment = moment * length * (_seen_share(moment, sine) if projected else 1.0)
    return force, moment, geometry.mean(axis=0)


def _planar_total(geometry: np.ndarray, force: np.ndarray, projected: bool) -> tuple:
    """The force of a load per area over its surface's area, or the area projected along the load, no moment, and
    the surface's centroid, where it acts."""
    area, normal, centroid = _polygon(geometry)
    force = force * area * (_seen_share(force, lambda unit: abs(float(unit @ normal))) if projected else 1.0)
    return force, np.zeros(3), centroid
