# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2020, 2021 Dion Moult <dion@thinkmoult.com>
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

from math import radians
from typing import TYPE_CHECKING, Union

import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)
from bpy.types import PropertyGroup

import bonsai.tool as tool
from bonsai.bim.module.structural.data import (
    BoundaryConditionsData,
    LoadGroupDecorationData,
    StructuralAnalysisModelsData,
    StructuralLoadCasesData,
    StructuralLoadCombinationsData,
    StructuralLoadsData,
)
from bonsai.bim.prop import Attribute


def get_load_groups_to_show(self: "BIMStructuralProperties", context: bpy.types.Context) -> list[tuple[str, str, str]]:
    if not LoadGroupDecorationData.is_loaded:
        LoadGroupDecorationData.load()
    return LoadGroupDecorationData.data["load_groups_to_show"]


def update_unused_loads_only(self: "BIMStructuralProperties", context: bpy.types.Context) -> None:
    bpy.ops.bim.load_structural_loads()


def update_active_structural_load_index(self: "BIMStructuralProperties", context: bpy.types.Context) -> None:
    if not 0 <= self.active_structural_load_index < len(self.structural_loads):
        return
    item = self.structural_loads[self.active_structural_load_index]
    try:
        load = tool.Ifc.get().by_id(item.ifc_definition_id)
    except RuntimeError:
        return
    tool.Structural.select_load_items(load)


def get_buildings(self: "BIMStructuralProperties", context: bpy.types.Context) -> list[tuple[str, str, str]]:
    if not StructuralAnalysisModelsData.is_loaded:
        StructuralAnalysisModelsData.load()
    index = self.active_structural_analysis_model_index
    if not 0 <= index < len(self.structural_analysis_models):
        return []
    model_id = self.structural_analysis_models[index].ifc_definition_id
    return StructuralAnalysisModelsData.data["unserved_buildings"].get(model_id, [])


def get_groups(self: "BIMStructuralProperties", context: bpy.types.Context) -> list[tuple[str, str, str]]:
    if not StructuralAnalysisModelsData.is_loaded:
        StructuralAnalysisModelsData.load()
    index = self.active_structural_analysis_model_index
    if not 0 <= index < len(self.structural_analysis_models):
        return []
    model_id = self.structural_analysis_models[index].ifc_definition_id
    return StructuralAnalysisModelsData.data["groups_not_in_model"].get(model_id, [])


def get_load_combination_groups(
    self: "BIMStructuralProperties", context: bpy.types.Context
) -> list[tuple[str, str, str]]:
    if not StructuralLoadCombinationsData.is_loaded:
        StructuralLoadCombinationsData.load()
    combination = next(
        (
            c
            for c in StructuralLoadCombinationsData.data["load_combinations"]
            if c["id"] == self.active_load_combination_id
        ),
        None,
    )
    if not combination:
        return []
    return [
        (str(group_id), name, "")
        for group_id, name in StructuralLoadCombinationsData.data["groups"]
        if group_id not in combination["group_ids"]
    ]


STRUCTURAL_ITEM_CLASSES = (
    ("IfcStructuralCurveMember", "Curve Member", "A beam, column or brace, drawn as an edge"),
    ("IfcStructuralSurfaceMember", "Surface Member", "A slab, wall or shell, drawn as a face"),
    ("IfcStructuralPointConnection", "Point Connection", "A support or joint at a vertex"),
    ("IfcStructuralCurveConnection", "Curve Connection", "A line support or joint along an edge"),
    ("IfcStructuralSurfaceConnection", "Surface Connection", "A support over a face"),
)

structural_item_predefined_types_enum: list[tuple[str, str, str]] = []


def get_structural_item_predefined_types(
    self: "BIMStructuralProperties", context: bpy.types.Context
) -> list[tuple[str, str, str]]:
    global structural_item_predefined_types_enum
    # Blender needs the strings of a dynamic enum kept alive, so the list is kept at module level.
    structural_item_predefined_types_enum = [
        (t, t, "") for t in tool.Structural.get_structural_item_predefined_types(self.structural_item_class)
    ]
    return structural_item_predefined_types_enum


def update_structural_item_class(self: "BIMStructuralProperties", context: bpy.types.Context) -> None:
    if enum := get_structural_item_predefined_types(self, context):
        self.structural_item_predefined_type = enum[0][0]


