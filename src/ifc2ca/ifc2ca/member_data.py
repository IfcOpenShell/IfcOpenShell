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

"""The materials and profiles of an analysis model's members, read in SI units (units.py): the section values a
curve member's profile gives Code_Aster, the check that every member has what the analysis needs, and the tables of
materials, material sets and profiles the model's data carries under "db"."""

from __future__ import annotations

import logging
from functools import partial

import ifcopenshell
import ifcopenshell.util.element

from .errors import Ifc2CAError, message_name, ref_id
from .units import Units

logger = logging.getLogger(__name__)

# The section values a curve member's profile gives Code_Aster (SECTION = 'GENERALE'), as Pset_ProfileMechanical
# names them.
SECTION_PROPERTIES = ("CrossSectionArea", "MomentOfInertiaY", "MomentOfInertiaZ", "TorsionalConstantX")

# A ShearModulus this share from E / 2(1 + nu) is that one, as tables round it: 81 GPa for steel, and not 80.77.
_SHEAR_ROUNDING = 0.01

# The predefined types of curve members that carry less than the beam ifc2ca runs every one as, and what they carry.
_LIMITED_TYPES = {
    "PIN_JOINED_MEMBER": "axial force only",
    "CABLE": "axial tension only",
    "TENSION_MEMBER": "no axial compression",
    "COMPRESSION_MEMBER": "no axial tension",
}


def _is_rectangle(profile: dict) -> bool:
    """A solid or hollow rectangle profile of an area, which Code_Aster takes by its dimensions (SECTION =
    'RECTANGLE')."""
    return profile["type"] in ("IfcRectangleProfileDef", "IfcRectangleHollowProfileDef") and (
        profile["ProfileType"] == "AREA"
    )


def _shape_section(profile: dict) -> dict | None:
    """The section values of a parsed profile from its dimensions, for the shapes ifc2ca has a formula for: an
    I-shape, without its fillets. None for another shape."""
    if profile["type"] != "IfcIShapeProfileDef":
        return None
    tf, tw = profile["FlangeThickness"], profile["WebThickness"]
    h, b = profile["OverallDepth"], profile["OverallWidth"]
    return {
        "CrossSectionArea": b * h - (b - tw) * (h - 2 * tf),
        "MomentOfInertiaY": b * (h**3) / 12 - (b - tw) * ((h - 2 * tf) ** 3) / 12,
        "MomentOfInertiaZ": (2 * tf) * (b**3) / 12 + (h - 2 * tf) * (tw**3) / 12,
        "TorsionalConstantX": 1 / 3 * ((h - tf) * (tw**3) + 2 * b * (tf**3)),
    }


def _rectangle_section(profile: dict) -> dict:
    """The section values of a parsed solid or hollow rectangle from its dimensions, as Code_Aster works them out."""
    x, y = profile["XDim"], profile["YDim"]
    if profile["type"] == "IfcRectangleHollowProfileDef":
        t = profile["WallThickness"]
        inside, torsion = (x - 2 * t, y - 2 * t), 2 * t * (x - t) ** 2 * (y - t) ** 2 / (x + y - 2 * t)
    else:
        a, b = max(x, y), min(x, y)
        inside, torsion = (0.0, 0.0), a * b**3 * (1 / 3 - 0.21 * b / a * (1 - b**4 / (12 * a**4)))
    return {
        "CrossSectionArea": x * y - inside[0] * inside[1],
        "MomentOfInertiaY": (x * y**3 - inside[0] * inside[1] ** 3) / 12,
        "MomentOfInertiaZ": (y * x**3 - inside[1] * inside[0] ** 3) / 12,
        "TorsionalConstantX": torsion,
    }


def with_torsion_factor(profile: dict, factor: float) -> dict:
    """A parsed profile with its section values given and its torsional constant multiplied by a factor."""
    section = profile["section"] or _rectangle_section(profile)
    return {**profile, "section": {**section, "TorsionalConstantX": section["TorsionalConstantX"] * factor}}


