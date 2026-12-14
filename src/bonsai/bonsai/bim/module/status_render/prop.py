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

from typing import TYPE_CHECKING, Union

import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    FloatProperty,
    FloatVectorProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)
from bpy.types import PropertyGroup

from bonsai.bim.module.search.prop import BIMFilterGroup


def update_live_preview(self, context):
    """Re-sync the live (viewport) material preview when the toggle or a live effect changes."""
    # Lazy import avoids any import-order coupling with the operator module.
    from bonsai.bim.module.status_render import operator

    if context.scene:
        operator.sync_live_effects(context.scene)


class BIMRenderOverrideRule(PropertyGroup):
    """One selection (filter) plus the render effects applied to it."""

    name: StringProperty(name="Name", default="Rule")
    # Each rule has its own filter, resolved by tool.Search.get_filter_groups(f"status_render_{i}").
    filter_groups: CollectionProperty(type=BIMFilterGroup, name="Filter Groups")
    # Entourage - trees, people, vehicles - is usually vanilla Blender data with no IFC
    # element behind it, so no filter can reach it. A collection can.
    collection: PointerProperty(
        type=bpy.types.Collection,
        name="Collection",
        description="Also apply this rule to the objects in this Blender collection, for things "
        "no IFC filter can match such as entourage. Combined with the filter above: an object "
        "matched by either one is included",
        update=update_live_preview,
    )
    include_child_collections: BoolProperty(
        name="Include Child Collections",
        description="Include objects in nested collections, not only those directly in the chosen one",
        default=True,
        update=update_live_preview,
    )
    exposure: FloatProperty(
        name="Exposure",
        description="Extra exposure stops applied to matching elements, on top of the scene's "
        "colour management. 0 = no change",
        default=0.0,
        soft_min=-10.0,
        soft_max=10.0,
        update=update_live_preview,
    )
    gamma: FloatProperty(
        name="Gamma",
        description="Extra gamma applied to matching elements. 1 = no change",
        default=1.0,
        min=0.001,
        soft_max=5.0,
        update=update_live_preview,
    )
    color: FloatVectorProperty(
        name="Colorize",
        description="Colour to blend matching elements towards, by Colorize Strength",
        subtype="COLOR",
        size=3,
        default=(1.0, 1.0, 1.0),
        min=0.0,
        max=1.0,
        update=update_live_preview,
    )
    color_factor: FloatProperty(
        name="Colorize Strength",
        description="How far to blend matching elements towards the Colorize colour, as a "
        "Mix Color node does. 0 = unchanged, 1 = flat colour",
        default=0.0,
        min=0.0,
        max=1.0,
        subtype="FACTOR",
        update=update_live_preview,
    )
    transparency: FloatProperty(
        name="Transparency",
        description="Render the matching elements with transparent materials so the geometry "
        "behind them shows through. Shown live in the viewport for elements matched by the "
        "filter; for a collection it is applied at render time only. "
        "0 = opaque, 1 = fully transparent",
        default=0.0,
        min=0.0,
        max=1.0,
        subtype="FACTOR",
        update=update_live_preview,
    )

    if TYPE_CHECKING:
        name: str
        filter_groups: bpy.types.bpy_prop_collection_idprop[BIMFilterGroup]
        collection: Union[bpy.types.Collection, None]
        include_child_collections: bool
        exposure: float
        gamma: float
        color: tuple[float, float, float]
        color_factor: float
        transparency: float


class BIMRenderOverrideProperties(PropertyGroup):
    """Per-drawing render overrides. Stored on the camera datablock so each drawing
    carries its own rules (registered as ``Camera.BIMRenderOverrideProperties``)."""

    enabled: BoolProperty(
        name="Enable Render Overrides",
        description="While enabled, the overrides are shown live in the viewport, and all of them "
        "are applied to renders that run the compositor (F12 and Default-render drawing "
        "underlays)",
        default=False,
        update=update_live_preview,
    )
    live_preview: BoolProperty(
        name="Live Viewport Preview",
        description="Show exposure and gamma in the viewport as well as in renders. Needs "
        "Material Preview or Rendered shading; in Solid shading nothing is shown. In camera "
        "view the preview stops at the camera border, since only that area is composited. "
        "Turn off if the viewport becomes slow -- renders are unaffected either way",
        default=True,
        update=update_live_preview,
    )
    approximate_preview: BoolProperty(
        name="Approximate, Everywhere",
        description="Preview exposure and gamma by adjusting materials instead of compositing, "
        "so they show across the whole viewport including outside the camera border. The "
        "result is an APPROXIMATION: it adjusts surface colour rather than rendered pixels, "
        "so it will not match the render exactly, and it cannot show linked or instanced "
        "entourage at all. Renders are unaffected and always exact",
        default=False,
        update=update_live_preview,
    )
    rules: CollectionProperty(type=BIMRenderOverrideRule, name="Rules")
    active_rule_index: IntProperty(name="Active Rule")

    if TYPE_CHECKING:
        enabled: bool
        live_preview: bool
        approximate_preview: bool
        rules: bpy.types.bpy_prop_collection_idprop[BIMRenderOverrideRule]
        active_rule_index: int