def update_activity_type(self: "BIMStructuralProperties", context: bpy.types.Context) -> None:
    LoadGroupDecorationData.is_loaded = False


def update_show_loads(self: "BIMStructuralProperties", context: bpy.types.Context) -> None:
    from bonsai.bim.module.structural.decorator import show_loads

    if self.show_loads:
        # Loads are drawn only on structural items that are shown, and those are hidden when a file is loaded.
        tool.Structural.set_structural_items_visibility(True)
    show_loads(self.show_loads)


def update_loads_display(self: "BIMStructuralProperties", context: bpy.types.Context) -> None:
    from bonsai.bim.module.structural.decorator import LoadsDecorator

    if LoadsDecorator.is_installed:
        LoadsDecorator.update()
        tool.Blender.update_all_viewports(context)


def get_applicable_structural_load_types(
    self: "BIMStructuralProperties", context: bpy.types.Context
) -> list[tuple[str, str, str]]:
    if not StructuralLoadCasesData.is_loaded:
        StructuralLoadCasesData.load()
    # Recomputed on every call so the choices follow the current selection.
    StructuralLoadCasesData.data["applicable_structural_load_types"] = (
        StructuralLoadCasesData.applicable_structural_load_types()
    )
    return StructuralLoadCasesData.data["applicable_structural_load_types"]


def updateApplicableStructuralLoadTypes(self: "BIMStructuralProperties", context: bpy.types.Context) -> None:
    StructuralLoadCasesData.data["applicable_structural_loads"] = StructuralLoadCasesData.applicable_structural_loads()


def get_applicable_structural_loads(
    self: "BIMStructuralProperties", context: bpy.types.Context
) -> list[tuple[str, str, str]]:
    if not StructuralLoadCasesData.is_loaded:
        StructuralLoadCasesData.load()
    return StructuralLoadCasesData.data["applicable_structural_loads"]


def get_structural_load_types(
    self: "BIMStructuralProperties", context: bpy.types.Context
) -> list[tuple[str, str, str]]:
    if not StructuralLoadsData.is_loaded:
        StructuralLoadsData.load()
    return StructuralLoadsData.data["structural_load_types"]


def get_boundary_condition_types(
    self: "BIMStructuralProperties", context: bpy.types.Context
) -> list[tuple[str, str, str]]:
    if not BoundaryConditionsData.is_loaded:
        BoundaryConditionsData.load()
    return BoundaryConditionsData.data["boundary_condition_types"]


def updateAxisAngle(self: "BIMObjectStructuralProperties", context: bpy.types.Context) -> None:
    if not self.axis_empty:
        return
    obj = context.active_object
    assert obj and isinstance(obj.data, bpy.types.Mesh)
    # Rolled about the item's own edge from its default axes, wherever the item is placed.
    self.axis_empty.matrix_world = tool.Structural.get_item_axes(obj, self.axis_angle)


def updateConnectionCS(self: "BIMObjectStructuralProperties", context: bpy.types.Context) -> None:
    if not self.ccs_empty:
        return
    obj = context.active_object
    assert obj and isinstance(obj.data, bpy.types.Mesh)
    empty = self.ccs_empty
    empty.location = obj.data.vertices[0].co
    empty.rotation_mode = "XYZ"
    empty.rotation_euler[0] = radians(self.ccs_x_angle)
    empty.rotation_euler[1] = radians(self.ccs_y_angle)
    empty.rotation_euler[2] = radians(self.ccs_z_angle)


class StructuralAnalysisModel(PropertyGroup):
    name: StringProperty(name="Name")
    ifc_definition_id: IntProperty(name="IFC Definition ID")

    if TYPE_CHECKING:
        ifc_definition_id: int


class StructuralActivity(PropertyGroup):
    name: StringProperty(name="Name")
    applied_load_class: StringProperty(name="Applied Load Class")
    ifc_definition_id: IntProperty(name="IFC Definition ID")

    if TYPE_CHECKING:
        applied_load_class: str
        ifc_definition_id: int


class StructuralLoad(PropertyGroup):
    name: StringProperty(name="Name")
    ifc_definition_id: IntProperty(name="IFC Definition ID")
    number_of_inverse_references: IntProperty(name="Number of Inverse References")

    if TYPE_CHECKING:
        ifc_definition_id: int
        number_of_inverse_references: int


