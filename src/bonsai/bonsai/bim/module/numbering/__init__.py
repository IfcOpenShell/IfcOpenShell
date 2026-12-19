# This file was generated with the assistance of an AI coding tool.
import bpy

from . import operator, prop, ui

classes = (
    prop.NumberingClassRow,
    prop.NumberingVariableRow,
    prop.NumberingReviewRow,
    prop.NumberingValueSuggestionRow,
    prop.BIMNumberingProperties,
    operator.NumberingHistoryFeedback,
    operator.AssignNumbers,
    operator.RemoveNumbers,
    operator.SaveNumberingPreset,
    operator.LoadNumberingPreset,
    operator.DeleteNumberingPreset,
    operator.ClearNumberingPresets,
    operator.ImportNumberingPreset,
    operator.ExportNumberingPreset,
    operator.SetNumberingStoreyOverride,
    ui.EditNumberingStart,
    ui.EditNumberingValueFormat,
    ui.AddNumberingVariable,
    ui.MoveNumberingVariable,
    ui.PickNumberingValue,
    ui.RemoveNumberingVariable,
    ui.ToggleNumberingClass,
    ui.BIM_UL_numbering_classes,
    ui.BIM_UL_numbering_values,
    ui.BIM_UL_numbering_review,
    ui.BIM_MT_numbering_presets,
    ui.BIM_MT_numbering_preset_actions,
    ui.NumberingDialog,
)


def register():
    bpy.types.Scene.BIMNumberingProperties = bpy.props.PointerProperty(type=prop.BIMNumberingProperties)
    bpy.types.WindowManager.BIMNumberingDraft = bpy.props.PointerProperty(type=prop.BIMNumberingProperties)
    if not bpy.app.background:
        bpy.types.VIEW3D_MT_object.append(ui.draw_object_menu)


def unregister():
    if not bpy.app.background:
        bpy.types.VIEW3D_MT_object.remove(ui.draw_object_menu)
    del bpy.types.WindowManager.BIMNumberingDraft
    del bpy.types.Scene.BIMNumberingProperties
