# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2021 Dion Moult <dion@thinkmoult.com>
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

from __future__ import annotations

from typing import TYPE_CHECKING, Union

if TYPE_CHECKING:
    import ifcopenshell

    import bonsai.tool as tool


def add_structural_analysis_model(
    ifc: type[tool.Ifc], structural: type[tool.Structural]
) -> ifcopenshell.entity_instance:
    result = ifc.run("structural.add_structural_analysis_model")
    structural.set_current_structural_analysis_model(result)
    structural.load_structural_analysis_models()
    structural.ensure_representation_contexts()
    return result


def assign_structural_analysis_model(
    ifc: type[tool.Ifc],
    products: list[ifcopenshell.entity_instance],
    structural_analysis_model: ifcopenshell.entity_instance,
) -> None:
    ifc.run(
        "structural.assign_structural_analysis_model",
        products=products,
        structural_analysis_model=structural_analysis_model,
    )


def assign_to_building(
    ifc: type[tool.Ifc],
    structural_analysis_model: ifcopenshell.entity_instance,
    building: ifcopenshell.entity_instance,
) -> None:
    ifc.run("structural.assign_to_building", structural_analysis_model=structural_analysis_model, building=building)


def assign_building_elements(
    ifc: type[tool.Ifc],
    structural: type[tool.Structural],
    member: ifcopenshell.entity_instance,
    elements: list[ifcopenshell.entity_instance],
) -> None:
    linked = structural.get_building_elements(member)
    for element in elements:
        if element not in linked:
            ifc.run("structural.assign_product", relating_product=member, related_object=element)


def unassign_building_element(
    ifc: type[tool.Ifc],
    member: ifcopenshell.entity_instance,
    element: ifcopenshell.entity_instance,
) -> None:
    # IFC gives the link no direction, and files link them either way round: undo both.
    ifc.run("structural.unassign_product", relating_product=member, related_object=element)
    ifc.run("structural.unassign_product", relating_product=element, related_object=member)


def unassign_from_building(
    ifc: type[tool.Ifc],
    structural_analysis_model: ifcopenshell.entity_instance,
    building: ifcopenshell.entity_instance,
) -> None:
    ifc.run("structural.unassign_from_building", structural_analysis_model=structural_analysis_model, building=building)


def assign_group_to_model(
    ifc: type[tool.Ifc],
    structural_analysis_model: ifcopenshell.entity_instance,
    group: ifcopenshell.entity_instance,
) -> None:
    ifc.run("group.assign_group", products=[group], group=structural_analysis_model)


def unassign_group_from_model(
    ifc: type[tool.Ifc],
    structural_analysis_model: ifcopenshell.entity_instance,
    group: ifcopenshell.entity_instance,
) -> None:
    ifc.run("group.unassign_group", products=[group], group=structural_analysis_model)


def assign_group_to_load_combination(
    ifc: type[tool.Ifc],
    load_combination: ifcopenshell.entity_instance,
    group: ifcopenshell.entity_instance,
) -> None:
    ifc.run("group.assign_group", products=[group], group=load_combination)


def unassign_group_from_load_combination(
    ifc: type[tool.Ifc],
    load_combination: ifcopenshell.entity_instance,
    group: ifcopenshell.entity_instance,
) -> None:
    ifc.run("group.unassign_group", products=[group], group=load_combination)


def disable_editing_structural_analysis_model(structural: type[tool.Structural]) -> None:
    structural.disable_editing_structural_analysis_model()


def disable_structural_analysis_model_editing_ui(structural: type[tool.Structural]) -> None:
    structural.disable_structural_analysis_model_editing_ui()


def edit_structural_analysis_model(ifc: type[tool.Ifc], structural: type[tool.Structural]) -> None:
    attributes = structural.get_structural_analysis_model_attributes()
    ifc.run(
        "structural.edit_structural_analysis_model",
        structural_analysis_model=structural.get_active_structural_analysis_model(),
        attributes=attributes,
    )
    structural.load_structural_analysis_models()
    structural.disable_editing_structural_analysis_model()


def enable_editing_structural_analysis_model(structural: type[tool.Structural], model: Union[int, None]) -> None:
    structural.enable_editing_structural_analysis_model(model)


def enable_structural_analysis_model_editing_ui(structural: type[tool.Structural]) -> None:
    structural.enable_structural_analysis_model_editing_ui()


def load_structural_analysis_model_attributes(structural: type[tool.Structural], model: Union[int, None]) -> None:
    data = structural.get_ifc_structural_analysis_model_attributes(model)
    if data is None:
        return
    structural.load_structural_analysis_model_attributes(data)


def load_structural_analysis_models(structural: type[tool.Structural]) -> None:
    structural.load_structural_analysis_models()
    structural.enable_structural_analysis_model_editing_ui()
    # structural.disable_editing_structural_analysis_model()


def remove_structural_analysis_model(ifc: type[tool.Ifc], structural: type[tool.Structural], model: int) -> None:
    ifc.run(
        "structural.remove_structural_analysis_model",
        structural_analysis_model=ifc.get().by_id(model),
    )
    structural.load_structural_analysis_models()


def unassign_structural_analysis_model(
    ifc: type[tool.Ifc],
    products: list[ifcopenshell.entity_instance],
    structural_analysis_model: ifcopenshell.entity_instance,
) -> None:
    ifc.run(
        "structural.unassign_structural_analysis_model",
        products=products,
        structural_analysis_model=structural_analysis_model,
    )