def shear_factor(material: dict) -> float:
    """A parsed material's ShearModulus over E / 2(1 + nu), the one Code_Aster takes an isotropic material to have by its
    YoungModulus and PoissonRatio: one where the material states none, or that one as tables round it."""
    properties = material["properties"]
    stated = properties.get("ShearModulus") or 0.0
    factor = stated * 2 * (1 + properties["PoissonRatio"]) / properties["YoungModulus"]
    return factor if stated > 0.0 and abs(factor - 1) > _SHEAR_ROUNDING else 1.0


def shell_law(material: dict, thickness: float) -> dict:
    """The values of Code_Aster's ELAS_COQUE for a shell of a parsed material with a shear modulus of its own: its
    stiffness in its plane and in bending along the member's local axes, each per length, and across it."""
    properties = material["properties"]
    young, poisson, shear = (properties[name] for name in ("YoungModulus", "PoissonRatio", "ShearModulus"))
    values = {}
    for name, size in (("MEMB", thickness), ("FLEX", thickness**3 / 12)):
        stiffness = young * size / (1 - poisson**2)
        values |= {f"{name}_L": stiffness, f"{name}_LT": poisson * stiffness, f"{name}_T": stiffness}
        values[f"{name}_G_LT"] = shear * size
    return values | {"CISA_L": shear * thickness * 5 / 6, "CISA_T": shear * thickness * 5 / 6}


def profile_area(profile: dict) -> float | None:
    """The area of a parsed profile as the command file writes its section: its section's CrossSectionArea, or the
    area of a solid or hollow rectangle; None for a profile that gives neither."""
    section = profile.get("section") or {}
    if section.get("CrossSectionArea") is not None:
        return float(section["CrossSectionArea"])
    if profile["type"] == "IfcRectangleProfileDef" and profile["ProfileType"] == "AREA":
        return float(profile["XDim"] * profile["YDim"])
    if profile["type"] == "IfcRectangleHollowProfileDef" and profile["ProfileType"] == "AREA":
        x, y, t = profile["XDim"], profile["YDim"], profile["WallThickness"]
        return float(x * y - (x - 2 * t) * (y - 2 * t))
    return None


def _properties(psets: dict) -> dict:
    """The properties of all the property sets of an entity in one dictionary, a later set's value winning."""
    properties = dict()
    for _, pset_properties in psets.items():
        properties |= pset_properties
    return properties


def parse_material(units: Units, material: ifcopenshell.entity_instance) -> dict:
    """A material or material set's attributes, its ref_id, and the properties of its property sets in SI units,
    None where it has none. An IfcMaterial that states no PoissonRatio gets one from its YoungModulus and
    ShearModulus, or 0 without a ShearModulus or where the two give none that a material may have, above 0.5, as those
    of timber along its grain do."""
    data = material.get_info()
    data["ref_id"] = ref_id(material)

    psets = units.property_sets(material)
    properties = _properties(psets)
    if len(properties):
        data["properties"] = properties
        del data["properties"]["id"]
        data["psets"] = list(psets.keys())

        if data["properties"].get("PoissonRatio") is None and data["type"] == "IfcMaterial":
            PoissonRatio = 0.0
            if data["properties"].get("ShearModulus"):
                PoissonRatio = data["properties"]["YoungModulus"] / 2.0 / data["properties"]["ShearModulus"] - 1
            data["properties"]["PoissonRatio"] = PoissonRatio if PoissonRatio <= 0.5 else 0.0
    else:
        data["properties"] = None

    return data


def parse_profile(units: Units, profile: ifcopenshell.entity_instance) -> dict:
    """A profile's attributes and the properties of its property sets, in SI units, with its ref_id and its
    section values (section), and the names of those taken from its shape where its properties leave them out
    (section_filled)."""
    data = units.attributes(profile)
    data["ref_id"] = ref_id(profile)

    psets = units.property_sets(profile)
    properties = _properties(psets)
    properties.pop("id", None)
    data["properties"] = properties or None
    data["psets"] = list(psets.keys())

    # The section values: those its properties state, and the rest from its shape where ifc2ca has a formula.
    # A profile that states none is a rectangle (given by its dimensions) or takes its shape's values alone.
    # A value left missing is refused before any file is written (check_member_data).
    stated = {key: properties[key] for key in SECTION_PROPERTIES if properties.get(key) is not None}
    shape = _shape_section(data)
    if stated:
        data["section"] = (shape or {}) | stated
        data["section_filled"] = [key for key in SECTION_PROPERTIES if key not in stated and shape]
    elif shape is not None:
        data["section"] = shape
        data["section_filled"] = []
    else:
        data["section"] = None
        data["section_filled"] = []

    return data


