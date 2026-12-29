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

"""Render-only exposure/gamma override for IFC elements selected by a filter query.

Blender's ``view_settings.exposure`` and ``view_settings.gamma`` are global
colour-management settings and cannot be assigned per object. This module
reproduces the effect for a subset of elements (selected via the shared Search
filter system, e.g. ``EPset_Status.Status=EXISTING``) using a Cryptomatte object
mask plus a small compositor graph, so the override only shows up in the final
render and the viewport is untouched.

Cryptomatte (not the Object Index pass) is used because EEVEE Next always renders
the Object Index pass as 0 (Blender bug #121690); Cryptomatte works in both EEVEE
and Cycles.
"""

import collections
import json

import bpy
import ifcopenshell.api.pset
import ifcopenshell.util.element
import ifcopenshell.util.selector
from bpy.app.handlers import persistent

import bonsai.tool as tool

# Marker stored on every node we create so re-running can clean up its own work
# without touching the user's other compositor nodes.
MARKER = "bim_status_render_override"

# TEMP DEBUG: tracing why the live transparency is not re-applied after a
# representation reload (profile edit round trip). Set False to silence.
DEBUG = True


def _dbg(message):
    if DEBUG:
        print(f"[transp-debug] {message}")


def _brief(names, limit=3):
    """Format a name list for logging without dumping thousands of entries."""
    names = list(names)
    head = ", ".join(str(n) for n in names[:limit])
    extra = len(names) - limit
    return f"[{head}{f', +{extra} more' if extra > 0 else ''}] ({len(names)})"


def get_filtered_elements(filter_groups):
    """Resolve a rule's filter groups to a set of IFC elements.

    Mirrors bim.search so behaviour matches the shared filter UI under both the
    legacy query and the set-operations preference.
    """
    ifc = tool.Ifc.get()
    if not ifc or not len(filter_groups):
        return set()

    if tool.Blender.get_addon_preferences().chain_filter_with_set_operations:
        # Migrate old "!" prefix filters to the filter_mode system, as bim.search does.
        for filter_group in filter_groups:
            for ifc_filter in filter_group.filters:
                if ifc_filter.type in ("entity", "instance") and ifc_filter.value.startswith("!"):
                    ifc_filter.value = ifc_filter.value[1:]
                    ifc_filter.filter_mode = "SUBTRACT"
        return tool.Search.execute_filter_groups(filter_groups)

    query = tool.Search.export_filter_query(filter_groups)
    if not query:
        return set()
    return ifcopenshell.util.selector.filter_elements(ifc, query)


def get_collection_objects(rule):
    """Objects in the rule's collection that an override can act on.

    Collection-instance empties are kept: they carry no materials themselves, but
    resolve_material_targets turns them into the meshes that do.
    """
    collection = rule.collection
    if collection is None:
        return []
    try:
        source = collection.all_objects if rule.include_child_collections else collection.objects
        return [o for o in source if o.type == "MESH" or o.instance_collection is not None]
    except ReferenceError:
        return []  # collection deleted since the rule referenced it


def get_filter_objects(rule):
    """Just the IFC elements a rule's filter matches.

    Kept separate from the collection half because the two are handled by different
    mechanisms: filter targets are local IFC meshes, so they can take a material swap
    and preview live; a collection is composited as its own render layer.
    """
    return [
        obj
        for element in get_filtered_elements(rule.filter_groups)
        if isinstance(obj := tool.Ifc.get_object(element), bpy.types.Object) and obj.type == "MESH"
    ]


def get_rule_objects(rule):
    """Objects a rule targets: the IFC elements its filter matches, plus its collection.

    The collection half exists for objects no IFC filter can reach. Entourage - trees,
    people, vehicles - is normally vanilla Blender data with no IFC element behind it.
    """
    objects = get_filter_objects(rule)
    seen = {o.name for o in objects}
    for obj in get_collection_objects(rule):
        if obj.name not in seen:
            seen.add(obj.name)
            objects.append(obj)
    return objects


def resolve_material_targets(objects):
    """Expand targets to the objects that actually carry the materials.

    A collection-instance empty has no material slots; the materials live on the source
    meshes inside the collection it instances. Those meshes are shared by every instance
    of that asset, so a transparency override on one instance necessarily covers them
    all. That matches the intent - ghosting "the poplars", not one poplar - but Blender
    offers no per-instance material override, so it is a consequence, not a choice.
    """
    resolved, seen = [], set()

    def add(obj):
        if obj.name not in seen:
            seen.add(obj.name)
            resolved.append(obj)

    for obj in objects:
        collection = getattr(obj, "instance_collection", None)
        if collection is not None:
            try:
                for child in collection.all_objects:
                    if child.type == "MESH":
                        add(child)
            except ReferenceError:
                pass
            continue
        if obj.type == "MESH":
            add(obj)
    return resolved


def object_materials_are_editable(obj):
    """Can we assign into this object's material slots?

    Linked library data is read-only in Blender, and entourage is very often linked
    rather than appended. A DATA-linked slot writes to the mesh, so the mesh has to be
    editable; an OBJECT-linked slot writes to the object. Transparency works by swapping
    the material in the slot, so it simply cannot apply to linked assets - unlike
    exposure and gamma, which are compositor effects and touch no data at all.
    """
    try:
        if not getattr(obj, "is_editable", True):
            if any(slot.link == "DATA" for slot in obj.material_slots):
                return False
        data = obj.data
        if data is not None and not getattr(data, "is_editable", True):
            if any(slot.link == "DATA" for slot in obj.material_slots):
                return False
    except ReferenceError:
        return False
    return True


def cryptomatte_names(objects):
    """Names to feed Cryptomatte's matte_id for these targets.

    For a collection instance both the instancer and the instanced meshes are listed:
    which of the two the CryptoObject manifest carries is not verified here, and an id
    that is absent from the manifest simply does not match, so listing both is harmless.
    """
    names, seen = [], set()
    for obj in objects:
        candidates = [obj]
        collection = getattr(obj, "instance_collection", None)
        if collection is not None:
            try:
                candidates.extend(collection.all_objects)
            except ReferenceError:
                pass
        for candidate in candidates:
            if candidate.name not in seen:
                seen.add(candidate.name)
                names.append(candidate.name)
    return names


def clear_marked_nodes(tree):
    for node in list(tree.nodes):
        if node.get(MARKER):
            tree.nodes.remove(node)


def get_or_create(tree, bl_idname):
    """Reuse an existing user node of this type, or create a fresh one."""
    for node in tree.nodes:
        if node.bl_idname == bl_idname and not node.get(MARKER):
            return node
    return tree.nodes.new(bl_idname)


# --- Blender 5 compositor compatibility ------------------------------------
# Blender 5.0 reworked the compositor and broke every API this module used:
#   * the scene's embedded node tree became a standalone CompositorNodeTree ID
#     (``scene.compositing_node_group``); ``scene.node_tree`` is gone and
#     ``scene.use_nodes`` is a deprecated no-op,
#   * the Composite output node was replaced by the node group's output,
#   * Gamma and MixRGB moved to the unified shader node types.
# Render Layers, Exposure and Cryptomatte are unchanged. Everything below funnels
# through these helpers so the graph-building code stays version agnostic.


