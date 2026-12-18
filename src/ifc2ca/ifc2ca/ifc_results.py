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

"""The results an IFC file holds for an analysis model, read back as Ifc2CA.parse_model_results gives them: the
result groups of its result cases, and the reactions of its members and connections in them."""

from __future__ import annotations

import ifcopenshell
import ifcopenshell.util.element

from .units import Units


def result_group(reaction: ifcopenshell.entity_instance) -> ifcopenshell.entity_instance | None:
    """The result group a reaction is assigned to, or None."""
    if reaction.HasAssignments is None:
        return None
    result_groups = [
        item.RelatingGroup for item in reaction.HasAssignments if item.RelatingGroup.is_a("IfcStructuralResultGroup")
    ]
    if len(result_groups):
        return result_groups[0]
    return None


def group_reactions(group: ifcopenshell.entity_instance) -> list:
    """The reactions a result group groups."""
    return [item for item in ifcopenshell.util.element.get_grouped_by(group) if item.is_a("IfcStructuralReaction")]


def item_reactions(item: ifcopenshell.entity_instance, result_group_ids: list[int] | None = None) -> list:
    """The reactions assigned to a member or connection: all of them, or those in the given result groups."""
    reactions = [
        reaction.RelatedStructuralActivity
        for reaction in item.AssignedStructuralActivity
        if reaction.RelatedStructuralActivity.is_a("IfcStructuralReaction")
    ]
    if result_group_ids is None:
        return reactions
    return [reaction for reaction in reactions if result_group(reaction).id() in result_group_ids]


def item_results(units: Units, item: ifcopenshell.entity_instance, result_group_ids: list[int]) -> list | None:
    """The reactions of a member or connection in the given result groups, each in SI units with the GlobalId of
    its result group and its result_type (_add_result_type). None where it has none."""
    reactions = item_reactions(item, result_group_ids)
    if not len(reactions):
        return None
    result_groups = [result_group(r) for r in reactions]
    reactions = [units.info(r) for r in reactions]
    for i, r in enumerate(reactions):
        r["result_group"] = result_groups[i].GlobalId
    for r in reactions:
        _add_result_type(r, item.is_a("IfcStructuralMember"))
    return reactions


def _add_result_type(reaction: dict, to_member: bool):
    """Set a reaction's result_type from the one kind of load its load configuration holds: GLOBAL_DISPLACEMENT
    for displacements, and for forces INTERNAL_FORCE on a member or REACTION_FORCE on a connection. None for any
    other reaction."""
    if reaction["AppliedLoad"] and reaction["AppliedLoad"]["type"] == "IfcStructuralLoadConfiguration":
        load_types = set([load["type"] for load in reaction["AppliedLoad"]["Values"]])
        if len(load_types) == 1:
            load_type = load_types.pop()
            if load_type == "IfcStructuralLoadSingleDisplacement":
                reaction["result_type"] = "GLOBAL_DISPLACEMENT"
            elif load_type in ["IfcStructuralLoadSingleForce", "IfcStructuralLoadLinearForce"]:
                reaction["result_type"] = "INTERNAL_FORCE" if to_member else "REACTION_FORCE"
            return
    reaction["result_type"] = None


def case_result_groups(result_case: ifcopenshell.entity_instance) -> list:
    """The result groups a result case groups."""
    return [
        item for item in ifcopenshell.util.element.get_grouped_by(result_case) if item.is_a("IfcStructuralResultGroup")
    ]


def result_group_ids(result_groups: list, result_type: str) -> list[int]:
    """The ids of the result groups of a result type: every group for ALL, or those whose ObjectType is the
    result type, INTERNAL_FORCE or GLOBAL_DISPLACEMENT."""
    if result_type == "ALL":
        return [group.id() for group in result_groups]
    if result_type in ["INTERNAL_FORCE", "GLOBAL_DISPLACEMENT"]:
        return [group.id() for group in result_groups if group.ObjectType == result_type]
    raise ValueError(
        f"Unknown result_type {result_type!r}. Expected 'ALL', 'INTERNAL_FORCE', or 'GLOBAL_DISPLACEMENT'."
    )