def member_material(member: ifcopenshell.entity_instance) -> dict:
    """The material set of a member (material_set) and the material (material) and, for a curve member, the
    profile (profile) the analysis takes from it: an IfcMaterial itself, or the first of a profile set's profiles
    or a layer set's layers. A member without them gets None, and is refused by name (check_member_data)."""
    materialset = ifcopenshell.util.element.get_material(member, should_skip_usage=True)
    data = {}
    if member.is_a() == "IfcStructuralCurveMember":
        data["material"] = data["profile"] = None
        if materialset is not None and materialset.is_a("IfcMaterial"):
            data["material"] = materialset
        elif materialset is not None and materialset.is_a("IfcMaterialProfileSet") and materialset.MaterialProfiles:
            data["material"] = materialset.MaterialProfiles[0].Material
            data["profile"] = materialset.MaterialProfiles[0].Profile
    elif member.is_a() == "IfcStructuralSurfaceMember":
        data["material"] = None
        if materialset is not None and materialset.is_a("IfcMaterial"):
            data["material"] = materialset
        elif materialset is not None and materialset.is_a("IfcMaterialLayerSet") and materialset.MaterialLayers:
            data["material"] = materialset.MaterialLayers[0].Material
    data["material_set"] = materialset
    return data


def check_member_data(units: Units, members: list[dict]):
    """The analysis needs, for every member, a material that states a YoungModulus; for a curve member, a
    profile whose section ifc2ca can write; for a surface member, a Thickness above zero. Members without them
    raise Ifc2CAError before any file is written, naming them, their material or their profile, and so does a curve
    member of the type LOAD_TRANSFER, which is one for surfaces (load_transfer). A section value a profile's properties
    leave out and its shape gives is logged as a warning."""
    lines, materials, profiles = [], {}, {}
    for member in members:
        lines += _member_lines(units, member, materials, profiles)
    lines += _material_lines(materials)
    lines += _profile_lines(units, profiles)
    if lines:
        raise Ifc2CAError(
            "\n".join(
                [
                    f"{len(lines)} item(s) lack what the analysis needs: a material with a YoungModulus for "
                    "every member, a section for every curve member and a thickness above zero for every "
                    "surface member:",
                    *lines,
                ]
            )
        )


def _member_lines(units: Units, member: dict, materials: dict, profiles: dict) -> list[str]:
    """What a member lacks, as lines of the refusal. The material and the profile it states are added to materials
    and profiles with its name, to be checked once for all the members that use them."""
    where = message_name(member["ref_id"], member.get("Name"))
    if member["ObjectType"] == "LOAD_TRANSFER":
        return [
            f"{where}: it is a LOAD_TRANSFER curve member. Only a surface member passes its loads on to its edges, "
            "without stiffness of its own"
        ]
    curve = member["geometry_type"] == "Edge"
    lines = _material_set_lines(where, member, curve, materials, profiles)
    if not curve and member["Thickness"] is None:
        lines.append(f"{where}: its Thickness is unset")
    elif not curve and member["Thickness"] <= 0.0:
        thickness = units.shown(member["Thickness"], "LENGTHUNIT")
        lines.append(f"{where}: its Thickness is {thickness}, where it must be above zero")
    return lines


def _material_set_lines(where: str, member: dict, curve: bool, materials: dict, profiles: dict) -> list[str]:
    """What a member's material set lacks, as lines of the refusal: a curve member needs a profile set with a
    material and a profile, a surface member an IfcMaterial or a layer set with a material."""
    materialset, material = member["material_set"], member["material"]
    if materialset is None:
        return [f"{where}: it has no material"]
    if curve and materialset.is_a("IfcMaterial"):
        return [
            f"{where}: its material is an IfcMaterial, which gives no section. Give it an "
            "IfcMaterialProfileSet with a material and a profile"
        ]
    if curve and not materialset.is_a("IfcMaterialProfileSet"):
        return [
            f"{where}: its material is an {materialset.is_a()}. Give it an IfcMaterialProfileSet with a "
            "material and a profile"
        ]
    if not curve and not materialset.is_a("IfcMaterial") and not materialset.is_a("IfcMaterialLayerSet"):
        return [f"{where}: its material is an {materialset.is_a()}. Give it an IfcMaterial"]
    lines = []
    if material is None:
        lines.append(f"{where}: its {materialset.is_a()} states no material")
    else:
        materials.setdefault(material, []).append(where)
    if curve and member["profile"] is None:
        lines.append(f"{where}: its IfcMaterialProfileSet states no profile")
    elif curve:
        profiles.setdefault(member["profile"], []).append(where)
    return lines