def find_socket(sockets, identifier):
    """Look a socket up by ``identifier`` -- socket collections key by identifier, and
    the unified 5.x nodes carry several same-named sockets (one per data type)."""
    return next(socket for socket in sockets if socket.identifier == identifier)


def get_compositor_tree(scene, create=False):
    """Return the scene's compositor node tree, optionally creating it. None if absent."""
    if tool.Blender.BLENDER_5:
        tree = scene.compositing_node_group
        if tree is None and create:
            tree = bpy.data.node_groups.new("Compositor Nodes", "CompositorNodeTree")
            tree[MARKER] = True  # ours -- torn down again in clear_compositor
            scene.compositing_node_group = tree
        return tree
    if create:
        scene.use_nodes = True
    return scene.node_tree if scene.use_nodes else None


def get_output_socket(tree, create=False):
    """Return the socket that receives the tree's final image, or None.

    Pre-5.0 that is the Composite node's Image input; from 5.0 it is the first input
    of the group output node, backed by an interface socket.
    """
    if not tool.Blender.BLENDER_5:
        composite = next((n for n in tree.nodes if n.bl_idname == "CompositorNodeComposite"), None)
        if composite is None:
            if not create:
                return None
            composite = tree.nodes.new("CompositorNodeComposite")
        return composite.inputs["Image"]
    output = next((n for n in tree.nodes if n.bl_idname == "NodeGroupOutput"), None)
    if output is None:
        if not create:
            return None
        output = tree.nodes.new("NodeGroupOutput")
    if not any(i.item_type == "SOCKET" and i.in_out == "OUTPUT" for i in tree.interface.items_tree):
        if not create:
            return None
        tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    return output.inputs[0]  # the trailing "__extend__" virtual socket is always last


def add_gamma_node(tree, gamma):
    """Create a Gamma node and return ``(node, image_in, image_out)``.

    ShaderNodeGamma names its image sockets "Color", so they are addressed positionally.
    """
    node = tree.nodes.new("ShaderNodeGamma" if tool.Blender.BLENDER_5 else "CompositorNodeGamma")
    node.inputs["Gamma"].default_value = gamma
    return node, node.inputs[0], node.outputs[0]


def add_mix_node(tree):
    """Create a colour Mix node and return ``(node, fac_in, a_in, b_in, result_out)``."""
    if tool.Blender.BLENDER_5:
        node = tree.nodes.new("ShaderNodeMix")
        node.data_type = "RGBA"
        node.blend_type = "MIX"
        return (
            node,
            find_socket(node.inputs, "Factor_Float"),
            find_socket(node.inputs, "A_Color"),
            find_socket(node.inputs, "B_Color"),
            find_socket(node.outputs, "Result_Color"),
        )
    node = tree.nodes.new("CompositorNodeMixRGB")
    node.blend_type = "MIX"
    return node, node.inputs[0], node.inputs[1], node.inputs[2], node.outputs[0]


# Transparency is a real material effect (so geometry behind shows through), applied
# before the render and restored after. These hold the swap state between the render
# handlers. Only one render runs at a time, so module-level state is safe.
_transparency_restore = []  # (object, slot_index, original_material, temp_material, effects)
_temp_material_cache = {}  # (source material name, Effects) -> shared temp material
_tracked_objects = set()  # names the rules WANT transparent, for depsgraph filtering
# What the last sync could and could not do, for the panel to report. Recomputing this in
# draw() would re-run the IFC filter on every redraw.
_last_sync_report = {}

# Recorded on each temp material so an orphan (one left on a mesh rebuilt behind our
# back) can still be traced to what it replaced.
SOURCE_KEY = "bim_status_render_source"
# Set on a temp material when colour was asked for but the graph had nowhere to put it.
NO_COLOR_KEY = "bim_status_render_no_color"

# One rule's effects, resolved to plain values. A namedtuple rather than loose arguments
# because it is also the temp material cache key, so it has to be hashable and compare by
# value -- and rounded, so float jitter on a slider cannot multiply the cache.
Effects = collections.namedtuple("Effects", ("transparency", "exposure", "gamma", "color", "color_factor"))
NO_EFFECTS = Effects(0.0, 0.0, 1.0, (1.0, 1.0, 1.0), 0.0)


def rule_effects(rule):
    return Effects(
        round(rule.transparency, 4),
        round(rule.exposure, 4),
        round(rule.gamma, 4),
        tuple(round(c, 4) for c in rule.color),
        round(rule.color_factor, 4),
    )


def rule_has_color(rule):
    """Whether a rule changes colour at all -- exposure, gamma or colorize."""
    return rule.exposure != 0.0 or rule.gamma != 1.0 or rule.color_factor > 0.0