class BoundaryCondition(PropertyGroup):
    name: StringProperty(name="Name")
    ifc_definition_id: IntProperty(name="IFC Definition ID")
    number_of_inverse_references: IntProperty(name="Number of Inverse References")

    if TYPE_CHECKING:
        ifc_definition_id: int
        number_of_inverse_references: int


class StructuralLoadCombinationFactor(PropertyGroup):
    name: StringProperty(name="Name")
    ifc_definition_id: IntProperty(name="IFC Definition ID")
    is_included: BoolProperty(name="Included", description="Include this load case in the load combination")
    factor: FloatProperty(name="Factor", description="The factor this load case is multiplied by", default=1.0)

    if TYPE_CHECKING:
        ifc_definition_id: int
        is_included: bool
        factor: float


class BIMStructuralProperties(PropertyGroup):
    structural_analysis_model_attributes: CollectionProperty(
        name="Structural Analysis Model Attributes", type=Attribute
    )
    is_editing: BoolProperty(name="Is Editing", default=False)
    structural_analysis_models: CollectionProperty(name="Structural Analysis Models", type=StructuralAnalysisModel)
    active_structural_analysis_model_index: IntProperty(name="Active Structural Analysis Model Index")
    active_structural_analysis_model_id: IntProperty(name="Active Structural Analysis Model Id")
    current_structural_analysis_model_id: IntProperty(name="Current Structural Analysis Model Id")
    structural_item_class: EnumProperty(
        items=STRUCTURAL_ITEM_CLASSES,
        name="Structural Item Class",
        description="The class of structural item the Structural Tool adds",
        update=update_structural_item_class,
    )
    structural_item_predefined_type: EnumProperty(
        items=get_structural_item_predefined_types,
        name="Structural Item Predefined Type",
        description="The predefined type of the structural item the Structural Tool adds",
    )
    building: EnumProperty(items=get_buildings, name="Building")
    group: EnumProperty(items=get_groups, name="Group")
    load_combination_group: EnumProperty(items=get_load_combination_groups, name="Group")
    load_case_attributes: CollectionProperty(name="Load Case Attributes", type=Attribute)
    load_case_has_self_weight: BoolProperty(name="Include Self-Weight", default=False)
    load_case_self_weight: FloatVectorProperty(
        name="Self-Weight Coefficients",
        size=3,
        default=(0.0, 0.0, -1.0),
        description="Self-weight coefficients (X, Y, Z) in the analysis model's axes",
    )
    active_load_case_id: IntProperty(name="Active Load Case Id")
    load_group_editing_type: StringProperty(name="Load Group Editing Type")
    load_combination_attributes: CollectionProperty(name="Load Combination Attributes", type=Attribute)
    active_load_combination_id: IntProperty(name="Active Load Combination Id")
    load_combination_factors: CollectionProperty(name="Load Combination Factors", type=StructuralLoadCombinationFactor)
    # load_group_attributes: CollectionProperty(name="Load Group Attributes", type=Attribute)
    active_load_group_id: IntProperty(name="Active Load Group Id")
    applicable_structural_load_types: EnumProperty(
        items=get_applicable_structural_load_types,
        name="Applicable Structural Load Types",
        update=updateApplicableStructuralLoadTypes,
    )
    applicable_structural_loads: EnumProperty(items=get_applicable_structural_loads, name="Applicable Structural Loads")
    # How a line or area load chosen in the picker is applied: kept on each applied load, not on the load.
    apply_load_axes: EnumProperty(
        name="Axes",
        description="The axes the components of the load are taken in, on each member it is applied to",
        items=[
            ("GLOBAL_COORDS", "Global", "The project's axes: Z is vertical"),
            (
                "LOCAL_COORDS",
                "Local",
                "The member's own axes: for a surface member Z is normal to its surface, "
                "for a curve member X runs along it and Z follows its Axis",
            ),
        ],
    )
    apply_load_projected: BoolProperty(
        name="Per Projected Length",
        description="Apply the load per length or area of the member projected across its direction, as snow on a "
        "rafter or a pitched roof is given per horizontal length or plan area, instead of per true length or area "
        "of the member. Global axes only",
    )
    load_group_activities: CollectionProperty(name="Load Group Activities", type=StructuralActivity)
    active_load_group_activity_index: IntProperty(name="Active Load Group Activity Index")

    structural_loads: CollectionProperty(name="Structural Loads", type=StructuralLoad)
    active_structural_load_index: IntProperty(
        name="Active Structural Load Index", update=update_active_structural_load_index
    )
    active_structural_load_id: IntProperty(name="Active Structural Load Id")
    is_editing_loads: BoolProperty(name="Is Editing Loads", default=False)
    structural_load_types: EnumProperty(items=get_structural_load_types, name="Structural Load Types")
    structural_load_attributes: CollectionProperty(name="Structural Load Attributes", type=Attribute)
    filtered_structural_loads: BoolProperty(name="Filtered Structural Loads", default=False)
    show_unused_loads_only: BoolProperty(
        name="Unused Only",
        description="Only list load definitions that are not applied in any load case or load group",
        default=False,
        update=update_unused_loads_only,
    )

    boundary_conditions: CollectionProperty(name="Boundary Conditions", type=BoundaryCondition)
    active_boundary_condition_index: IntProperty(name="Active Boundary Condition Index")
    active_boundary_condition_id: IntProperty(name="Active Boundary Condition Id")
    is_editing_boundary_conditions: BoolProperty(name="Is Editing Boundary Conditions", default=False)
    boundary_condition_types: EnumProperty(items=get_boundary_condition_types, name="Boundary Condition Types")
    boundary_condition_attributes: CollectionProperty(name="Boundary Condition Attributes", type=Attribute)
    filtered_boundary_conditions: BoolProperty(name="Filtered Boundary Conditions", default=False)

    show_loads: BoolProperty(
        name="Structural Loads",
        description="Show the loads on visible structural items in the viewport. Click a load to edit it",
        default=False,
        update=update_show_loads,
    )
    update_load_repr: BoolProperty(name="Update Load Representation", default=False)
    enable_repr_auto_update: BoolProperty(name="Auto Update", default=False)
    reference_frame: EnumProperty(
        items=[
            ("GLOBAL_COORDS", "Global", "Show loads in global reference frame"),
            ("LOCAL_COORDS", "Local", "Show loads in local reference frame"),
        ],
        name="Reference Frame",
        update=update_loads_display,
    )
    activity_type: EnumProperty(
        items=[
            ("Action", "Actions", "Show actions loads"),
            ("External Reaction", "External Reactions", "Show reactions on boundary conditions"),
            ("Internal Reactions", "Internal Reactions", "Show internal reactions on members"),
        ],
        name="Activity Type",
        update=update_activity_type,
    )
    load_group_to_show: EnumProperty(items=get_load_groups_to_show, name="Load Case", update=update_loads_display)
    force_display: EnumProperty(
        items=[
            (
                "BOTH",
                "Both",
                "Point forces at a point: the resultant of their sum, with its X, Y and Z components. "
                "Line loads: each force on its own, along its direction",
            ),
            (
                "RESULTANT",
                "Resultant",
                "Point forces at a point: only the resultant of their sum. "
                "Line loads: each force on its own, along its direction",
            ),
            (
                "COMPONENTS",
                "Components",
                "Point forces at a point: only the X, Y and Z components of their sum. "
                "Line loads on a member: forces added up along each axis",
            ),
        ],
        name="Forces",
        description="How point forces and line loads are drawn",
        default="BOTH",
        update=update_loads_display,
    )
    force_decimals: IntProperty(
        name="Force Decimals",
        description="Decimal places of force and moment values shown with loads",
        default=2,
        min=0,
        max=8,
        update=update_loads_display,
    )
    angle_decimals: IntProperty(
        name="Angle Decimals",
        description="Decimal places of angles shown with loads",
        default=2,
        min=0,
        max=8,
        update=update_loads_display,
    )
    arrow_thickness: FloatProperty(
        name="Arrow Thickness",
        description="Scale point force arrows' shafts and heads together",
        default=1.0,
        min=0.25,
        max=5.0,
        step=10,
        update=update_loads_display,
    )
    label_size: FloatProperty(
        name="Label Size",
        description="Scale the labels of shown loads",
        default=1.0,
        min=0.5,
        max=4.0,
        step=10,
        update=update_loads_display,
    )
    force_scale: FloatProperty(
        name="Force Scale",
        description="Force per unit length to draw point forces to scale. Zero fits them automatically",
        min=0,
        update=update_loads_display,
    )
    imperfection_scale: FloatProperty(
        name="Imperfection Scale",
        description=(
            "How many times their size to draw the sway and bows a load combination is analysed to second order "
            "with. Zero fits them automatically"
        ),
        min=0,
        update=update_loads_display,
    )

    if TYPE_CHECKING:
        structural_analysis_model_attributes: bpy.types.bpy_prop_collection_idprop[Attribute]
        is_editing: bool
        structural_analysis_models: bpy.types.bpy_prop_collection_idprop[StructuralAnalysisModel]
        active_structural_analysis_model_index: int
        active_structural_analysis_model_id: int
        current_structural_analysis_model_id: int
        building: str
        group: str
        load_combination_group: str
        load_case_attributes: bpy.types.bpy_prop_collection_idprop[Attribute]
        load_case_has_self_weight: bool
        load_case_self_weight: tuple[float, float, float]
        active_load_case_id: int
        load_group_editing_type: str
        load_combination_attributes: bpy.types.bpy_prop_collection_idprop[Attribute]
        active_load_combination_id: int
        load_combination_factors: bpy.types.bpy_prop_collection_idprop[StructuralLoadCombinationFactor]
        active_load_group_id: int
        applicable_structural_load_types: str
        applicable_structural_loads: str
        apply_load_axes: str
        apply_load_projected: bool
        load_group_activities: bpy.types.bpy_prop_collection_idprop[StructuralActivity]
        active_load_group_activity_index: int

        structural_loads: bpy.types.bpy_prop_collection_idprop[StructuralLoad]
        active_structural_load_index: int
        active_structural_load_id: int
        is_editing_loads: bool
        structural_load_types: str
        structural_load_attributes: bpy.types.bpy_prop_collection_idprop[Attribute]
        filtered_structural_loads: bool
        show_unused_loads_only: bool

        boundary_conditions: bpy.types.bpy_prop_collection_idprop[BoundaryCondition]
        active_boundary_condition_index: int
        active_boundary_condition_id: int
        is_editing_boundary_conditions: bool
        boundary_condition_types: str
        boundary_condition_attributes: bpy.types.bpy_prop_collection_idprop[Attribute]
        filtered_boundary_conditions: bool

        show_loads: bool
        update_load_repr: bool
        enable_repr_auto_update: bool
        reference_frame: str
        activity_type: str
        load_group_to_show: str
        force_display: str
        force_scale: float
        imperfection_scale: float
        force_decimals: int
        angle_decimals: int
        arrow_thickness: float
        label_size: float

    @property
    def active_structural_analysis_model(self) -> StructuralAnalysisModel | None:
        """The model highlighted in the list of analysis models."""
        return tool.Blender.get_active_uilist_element(
            self.structural_analysis_models, self.active_structural_analysis_model_index
        )