def warn_limited_types(members: list[dict]):
    """Log a warning naming the curve members whose predefined type carries less than a beam (_LIMITED_TYPES), and
    when the results hold all the same."""
    found = {}
    for member in members:
        if member["PredefinedType"] in _LIMITED_TYPES:
            names = found.setdefault(member["PredefinedType"], [])
            names.append(message_name(member["ref_id"], member.get("Name")))
    if not found:
        return
    lines = [f"{len(names)} {kind}, {_LIMITED_TYPES[kind]}: {_first(names)}" for kind, names in found.items()]
    logger.warning(
        "\n".join(
            [
                f"{sum(map(len, found.values()))} member(s) are run as beams, which carry more than their predefined "
                "type says. The results of a load case or combination hold where every one of them stays within its "
                "type:",
                *lines,
            ]
        )
    )


def _first(names: list[str]) -> str:
    """The first three names, and how many more there are."""
    return ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")


def _used_by(names: list[str]) -> str:
    return f"used by {_first(names)}"


def _material_lines(materials: dict) -> list[str]:
    """The materials that state no YoungModulus, as lines of the refusal, each with the members that use it."""
    lines = []
    for material, names in materials.items():
        psets = ifcopenshell.util.element.get_psets(material).values()
        if not any(p.get("YoungModulus") is not None for p in psets):
            lines.append(f"material {material.Name!r}, {_used_by(names)}: it states no YoungModulus")
    return lines


def _profile_lines(units: Units, profiles: dict) -> list[str]:
    """The profiles whose section ifc2ca cannot write, as lines of the refusal, each with the members that use
    it. A section value a profile's properties leave out and its shape gives is logged as a warning."""
    lines = []
    for profile, names in profiles.items():
        parsed = parse_profile(units, profile)
        name = f"profile {profile.ProfileName!r} ({profile.is_a()}), {_used_by(names)}"
        section = parsed["section"]
        if section is None and not _is_rectangle(parsed):
            lines.append(
                f"{name}: ifc2ca has no formula for its shape. Give it a Pset_ProfileMechanical with "
                f"{', '.join(SECTION_PROPERTIES)}"
            )
        elif section is not None and (missing := [key for key in SECTION_PROPERTIES if key not in section]):
            lines.append(
                f"{name}: its properties state no {', '.join(missing)}, and ifc2ca has no formula for its shape "
                "to give them. Add them to its Pset_ProfileMechanical"
            )
        elif parsed["section_filled"]:
            logger.warning(
                "%s: its properties state no %s, taken from its dimensions",
                name,
                ", ".join(parsed["section_filled"]),
            )
    return lines


def _table(entities: set, parse, members: list[dict], key: str) -> dict:
    """The entities parsed, by ref_id, each with the ref_ids of the members whose key names it
    (related_members)."""
    table = dict(zip([ref_id(entity) for entity in entities], [parse(entity) for entity in entities], strict=True))
    for entry in table.values():
        entry["related_members"] = [member["ref_id"] for member in members if entry["id"] == member[key].id()]
    return table


def build_db(units: Units, members: list[dict]) -> dict:
    """The tables of the members' materials, material sets and profiles, each by ref_id with the members that use
    it."""
    curves = [member for member in members if member["geometry_type"] == "Edge"]
    materials = _table({member["material"] for member in members}, partial(parse_material, units), members, "material")
    material_sets = _table(
        {member["material_set"] for member in members}, partial(parse_material, units), members, "material_set"
    )
    profiles = _table({member["profile"] for member in curves}, partial(parse_profile, units), curves, "profile")
    return {"materials": materials, "profiles": profiles, "material_sets": material_sets}