def material_output_node(tree):
    return next((n for n in tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) or next(
        (n for n in tree.nodes if n.type == "OUTPUT_MATERIAL"), None
    )


def add_shader_mix_node(tree, blend_type="MULTIPLY", factor=1.0):
    """A Mix node for a *shader* tree, sockets resolved by identifier.

    ShaderNodeMix carries several same-named sockets, one per data type, so they are
    picked by identifier rather than display name -- as for the compositor's Mix.
    """
    node = tree.nodes.new("ShaderNodeMix")
    node.data_type = "RGBA"
    node.blend_type = blend_type
    find_socket(node.inputs, "Factor_Float").default_value = factor
    return (
        node,
        find_socket(node.inputs, "A_Color"),
        find_socket(node.inputs, "B_Color"),
        find_socket(node.outputs, "Result_Color"),
    )


def surface_color_sockets(tree):
    """Every colour input on the shader chain feeding the material output.

    Walks upstream through shader links rather than reading only the node attached to the
    output. A Mix Shader or Add Shader has no colour input of its own, and real materials
    sit behind one often enough -- vegetation and glass especially -- that looking only at
    the first node silently adjusts nothing at all.
    """
    output = material_output_node(tree)
    if output is None or not output.inputs["Surface"].links:
        return []
    sockets, seen, stack = [], set(), [output.inputs["Surface"].links[0].from_node]
    while stack:
        node = stack.pop()
        if node in seen or len(seen) > 64:  # bounded, so a pathological graph cannot stall a redraw
            continue
        seen.add(node)
        for name in ("Base Color", "Color"):
            if name in node.inputs:
                sockets.append(node.inputs[name])
                break
        # Follow shader links only, to stay on the surface chain instead of wandering off
        # into texture graphs where a socket named "Color" means something else.
        for node_input in node.inputs:
            if node_input.type == "SHADER":
                stack.extend(link.from_node for link in node_input.links)
    return sockets


def apply_material_color(tree, effects):
    """Put exposure, gamma then colorize on the surface shaders' colour inputs, in the
    same order the compositor applies them (build_color_rule).

    **Approximate by construction**: this scales albedo, where the compositor scales
    rendered pixels. Exposure is the closer of the two, being a linear multiply applied
    before the view transform; gamma is not, since gamma(albedo) * light is not
    gamma(albedo * light). Both still diverge through specular, emission and indirect
    light. Used for the viewport preview only -- renders always go through the compositor.

    Returns False if there was no colour input to work on, which the caller reports rather
    than leaving the rule to look broken.
    """
    sockets = surface_color_sockets(tree)
    if not sockets:
        return False

    exposure, gamma = effects.exposure, effects.gamma
    tint, tint_factor = effects.color, effects.color_factor
    scale = 2.0**exposure  # exposure is in stops, as the compositor's Exposure node is
    for socket in sockets:
        if not socket.links:
            # Nothing feeding it, so fold the adjustment straight into the value and add
            # no nodes at all -- the common case for a plain IFC surface style.
            color = list(socket.default_value)
            for i in range(3):
                value = max(0.0, color[i] * scale)
                value = value**gamma if gamma != 1.0 else value
                # Lerp toward the tint, as a Mix Color node on its default blend does.
                color[i] = value + (tint[i] - value) * tint_factor if tint_factor > 0.0 else value
            socket.default_value = color
            continue

        current = socket.links[0].from_socket
        if scale != 1.0:
            mix, a_in, b_in, mix_out = add_shader_mix_node(tree)
            mix.label = "Exposure (preview)"
            tree.links.new(current, a_in)
            b_in.default_value = (scale, scale, scale, 1.0)
            current = mix_out
        if gamma != 1.0:
            node = tree.nodes.new("ShaderNodeGamma")
            node.label = "Gamma (preview)"
            node.inputs["Gamma"].default_value = gamma
            tree.links.new(current, node.inputs["Color"])
            current = node.outputs["Color"]
        if tint_factor > 0.0:
            mix, a_in, b_in, mix_out = add_shader_mix_node(tree, blend_type="MIX", factor=tint_factor)
            mix.label = "Colorize (preview)"
            tree.links.new(current, a_in)
            b_in.default_value = (*tint, 1.0)
            current = mix_out
        tree.links.new(current, socket)
    return True


def make_preview_material(material, effects):
    """Copy a material and apply the effects a viewport can carry on a material."""
    dup = material.copy()
    dup[MARKER] = True
    dup[SOURCE_KEY] = material.name
    tool.Style.set_use_nodes(dup, True)  # deprecated no-op on Blender 5+, where it is always on
    tree = dup.node_tree
    wants_color = effects.exposure != 0.0 or effects.gamma != 1.0 or effects.color_factor > 0.0
    if wants_color and not apply_material_color(tree, effects):
        # Recorded rather than ignored: a material with no colour input produces a temp
        # copy identical to the original, and the rule would look broken for no stated
        # reason. sync_live_effects reports these and the panel names the count.
        dup[NO_COLOR_KEY] = True
    transparency = effects.transparency
    if transparency > 0:
        output = material_output_node(tree)
        if output and output.inputs["Surface"].links:
            surface = output.inputs["Surface"].links[0].from_socket
            transparent = tree.nodes.new("ShaderNodeBsdfTransparent")
            mix = tree.nodes.new("ShaderNodeMixShader")
            mix.inputs["Fac"].default_value = transparency  # 0 = opaque, 1 = fully transparent
            tree.links.new(surface, mix.inputs[1])
            tree.links.new(transparent.outputs[0], mix.inputs[2])
            tree.links.new(mix.outputs[0], output.inputs["Surface"])
        # Enable real alpha blending (EEVEE Next; fall back to the legacy property name).
        if hasattr(dup, "surface_render_method"):
            dup.surface_render_method = "BLENDED"
        elif hasattr(dup, "blend_method"):
            dup.blend_method = "BLEND"
    return dup


def get_temp_material(material, effects):
    """A copy of ``material`` carrying ``effects``, shared by every slot that needs it.

    Copying per slot meant one material datablock -- and one node tree -- per
    occurrence, so thousands on a real model. Keyed by source material and effects
    instead, which is a handful. Sharing stays safe for user_remap because every user
    of a given temp material had the same original.
    """
    key = (material.name, effects)
    temp = _temp_material_cache.get(key)
    if temp is not None:
        try:
            temp.name  # liveness probe; raises if it was deleted behind our back
            return temp
        except ReferenceError:
            pass
    temp = make_preview_material(material, effects)
    _temp_material_cache[key] = temp
    return temp


def release_unused_temp_materials():
    """Drop cached temp materials nothing references any more."""
    in_use = {entry[3] for entry in _transparency_restore}
    for key, temp in list(_temp_material_cache.items()):
        try:
            if temp in in_use or temp.users:
                continue
            bpy.data.materials.remove(temp)
        except (ReferenceError, RuntimeError):
            pass
        _temp_material_cache.pop(key, None)


def restore_transparency():
    """Put every original material back and drop the temporary copies.

    Full teardown, for saving and for switching the override off. sync_live_effects
    does the incremental version.
    """
    for obj, index, material, temp, _effects in _transparency_restore:
        try:
            slot = obj.material_slots[index]
            if slot.material is temp:
                slot.material = material
        except (IndexError, ReferenceError):
            pass
    _transparency_restore.clear()
    _tracked_objects.clear()
    for temp in list(_temp_material_cache.values()):
        try:
            # Anything still pointing at a temp material must be remapped back before
            # deletion -- a representation reload can carry one onto the rebuilt mesh,
            # or onto a replacement object our (obj, index) no longer names.
            # bpy.data.materials.remove unlinks from every user, so without this it
            # leaves those slots EMPTY and the element ends up with no material.
            if temp.users:
                source = bpy.data.materials.get(temp.get(SOURCE_KEY, "") or "")
                if source is not None:
                    temp.user_remap(source)
            if not temp.users:
                bpy.data.materials.remove(temp)
        except (ReferenceError, RuntimeError, AttributeError) as e:
            _dbg(f"temp material cleanup failed: {type(e).__name__}: {e}")
    _temp_material_cache.clear()


def live_state_is_stale(names=None):
    """True if the live state no longer matches what the rules ask for.

    ``names`` limits the check to the objects a depsgraph update actually touched --
    walking every swapped slot on every update is wasted work when thousands match.
    """
    applied = set()
    for obj, index, _original, temp, _effects in _transparency_restore:
        try:
            name = obj.name
            applied.add(name)
            if names is not None and name not in names:
                continue
            if obj.material_slots[index].material is not temp:
                return True
        except (IndexError, ReferenceError):
            return True
    # A wanted object carrying none of our materials is stale too -- its mesh may have
    # just been rebuilt. Objects with nothing swappable (no slots, or only empty ones)
    # deliberately do NOT count, or they would request a resync forever.
    for name in names or ():
        if name in applied:
            continue
        obj = bpy.data.objects.get(name)
        if obj is None:
            continue
        try:
            for slot in obj.material_slots:
                if slot.material is not None and not slot.material.get(MARKER):
                    return True
        except ReferenceError:
            continue
    return False


def build_color_rule(tree, scene, view_layer, rule, objects, input_socket, x, y):
    """Append one rule's exposure/gamma sub-graph to the compositor chain.

    Applies the colour effects to ``input_socket`` only where the rule's Cryptomatte
    matte covers, and returns ``(output_image_socket, matte_socket)``.
    """
    links = tree.links

    def node(bl_idname, loc):
        n = tree.nodes.new(bl_idname)
        n[MARKER] = True
        n.location = loc
        return n

    crypto = node("CompositorNodeCryptomatteV2", (x, y - 320))
    crypto.label = f"Matte: {rule.name}"
    crypto.source = "RENDER"
    crypto.scene = scene
    try:
        crypto.layer_name = f"{view_layer.name}.CryptoObject"
    except TypeError:
        pass  # Keep the node's default layer; the enum item isn't available yet.
    crypto.matte_id = ", ".join(cryptomatte_names(objects))
    links.new(input_socket, crypto.inputs["Image"])
    matte = crypto.outputs["Matte"]

    exposure = node("CompositorNodeExposure", (x, y))
    exposure.label = f"Exposure: {rule.name}"
    exposure.inputs["Exposure"].default_value = rule.exposure
    links.new(input_socket, exposure.inputs["Image"])

    gamma, gamma_in, gamma_out = add_gamma_node(tree, rule.gamma)
    gamma[MARKER] = True
    gamma.location = (x + 180, y)
    gamma.label = f"Gamma: {rule.name}"
    links.new(exposure.outputs["Image"], gamma_in)
    effect = gamma_out

    if rule.color_factor > 0.0:
        tint, tint_fac, tint_a, tint_b, tint_out = add_mix_node(tree)
        tint[MARKER] = True
        tint.location = (x + 360, y)
        tint.label = f"Colorize: {rule.name}"
        tint_fac.default_value = rule.color_factor
        links.new(effect, tint_a)
        tint_b.default_value = (*rule.color, 1.0)
        effect = tint_out

    mix, fac_in, base_in, effect_in, mix_out = add_mix_node(tree)
    mix[MARKER] = True
    mix.location = (x + 540, y)
    mix.label = f"Apply: {rule.name}"
    links.new(matte, fac_in)
    links.new(input_socket, base_in)
    links.new(effect, effect_in)
    return mix_out, matte


# --- Collection rules: compositing a collection as its own render layer ------
# Transparency by material swap cannot work on linked library data, which is how
# entourage is normally loaded, and it cannot work on a collection instance either -
# the empty has no material slots. Rendering the collection as a separate view layer
# and compositing it back sidesteps both: it needs no access to the data at all.
#
# Base layer   - everything, with the rule's collection excluded.
# Sprite layer - the rule's collection, everything else set to HOLDOUT so the rest of
#                the model still occludes it (a tree behind the building must not
#                composite in front of it).
# Composite    - AlphaOver(background=base, foreground=sprite, Fac=1-transparency).
#
# Consequences, all deliberate: the ghosted collection loses its cast shadows, since it
# is absent from the base layer; the effect is render-only, with no live viewport
# preview; and each such rule adds one view layer to the render.

LAYER_PREFIX = "Bonsai Override"
_view_layer_use_restore = {}  # view layer name -> its `use` flag before we touched it


def collection_effect_rules(props):
    """Rules whose collection half needs a render layer of its own.

    Only transparency needs one. Exposure and gamma are masked perfectly well by a
    Cryptomatte matte, which does match linked and instanced entourage - that is why
    those two worked on collections before any of this existed. Giving a colour-only
    rule its own layer would cost an extra render AND silently drop the collection's
    cast shadows, since a separated collection is absent from the base layer.
    """
    return [rule for rule in props.rules if rule.collection is not None and rule.transparency > 0]


def find_layer_collection(layer_collection, name):
    if layer_collection.collection.name == name:
        return layer_collection
    for child in layer_collection.children:
        if found := find_layer_collection(child, name):
            return found
    return None


def isolate_collection(layer_collection, name):
    """Hold out everything that is neither the named collection nor on the path to it.

    Holdout, not exclude: a held-out collection still occludes, so geometry in front of
    the entourage keeps hiding it. Excluding would let a tree behind the building
    composite over the building.
    """
    if layer_collection.collection.name == name:
        return True
    on_path = False
    for child in layer_collection.children:
        if isolate_collection(child, name):
            on_path = True
        else:
            child.holdout = True
    return on_path


def make_override_view_layer(scene, suffix):
    name = f"{LAYER_PREFIX}: {suffix}"[:62]
    if existing := scene.view_layers.get(name):
        scene.view_layers.remove(existing)
    return scene.view_layers.new(name)


def remove_override_view_layers(scene):
    for view_layer in list(scene.view_layers):
        if view_layer.name.startswith(LAYER_PREFIX) and len(scene.view_layers) > 1:
            scene.view_layers.remove(view_layer)


def only_render_view_layers(scene, keep):
    """Render just the layers we built. The user's own layer would otherwise cost a
    full extra render whose result is never used."""
    for view_layer in scene.view_layers:
        wanted = view_layer.name in keep
        if view_layer.use != wanted:
            _view_layer_use_restore.setdefault(view_layer.name, view_layer.use)
            view_layer.use = wanted


def restore_view_layer_use(scene):
    """Put every `use` flag back. Called on render end, and defensively before a build in
    case a previous render was interrupted before it could restore them."""
    for name, use in list(_view_layer_use_restore.items()):
        if view_layer := scene.view_layers.get(name):
            view_layer.use = use
    _view_layer_use_restore.clear()
    if not any(view_layer.use for view_layer in scene.view_layers):
        scene.view_layers[0].use = True  # never leave a scene with nothing to render


def loose_master_collection_objects(scene):
    """Objects sitting directly in the scene collection.

    Collection exclusion cannot reach them, so they appear in sprite layers as well as
    the base. Harmless while opaque - both layers draw the same pixels - but worth
    reporting, since the fix is simply to put them in a collection.
    """
    return [obj.name for obj in scene.collection.objects]


def build_layer_color(tree, rule, input_socket, x, y):
    """Colour effects over a whole layer. No Cryptomatte: the layer IS the selection."""
    links = tree.links

    def node(bl_idname, loc):
        n = tree.nodes.new(bl_idname)
        n[MARKER] = True
        n.location = loc
        return n

    current = input_socket
    if rule.exposure != 0.0:
        exposure = node("CompositorNodeExposure", (x, y))
        exposure.label = f"Exposure: {rule.name}"
        exposure.inputs["Exposure"].default_value = rule.exposure
        links.new(current, exposure.inputs["Image"])
        current = exposure.outputs["Image"]
    if rule.gamma != 1.0:
        gamma, gamma_in, gamma_out = add_gamma_node(tree, rule.gamma)
        gamma[MARKER] = True
        gamma.location = (x + 180, y)
        gamma.label = f"Gamma: {rule.name}"
        links.new(current, gamma_in)
        current = gamma_out
    if rule.color_factor > 0.0:
        tint, tint_fac, tint_a, tint_b, tint_out = add_mix_node(tree)
        tint[MARKER] = True
        tint.location = (x + 360, y)
        tint.label = f"Colorize: {rule.name}"
        tint_fac.default_value = rule.color_factor
        links.new(current, tint_a)
        tint_b.default_value = (*rule.color, 1.0)
        current = tint_out
    return current


def build_collection_layer(tree, scene, rule, base_socket, x, y):
    """Render one rule's collection as its own layer and composite it back."""
    sprite = make_override_view_layer(scene, rule.name)
    isolate_collection(sprite.layer_collection, rule.collection.name)

    render_layer = tree.nodes.new("CompositorNodeRLayers")
    render_layer[MARKER] = True
    render_layer.location = (x, y - 320)
    render_layer.scene = scene
    render_layer.layer = sprite.name
    render_layer.label = f"Layer: {rule.name}"

    image = build_layer_color(tree, rule, render_layer.outputs["Image"], x + 220, y - 320)

    over = tree.nodes.new("CompositorNodeAlphaOver")
    over[MARKER] = True
    over.location = (x + 560, y)
    over.label = f"Over: {rule.name}"
    tree.links.new(base_socket, over.inputs["Background"])
    tree.links.new(image, over.inputs["Foreground"])
    # Fac scales the foreground's own alpha, which is what makes the amount continuous.
    over.inputs["Fac"].default_value = max(0.0, min(1.0, 1.0 - rule.transparency))
    return over.outputs["Image"], sprite.name


def build_compositor(scene, props, preview=False):
    """Build the compositor chain, for a render or for the viewport preview.

    Two mechanisms, because the targets differ:

    * the **filter half** of a rule is local IFC meshes, masked by a Cryptomatte matte on
      the base layer. Its transparency is a live material effect handled by
      sync_live_effects, so only exposure/gamma are built here.
    * the **collection half** is rendered as its own view layer and composited back, which
      is the only approach that works on linked and instanced entourage. Its exposure,
      gamma and transparency are all built here.

    With ``preview=True`` only the colour half is built, bound to the view layer the
    viewport draws -- see the live preview section below for why the other half cannot
    follow it there.
    """
    tree = get_compositor_tree(scene, create=True)
    # The node tree is only applied to renders when compositing is enabled.
    scene.render.use_compositing = True
    clear_marked_nodes(tree)
    # Defensive: a render that was interrupted before its teardown would have left these.
    restore_view_layer_use(scene)
    remove_override_view_layers(scene)

    output_socket = get_output_socket(tree, create=True)
    layer_rules = [] if preview else collection_effect_rules(props)

    if preview:
        # Our own node bound to the layer the viewport renders. Retargeting the user's
        # Render Layers node instead would silently edit their graph, and sampling a layer
        # the viewport never draws gives an empty matte.
        render_layers = tree.nodes.new("CompositorNodeRLayers")
        render_layers[MARKER] = True
        render_layers.scene = scene
        view_layer = getattr(bpy.context, "view_layer", None) or scene.view_layers[0]
        render_layers.layer = view_layer.name
        render_layers.label = "Viewport preview"
    elif layer_rules:
        # The base must NOT contain the collections that get their own layer, or each
        # would be drawn twice: opaque underneath, ghosted on top.
        base = make_override_view_layer(scene, "Base")
        for rule in layer_rules:
            if layer_collection := find_layer_collection(base.layer_collection, rule.collection.name):
                layer_collection.exclude = True
        # Our own node, marked, rather than retargeting one of the user's.
        render_layers = tree.nodes.new("CompositorNodeRLayers")
        render_layers[MARKER] = True
        render_layers.scene = scene
        render_layers.layer = base.name
        render_layers.label = "Base (entourage removed)"
        view_layer = base
    else:
        render_layers = get_or_create(tree, "CompositorNodeRLayers")
        if render_layers.scene is None:
            # A 5.x compositing group is a standalone ID, so a fresh Render Layers node in
            # one isn't implicitly bound to the scene we are rendering.
            render_layers.scene = scene
        view_layer = scene.view_layers.get(render_layers.layer) or scene.view_layers[0]

    current = render_layers.outputs["Image"]
    x = render_layers.location.x + 320
    y = render_layers.location.y

    # Colour effects on the filter half, masked by Cryptomatte against the base layer.
    layered = {rule.as_pointer() for rule in layer_rules}
    for rule in props.rules:
        if not rule_has_color(rule):
            continue
        # A rule that also ghosts its collection has that half composited as its own
        # layer, where the colour is applied directly - so only its filter half needs a
        # matte here. Every other rule mattes its collection half too.
        objects = get_filter_objects(rule) if rule.as_pointer() in layered else get_rule_objects(rule)
        if not objects:
            continue
        # Cryptomatte reads object IDs from the render's CryptoObject passes, so the pass
        # must be enabled on the view layer the node samples.
        view_layer.use_pass_cryptomatte_object = True
        current, _ = build_color_rule(tree, scene, view_layer, rule, objects, current, x, y)
        x += 700

    # One layer per collection rule, composited back over the base in rule order.
    rendered = {view_layer.name}
    for rule in layer_rules:
        current, sprite_name = build_collection_layer(tree, scene, rule, current, x, y)
        rendered.add(sprite_name)
        x += 800

    if layer_rules:
        only_render_view_layers(scene, rendered)

    output_socket.node.location = (x, y)
    tree.links.new(current, output_socket)


# --- Live viewport preview -------------------------------------------------
# Exposure and gamma preview live, because the viewport compositor does resolve a
# Cryptomatte matte: verified on Blender 5.2 in both Material Preview and Rendered
# shading. Passes only reach the viewport compositor under EEVEE -- under Cycles they come
# back empty, so the matte would select nothing.
#
# Collection transparency cannot preview. It is composited from extra view layers, and a
# viewport renders exactly one (the window's active layer), so those layers resolve to
# nothing and the AlphaOver yields a blank image. Transparency on the *filter* half is
# unaffected: that is a real material swap, previewed by sync_live_effects.
#
# Nothing here is persisted. The preview is torn down before a save (save_pre) so the
# nodes never reach the .blend, and rebuilt after it.

_preview_restore = {}  # scene state the preview changed, to put back verbatim
_preview_spaces = []  # (space, previous use_compositor) for each viewport we switched on
_rendering = False  # true between render_init and render_end; the render graph wins


def preview_color_rules(props):
    """Rules with a colour effect -- the only ones the viewport can show."""
    return [rule for rule in props.rules if rule_has_color(rule)]


def set_viewport_compositor(on):
    """Switch the viewport compositor on in every 3D view, remembering what it was.

    ``ALWAYS`` rather than ``CAMERA``. ``CAMERA`` restricts the preview to camera view,
    where the composited image is the camera frame: an object crossing the frame edge is
    then previewed only on the part inside it, which reads as a bug. ``ALWAYS`` composites
    the whole viewport in ordinary views, matching how live transparency behaves.

    This does not extend the preview past the camera border *while in camera view* -- the
    area outside it is viewport padding that was never part of the rendered image, so
    there is nothing there to composite. Orbit out of camera view to see the whole model
    previewed.

    A view the user already turned on is left alone, and left on.
    """
    if not on:
        for space, previous in _preview_spaces:
            try:
                space.shading.use_compositor = previous
            except ReferenceError:
                pass  # the area was closed, or the file was reloaded under us
        _preview_spaces.clear()
        return
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type != "VIEW_3D":
                continue
            for space in area.spaces:
                # Skipping anything not DISABLED also keeps a rebuild from recording the
                # same space twice, since by then it is already ours and set to CAMERA.
                if space.type != "VIEW_3D" or space.shading.use_compositor != "DISABLED":
                    continue
                _preview_spaces.append((space, space.shading.use_compositor))
                space.shading.use_compositor = "ALWAYS"


def build_live_compositor(scene, props):
    """Build the preview graph and switch the viewport compositor on."""
    view_layer = getattr(bpy.context, "view_layer", None) or scene.view_layers[0]
    # setdefault, not assignment: a rebuild on every slider tick must not record the
    # values the previous build left behind as if they were the user's.
    _preview_restore.setdefault("use_compositing", scene.render.use_compositing)
    _preview_restore.setdefault("crypto", (view_layer.name, view_layer.use_pass_cryptomatte_object))
    build_compositor(scene, props, preview=True)
    set_viewport_compositor(True)


def clear_live_compositor(scene):
    """Remove the preview graph and put back everything it changed."""
    set_viewport_compositor(False)
    if scene is not None:
        clear_compositor(scene)
        if (crypto := _preview_restore.get("crypto")) is not None:
            name, previous = crypto
            if (view_layer := scene.view_layers.get(name)) is not None:
                view_layer.use_pass_cryptomatte_object = previous
        if "use_compositing" in _preview_restore:
            scene.render.use_compositing = _preview_restore["use_compositing"]
    _preview_restore.clear()


def sync_live_compositor(scene):
    """Bring the viewport preview in line with the active drawing. Idempotent.

    Called from sync_live_effects, so every path that already re-syncs the live materials
    -- the toggles, a slider, add/remove rule, switching drawing, file load -- keeps the
    preview in step too. Node values are baked in at build time, so a changed slider means
    a rebuild rather than an edit; that costs about 5ms on a rule matching 1,200 objects.
    """
    if scene is None or _rendering:
        return
    props = get_camera_override_props(getattr(scene, "camera", None))
    # Not in approximate mode: there the materials carry the colour, and running both
    # would apply every effect twice inside the camera frame.
    wanted = bool(
        props and props.enabled and props.live_preview and not props.approximate_preview and preview_color_rules(props)
    )
    if not wanted:
        # Only tear down if we built something, so a scene with no overrides never has its
        # own compositor graph touched.
        if _preview_restore or _preview_spaces:
            clear_live_compositor(scene)
        return
    build_live_compositor(scene, props)


def get_camera_override_props(camera):
    """Per-drawing override props live on the camera datablock; None if not a camera."""
    if camera and camera.type == "CAMERA":
        return camera.data.BIMRenderOverrideProperties
    return None


# --- IFC persistence -------------------------------------------------------
# The camera props are the working/edit copy; the rules are mirrored into the IFC
# model at EPset_Drawing.RenderOverrides (JSON) so they travel with the drawing.
# Coarse auto-sync: written on add/remove and on save, read on file load. Each
# rule's filter reuses the same query serialization as the drawing Include/Exclude
# filters (tool.Search.export/import_filter_query).

PSET_PROP = "RenderOverrides"


def serialize_rules(props):
    return [
        {
            "name": rule.name,
            "query": tool.Search.export_filter_query(rule.filter_groups),
            "exposure": round(rule.exposure, 6),
            "gamma": round(rule.gamma, 6),
            "color": [round(c, 6) for c in rule.color],
            "color_factor": round(rule.color_factor, 6),
            "transparency": round(rule.transparency, 6),
            # By name: a collection is Blender data, so it may not exist in whatever file
            # opens this IFC next. deserialize_rules just leaves it unset there.
            "collection": rule.collection.name if rule.collection else None,
            "include_child_collections": rule.include_child_collections,
        }
        for rule in props.rules
    ]


def deserialize_rules(props, data):
    props.rules.clear()
    for entry in data:
        rule = props.rules.add()
        rule.name = entry.get("name", "Rule")
        # Direct id-property writes bypass the update callback so we don't trigger a
        # live re-sync for every rule mid-load (the caller syncs once at the end).
        rule["exposure"] = float(entry.get("exposure", 0.0))
        rule["gamma"] = float(entry.get("gamma", 1.0))
        color = entry.get("color") or (1.0, 1.0, 1.0)
        rule["color"] = [float(c) for c in color][:3]
        rule["color_factor"] = float(entry.get("color_factor", 0.0))
        rule["transparency"] = float(entry.get("transparency", 0.0))
        rule["include_child_collections"] = bool(entry.get("include_child_collections", True))
        if collection_name := (entry.get("collection") or ""):
            # Missing is normal: the rule travels with the IFC, the collection does not.
            if collection := bpy.data.collections.get(collection_name):
                # Through RNA, not rule["collection"]: the id-property shortcut used above
                # works for the simple types but is not the storage behind a PointerProperty.
                # This fires update_live_preview once, which is cheap - the sync is
                # incremental and does nothing while the override is off.
                rule.collection = collection
        if query := (entry.get("query") or ""):
            try:
                tool.Search.import_filter_query(query, rule.filter_groups)
            except Exception:
                pass  # Tolerate an unparseable stored query rather than failing the load.
    props.active_rule_index = min(props.active_rule_index, max(len(props.rules) - 1, 0))


def save_rules_to_ifc(camera):
    """Mirror a drawing camera's rules into EPset_Drawing.RenderOverrides."""
    drawing = tool.Ifc.get_entity(camera)
    props = get_camera_override_props(camera)
    if not drawing or props is None:
        return
    data = serialize_rules(props)
    existing = ifcopenshell.util.element.get_pset(drawing, "EPset_Drawing", PSET_PROP)
    if not data and existing is None:
        return  # Nothing to store and nothing stored -- don't dirty unconfigured drawings.
    pset = tool.Pset.get_element_pset(drawing, "EPset_Drawing")
    if pset is None:
        return
    ifcopenshell.api.pset.edit_pset(
        tool.Ifc.get(), pset=pset, properties={PSET_PROP: json.dumps(data) if data else None}
    )


def load_rules_from_ifc(camera):
    """Populate a drawing camera's rules from EPset_Drawing.RenderOverrides."""
    drawing = tool.Ifc.get_entity(camera)
    props = get_camera_override_props(camera)
    if not drawing or props is None:
        return
    raw = ifcopenshell.util.element.get_pset(drawing, "EPset_Drawing", PSET_PROP)
    if not raw:
        return
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return
    deserialize_rules(props, data)


def ensure_rules_loaded(camera):
    """Load rules from IFC only when the camera props are empty (i.e. freshly imported).

    The empty guard means this never clobbers rules being edited in-session: once a
    drawing has rules in its props, IFC is no longer read back into them.
    """
    props = get_camera_override_props(camera)
    if props is None or len(props.rules):
        return
    load_rules_from_ifc(camera)


def drawing_cameras():
    """Yield every camera object linked to an IFC drawing."""
    for obj in bpy.data.objects:
        if obj.type == "CAMERA" and tool.Ifc.get_entity(obj):
            yield obj


# --- Apply / restore seam --------------------------------------------------
# Two layers, so each effect lives where it can actually be shown:
#   * Live material layer (transparency): applied persistently while the toggle is
#     on, so it shows in the Rendered viewport (WYSIWYG). Driven by sync_live_effects.
#   * Render compositor layer (exposure/gamma): built just before a render and
#     removed just after, because the viewport compositor can't read Cryptomatte.
# The same enable toggle drives both.


def desired_effects(scene):
    """{object: (transparency, exposure, gamma)} the rules currently ask for on materials.

    Colour is only ever in here in **approximate** mode. Normally exposure and gamma are
    the compositor's job, which is exact; the material path exists because the compositor
    cannot reach past the camera border in camera view.
    """
    props = get_camera_override_props(getattr(scene, "camera", None))
    if not props or not props.enabled:
        return {}
    approximate = bool(props.live_preview and props.approximate_preview)
    desired = {}

    def want(obj, **fields):
        # Merge per field, so a transparency rule and a colour rule touching the same
        # object compose instead of overwriting each other. A later rule still wins.
        desired[obj] = desired.get(obj, NO_EFFECTS)._replace(**fields)

    for rule in props.rules:
        effects = rule_effects(rule)
        if effects.transparency > 0:
            # Collection half deliberately excluded: build_compositor renders it as its
            # own layer. Material swaps cannot touch linked library data at all.
            for obj in resolve_material_targets(get_filter_objects(rule)):
                want(obj, transparency=effects.transparency)
        if approximate and rule_has_color(rule):
            # Colour may reach the collection half too, for whatever part of it is local
            # enough to edit. sync_live_effects skips the rest and reports it.
            for obj in resolve_material_targets(get_rule_objects(rule)):
                want(
                    obj,
                    exposure=effects.exposure,
                    gamma=effects.gamma,
                    color=effects.color,
                    color_factor=effects.color_factor,
                )
    return desired


def sync_live_effects(scene):
    """Bring the live (viewport) material state in line with the active drawing's rules.

    Incremental: slots already carrying the right temp material are left untouched, so a
    re-sync on a model where thousands of objects match does not tear everything down and
    rebuild it. That also means it can no longer destroy a working preview it is unable to
    restore. Idempotent; safe to call any time.
    """
    if scene is None:
        return
    desired = desired_effects(scene)

    # Pass 1 -- keep what is already right, undo what is no longer wanted.
    kept, covered, restored = [], set(), 0
    for entry in _transparency_restore:
        obj, index, original, temp, effects = entry
        try:
            slot = obj.material_slots[index]
        except (IndexError, ReferenceError):
            continue  # object or slot is gone; nothing of ours left to undo
        if slot.material is not temp:
            continue  # replaced behind our back (e.g. a representation reload)
        if desired.get(obj) == effects:
            kept.append(entry)
            covered.add((obj.name, index))
            continue
        slot.material = original  # no longer wanted, or the effects changed
        restored += 1
    _transparency_restore[:] = kept

    # Pass 2 -- apply to anything wanted that is not already covered.
    applied, no_slots, empty_slots, read_only, no_color = 0, [], [], [], []
    for obj, effects in desired.items():
        try:
            if not object_materials_are_editable(obj):
                # Linked library data. Assigning to slot.material raises, and raising here
                # would escape through render_init and break drawing generation.
                read_only.append(obj.name)
                continue
            slots = obj.material_slots
            if not len(slots):
                no_slots.append(obj.name)
                continue
            for index, slot in enumerate(slots):
                if (obj.name, index) in covered:
                    continue
                material = slot.material
                if material is None:
                    empty_slots.append(obj.name)
                    continue
                if material.get(MARKER):
                    # An orphan of ours, left by a rebuild we never saw. Adopt it via the
                    # source recorded on it, so it is tracked (and undone) again rather
                    # than silently baked into the file.
                    original = bpy.data.materials.get(material.get(SOURCE_KEY, "") or "")
                    if original is None:
                        continue
                else:
                    original = material
                temp = get_temp_material(original, effects)
                if temp.get(NO_COLOR_KEY):
                    no_color.append(original.name)
                if slot.material is not temp:
                    try:
                        slot.material = temp
                    except AttributeError:
                        # Read-only slot the editability check did not catch.
                        read_only.append(obj.name)
                        continue
                _transparency_restore.append((obj, index, original, temp, effects))
                applied += 1
        except ReferenceError:
            continue

    # Tracked = what the rules WANT, not just what we managed to apply, so an object whose
    # mesh is mid-rebuild is still watched and picked up when it comes back.
    _tracked_objects.clear()
    _tracked_objects.update(obj.name for obj in desired)
    release_unused_temp_materials()
    _last_sync_report.clear()
    _last_sync_report.update(
        wanted=len(desired),
        applied=applied,
        kept=len(kept),
        read_only=sorted(set(read_only)),
        no_slots=sorted(set(no_slots)),
        no_color=sorted(set(no_color)),
    )
    if DEBUG:
        _dbg(
            f"sync: wanted={len(desired)} applied={applied} kept={len(kept)} "
            f"restored={restored} temp_materials={len(_temp_material_cache)}"
        )
        if no_slots:
            _dbg(f"  no material slots (nothing to make transparent): {_brief(no_slots)}")
        if empty_slots:
            _dbg(f"  empty material slot: {_brief(empty_slots)}")
        if read_only:
            _dbg(f"  linked library data, cannot be made transparent: {_brief(read_only)}")
        if no_color:
            _dbg(f"  no colour input, approximate preview does nothing: {_brief(no_color)}")
    # The other half of the live state: exposure/gamma in the viewport compositor.
    sync_live_compositor(scene)


def clear_compositor(scene):
    """Remove the override compositor nodes and reconnect Render Layers -> Composite.

    Leaves live materials untouched (those are managed by sync_live_effects).
    """
    # Always undo the view layer work, even if there is no tree left to clean.
    restore_view_layer_use(scene)
    tree = get_compositor_tree(scene)
    if tree is None:
        remove_override_view_layers(scene)
        return
    clear_marked_nodes(tree)
    remove_override_view_layers(scene)
    if tree.get(MARKER):
        # A 5.x group we created just for the override -- remove it wholesale rather than
        # leaving the scene compositing through a passthrough graph it never had.
        scene.compositing_node_group = None
        bpy.data.node_groups.remove(tree)
        return
    rlayers = next((n for n in tree.nodes if n.bl_idname == "CompositorNodeRLayers"), None)
    output_socket = get_output_socket(tree)
    if rlayers and output_socket and not output_socket.links:
        tree.links.new(rlayers.outputs["Image"], output_socket)


# --- Handlers --------------------------------------------------------------


@persistent
def render_init_handler(scene, *args):
    global _rendering
    # The render graph supersedes the preview graph (same tree), so keep sync_live_effects
    # from rebuilding the preview underneath it.
    _rendering = True
    # Ensure live materials match the current rules, then add the render-only compositor.
    ensure_rules_loaded(scene.camera)
    sync_live_effects(scene)
    props = get_camera_override_props(scene.camera)
    if props and props.enabled and len(props.rules):
        build_compositor(scene, props)


@persistent
def render_end_handler(scene, *args):
    global _rendering
    # Remove the compositor; live materials persist for continued viewport preview.
    clear_compositor(scene)
    _rendering = False
    sync_live_compositor(scene)  # and put the viewport preview back


# Switching the active drawing reassigns scene.camera, but no handler fires for that.
# A msgbus subscription re-syncs the live materials so the previous drawing's
# transparency is removed and the new drawing's applied. msgbus subscriptions are
# cleared on file load, so we re-subscribe in load_post.
_msgbus_owner = object()


def _deferred_camera_sync():
    scene = bpy.context.scene
    props = get_camera_override_props(scene.camera if scene else None)
    # Activating a drawing that already has rules auto-enables its overrides.
    if props and len(props.rules) and not props.enabled:
        props.enabled = True  # the update callback runs sync_live_effects
    else:
        sync_live_effects(scene)
    return None  # run once


def _on_active_camera_changed(*args):
    # Defer out of the msgbus notification context before touching material datablocks.
    if not bpy.app.timers.is_registered(_deferred_camera_sync):
        bpy.app.timers.register(_deferred_camera_sync, first_interval=0.0)


def subscribe_camera_change():
    bpy.msgbus.clear_by_owner(_msgbus_owner)
    bpy.msgbus.subscribe_rna(
        key=(bpy.types.Scene, "camera"),
        owner=_msgbus_owner,
        args=(),
        notify=_on_active_camera_changed,
    )


def _deferred_live_resync():
    scene = bpy.context.scene
    if scene is None:
        return None
    # The mode is re-checked HERE, not only when the timer was scheduled: entering edit
    # mode happens in between, and an object mid-edit has its slots in flux.
    if bpy.context.mode != "OBJECT":
        _dbg("deferred resync: not in OBJECT mode -- waiting")
        return 0.2
    if not live_state_is_stale():
        return None
    sync_live_effects(scene)
    return None  # run once


@persistent
def depsgraph_handler(scene, depsgraph):
    """Re-apply the live transparency after something rebuilt an object we swapped.

    Nothing notifies this module when a representation is reloaded, so without this the
    preview is silently lost after a geometry edit until the toggle is cycled.

    This runs on every depsgraph update, so it stays cheap: it returns immediately unless
    the update names an object the rules want, and the staleness check is scoped to just
    those names. Material writes are deferred out of the notification, as with the msgbus
    camera subscription.
    """
    if not _tracked_objects:
        return
    matched = {
        name for name in (getattr(update.id, "name", None) for update in depsgraph.updates) if name in _tracked_objects
    }
    if not matched:
        return
    if bpy.context.mode != "OBJECT":
        return  # mid-edit; leaving edit mode fires another update
    if not live_state_is_stale(matched):
        return  # nothing to do -- do not churn a timer on every update
    if not bpy.app.timers.is_registered(_deferred_live_resync):
        if DEBUG:
            _dbg(f"depsgraph: stale after {_brief(matched)} -- scheduling resync")
        bpy.app.timers.register(_deferred_live_resync, first_interval=0.0)


@persistent
def load_post_handler(*args):
    # Preview state recorded against the previous file means nothing in this one, and the
    # space references are dead. Drop it before anything tries to restore through it.
    _preview_spaces.clear()
    _preview_restore.clear()
    # IFC is the source of truth: fill any empty drawing camera from its pset. (For a
    # .blend reopen the props already came from the file; for IFC import the cameras
    # don't exist yet here -- that case is covered by data.refresh / refresh_ui_data.)
    for camera in drawing_cameras():
        ensure_rules_loaded(camera)
    subscribe_camera_change()  # msgbus is cleared on file load; re-subscribe
    # Files are saved without the temp materials (see save_pre), so re-apply on load.
    sync_live_effects(bpy.context.scene)


@persistent
def save_pre_handler(*args):
    # Never write the temporary transparent materials into the .blend.
    restore_transparency()
    # Nor the preview compositor; save_post rebuilds it, as it does the materials.
    clear_live_compositor(bpy.context.scene)
    # Flush each drawing's current rules into the IFC model before it is saved.
    for camera in drawing_cameras():
        save_rules_to_ifc(camera)


@persistent
def save_post_handler(*args):
    # Put the live preview back after the (clean) save.
    sync_live_effects(bpy.context.scene)


class AddRenderOverrideRule(bpy.types.Operator):
    bl_idname = "bim.add_render_override_rule"
    bl_label = "Add Render Override Rule"
    bl_description = "Add a new selection + effects rule"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return get_camera_override_props(context.scene.camera) is not None

    def execute(self, context):
        props = get_camera_override_props(context.scene.camera)
        rule = props.rules.add()
        rule.name = f"Rule {len(props.rules)}"
        props.active_rule_index = len(props.rules) - 1
        sync_live_effects(context.scene)
        save_rules_to_ifc(context.scene.camera)
        return {"FINISHED"}


class RemoveRenderOverrideRule(bpy.types.Operator):
    bl_idname = "bim.remove_render_override_rule"
    bl_label = "Remove Render Override Rule"
    bl_description = "Remove the active selection + effects rule"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        props = get_camera_override_props(context.scene.camera)
        return bool(props and props.rules)

    def execute(self, context):
        props = get_camera_override_props(context.scene.camera)
        props.rules.remove(props.active_rule_index)
        props.active_rule_index = min(props.active_rule_index, len(props.rules) - 1)
        sync_live_effects(context.scene)
        save_rules_to_ifc(context.scene.camera)
        return {"FINISHED"}


_HANDLERS = (
    ("render_init", "render_init_handler"),
    ("render_complete", "render_end_handler"),
    ("render_cancel", "render_end_handler"),
    ("depsgraph_update_post", "depsgraph_handler"),
    ("load_post", "load_post_handler"),
    ("save_pre", "save_pre_handler"),
    ("save_post", "save_post_handler"),
)


def register_handlers():
    unregister_handlers()
    for collection_name, func_name in _HANDLERS:
        getattr(bpy.app.handlers, collection_name).append(globals()[func_name])
    subscribe_camera_change()


def unregister_handlers():
    for collection_name, func_name in _HANDLERS:
        collection = getattr(bpy.app.handlers, collection_name)
        func = globals()[func_name]
        if func in collection:
            collection.remove(func)
    bpy.msgbus.clear_by_owner(_msgbus_owner)
    # Disabling the add-on must not strand the preview: without this the viewport is left
    # compositing through nodes nothing will clean up again.
    try:
        clear_live_compositor(getattr(bpy.context, "scene", None))
    except (AttributeError, ReferenceError):
        pass  # no usable context during unregister; nothing was built either