class BIMObjectStructuralProperties(PropertyGroup):
    boundary_condition_attributes: CollectionProperty(name="Boundary Condition Attributes", type=Attribute)
    active_boundary_condition: IntProperty(name="Active Boundary Condition")
    active_connects_structural_member: IntProperty(name="Active Connects Structural Member")
    relating_structural_member: PointerProperty(name="Relating Structural Member", type=bpy.types.Object)
    is_editing_axis: BoolProperty(name="Is Editing Axis", default=False)
    axis_angle: FloatProperty(name="Axis Angle", update=updateAxisAngle)
    axis_empty: PointerProperty(name="Axis Empty", type=bpy.types.Object)

    # relating_structural_activity: PointerProperty(name="Relating Structural Activity", type=bpy.types.Object)
    is_editing_connection_cs: BoolProperty(name="Is Editing Connection CS", default=False)
    ccs_x_angle: FloatProperty(name="Connection CS X Angle", update=updateConnectionCS)
    ccs_y_angle: FloatProperty(name="Connection CS Y Angle", update=updateConnectionCS)
    ccs_z_angle: FloatProperty(name="Connection CS Z Angle", update=updateConnectionCS)
    ccs_empty: PointerProperty(name="CCS Empty", type=bpy.types.Object)

    if TYPE_CHECKING:
        boundary_condition_attributes: bpy.types.bpy_prop_collection_idprop[Attribute]
        active_boundary_condition: int
        active_connects_structural_member: int
        relating_structural_member: Union[bpy.types.Object, None]
        is_editing_axis: bool
        axis_angle: float
        axis_empty: Union[bpy.types.Object, None]

        # relating_structural_activity: Union[bpy.types.Object, None]
        is_editing_connection_cs: bool
        ccs_x_angle: float
        ccs_y_angle: float
        ccs_z_angle: float
        ccs_empty: Union[bpy.types.Object, None]
