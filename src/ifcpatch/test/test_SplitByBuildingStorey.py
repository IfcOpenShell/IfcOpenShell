# This file was generated with the assistance of an AI coding tool.
# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2026 Dion Moult <dion@thinkmoult.com>
#
# This file is part of IfcOpenShell.
#
# IfcOpenShell is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# IfcOpenShell is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with IfcOpenShell.  If not, see <http://www.gnu.org/licenses/>.

from collections import Counter
from pathlib import Path

import ifcopenshell
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.feature
import ifcopenshell.api.geometry
import ifcopenshell.api.group
import ifcopenshell.api.material
import ifcopenshell.api.nest
import ifcopenshell.api.owner
import ifcopenshell.api.owner.settings
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.structural
import ifcopenshell.api.system
import ifcopenshell.api.type
import ifcopenshell.api.unit
import ifcopenshell.guid
import ifcopenshell.util.placement
import ifcopenshell.util.structural
import ifcopenshell.validate
import numpy as np
import pytest

import ifcpatch
import test.bootstrap


def _validation_errors(ifc_file: ifcopenshell.file, express_rules: bool = True) -> list[dict]:
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(ifc_file, logger, express_rules=express_rules)
    return logger.statements


def _assert_valid_split(
    source_ifc: ifcopenshell.file, split_ifc: ifcopenshell.file, express_rules: bool = True
) -> None:
    source_counts = Counter(
        (s.get("type"), s.get("attribute")) for s in _validation_errors(source_ifc, express_rules=express_rules)
    )
    split_errors = _validation_errors(split_ifc, express_rules=express_rules)
    split_counts = Counter((s.get("type"), s.get("attribute")) for s in split_errors)
    excess = [(key, count, source_counts[key]) for key, count in split_counts.items() if count > source_counts[key]]
    assert excess == [], f"Split introduced schema/rule validation errors: {excess}\nAll: {split_errors}"
    for rel in split_ifc.by_type("IfcRelationship"):
        for idx in range(4, len(rel)):
            val = rel[idx]
            if isinstance(val, tuple) and len(val) == 0:
                attr_name = rel.attribute_name(idx)
                assert attr_name in ("RelatingPriorities", "RelatedPriorities"), (
                    f"Empty collection {rel.is_a()}.{attr_name} on {rel}"
                )


class TestSplitByBuildingStorey(test.bootstrap.IFC4):
    def _create_two_storey_skeleton(self):
        project = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcProject", name="Project")
        site = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcSite", name="Site")
        building = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcBuilding", name="Building")
        storey1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcBuildingStorey", name="Level1")
        storey2 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcBuildingStorey", name="Level2")
        ifcopenshell.api.aggregate.assign_object(self.file, products=[site], relating_object=project)
        ifcopenshell.api.aggregate.assign_object(self.file, products=[building], relating_object=site)
        ifcopenshell.api.aggregate.assign_object(self.file, products=[storey1, storey2], relating_object=building)
        return project, site, building, storey1, storey2

    def test_preserves_aggregate_parts_and_openings_and_fillings(self, tmp_path: Path):
        _, _, _, storey1, storey2 = self._create_two_storey_skeleton()

        # Storey 1: wall + opening + window (contained in storey1), curtain wall + aggregated member & plate,
        # nested assembly part, projection element, covering, and space containing furniture.
        wall1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall", name="Wall1")
        opening1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcOpeningElement", name="Opening1")
        window1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWindow", name="Window1")
        ifcopenshell.api.spatial.assign_container(self.file, products=[wall1, window1], relating_structure=storey1)
        ifcopenshell.api.feature.add_feature(self.file, feature=opening1, element=wall1)
        ifcopenshell.api.feature.add_filling(self.file, opening=opening1, element=window1)

        opening1_unfilled = ifcopenshell.api.root.create_entity(
            self.file, ifc_class="IfcOpeningElement", name="Opening1Unfilled"
        )
        ifcopenshell.api.feature.add_feature(self.file, feature=opening1_unfilled, element=wall1)

        projection1 = ifcopenshell.api.root.create_entity(
            self.file, ifc_class="IfcProjectionElement", name="Projection1"
        )
        ifcopenshell.api.feature.add_feature(self.file, feature=projection1, element=wall1)

        cw1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcCurtainWall", name="CW1")
        plate1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcPlate", name="Plate1")
        member1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcMember", name="Member1")
        fastener1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcMechanicalFastener", name="Fastener1")
        ifcopenshell.api.spatial.assign_container(self.file, products=[cw1], relating_structure=storey1)
        ifcopenshell.api.aggregate.assign_object(self.file, products=[plate1, member1], relating_object=cw1)
        ifcopenshell.api.nest.assign_object(self.file, related_objects=[fastener1], relating_object=member1)

        space1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcSpace", name="Room1")
        ifcopenshell.api.aggregate.assign_object(self.file, products=[space1], relating_object=storey1)
        chair1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcFurnishingElement", name="Chair1")
        ifcopenshell.api.spatial.assign_container(self.file, products=[chair1], relating_structure=space1)

        # Space-centric and element-centric coverings (not directly in ContainedInStructure)
        ceiling1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcCovering", name="Ceiling1")
        space_attr = "RelatedSpace" if self.file.schema == "IFC2X3" else "RelatingSpace"
        self.file.create_entity(
            "IfcRelCoversSpaces",
            GlobalId=ifcopenshell.guid.new(),
            OwnerHistory=space1.OwnerHistory,
            **{space_attr: space1, "RelatedCoverings": [ceiling1]},
        )
        cladding1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcCovering", name="Cladding1")
        self.file.create_entity(
            "IfcRelCoversBldgElements",
            GlobalId=ifcopenshell.guid.new(),
            OwnerHistory=wall1.OwnerHistory,
            RelatingBuildingElement=wall1,
            RelatedCoverings=[cladding1],
        )

        # Storey 2: wall + opening + door (not directly contained in storey2, only via filling)
        wall2 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall", name="Wall2")
        opening2 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcOpeningElement", name="Opening2")
        door2 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcDoor", name="Door2")
        ifcopenshell.api.spatial.assign_container(self.file, products=[wall2], relating_structure=storey2)
        ifcopenshell.api.feature.add_feature(self.file, feature=opening2, element=wall2)
        ifcopenshell.api.feature.add_filling(self.file, opening=opening2, element=door2)

        unassigned = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall", name="Unassigned")

        # Shared wall type + shared pset across storeys (both single-rel and multi-rel)
        wall_type = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWallType", name="WT1")
        ifcopenshell.api.type.assign_type(self.file, related_objects=[wall1, wall2], relating_type=wall_type)
        concrete = ifcopenshell.api.material.add_material(self.file, name="Concrete")
        ifcopenshell.api.material.assign_material(self.file, products=[wall_type], material=concrete)
        pset = ifcopenshell.api.pset.add_pset(self.file, product=wall1, name="Pset_WallCommon")
        ifcopenshell.api.pset.edit_pset(self.file, pset=pset, properties={"Reference": "W1"})
        self.file.create_entity(
            "IfcRelDefinesByProperties",
            GlobalId=ifcopenshell.guid.new(),
            OwnerHistory=wall2.OwnerHistory,
            RelatedObjects=[wall2],
            RelatingPropertyDefinition=pset,
        )
        shared_pset = self.file.create_entity(
            "IfcPropertySet",
            GlobalId=ifcopenshell.guid.new(),
            OwnerHistory=wall1.OwnerHistory,
            Name="Pset_Shared",
            HasProperties=[
                self.file.create_entity(
                    "IfcPropertySingleValue",
                    Name="Flag",
                    NominalValue=self.file.create_entity("IfcBoolean", True),
                )
            ],
        )
        self.file.create_entity(
            "IfcRelDefinesByProperties",
            GlobalId=ifcopenshell.guid.new(),
            OwnerHistory=wall1.OwnerHistory,
            RelatedObjects=[wall1, wall2],
            RelatingPropertyDefinition=shared_pset,
        )

        # Intra-storey and cross-storey path connections
        wall1b = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall", name="Wall1B")
        ifcopenshell.api.spatial.assign_container(self.file, products=[wall1b], relating_structure=storey1)
        self.file.create_entity(
            "IfcRelConnectsPathElements",
            GlobalId=ifcopenshell.guid.new(),
            OwnerHistory=wall1.OwnerHistory,
            RelatingElement=wall1,
            RelatedElement=wall1b,
            RelatingPriorities=[],
            RelatedPriorities=[],
            RelatedConnectionType="ATSTART",
            RelatingConnectionType="ATEND",
        )
        self.file.create_entity(
            "IfcRelConnectsPathElements",
            GlobalId=ifcopenshell.guid.new(),
            OwnerHistory=wall1.OwnerHistory,
            RelatingElement=wall1,
            RelatedElement=wall2,
            RelatingPriorities=[],
            RelatedPriorities=[],
            RelatedConnectionType="ATSTART",
            RelatingConnectionType="ATEND",
        )

        orig_element_count = len(self.file.by_type("IfcElement"))

        ifcpatch.execute({"file": self.file, "recipe": "SplitByBuildingStorey", "arguments": [str(tmp_path)]})

        assert len(self.file.by_type("IfcElement")) == orig_element_count

        out1 = ifcopenshell.open(str(tmp_path / "0-Level1.ifc"))
        out2 = ifcopenshell.open(str(tmp_path / "1-Level2.ifc"))

        _assert_valid_split(self.file, out1)
        _assert_valid_split(self.file, out2)

        guids1 = {e.GlobalId for e in out1.by_type("IfcElement")}
        assert guids1 == {
            wall1.GlobalId,
            wall1b.GlobalId,
            opening1.GlobalId,
            opening1_unfilled.GlobalId,
            window1.GlobalId,
            projection1.GlobalId,
            cw1.GlobalId,
            plate1.GlobalId,
            member1.GlobalId,
            fastener1.GlobalId,
            chair1.GlobalId,
            ceiling1.GlobalId,
            cladding1.GlobalId,
        }
        assert unassigned.GlobalId not in guids1

        assert {s.GlobalId for s in out1.by_type("IfcBuildingStorey")} == {storey1.GlobalId}
        assert {s.GlobalId for s in out1.by_type("IfcSpace")} == {space1.GlobalId}

        voids1 = out1.by_type("IfcRelVoidsElement")
        assert len(voids1) == 2
        assert all(r.RelatingBuildingElement is not None and r.RelatedOpeningElement is not None for r in voids1)
        fills1 = out1.by_type("IfcRelFillsElement")
        assert len(fills1) == 1
        assert fills1[0].RelatingOpeningElement.GlobalId == opening1.GlobalId
        assert fills1[0].RelatedBuildingElement.GlobalId == window1.GlobalId
        projs1 = out1.by_type("IfcRelProjectsElement")
        assert len(projs1) == 1
        assert projs1[0].RelatedFeatureElement.GlobalId == projection1.GlobalId

        conns1 = out1.by_type("IfcRelConnectsPathElements")
        assert len(conns1) == 1
        assert {conns1[0].RelatingElement.GlobalId, conns1[0].RelatedElement.GlobalId} == {
            wall1.GlobalId,
            wall1b.GlobalId,
        }

        assert len(out1.by_type("IfcMaterial")) == 1
        assert {p.Name for p in out1.by_type("IfcPropertySet")} == {"Pset_WallCommon", "Pset_Shared"}

        guids2 = {e.GlobalId for e in out2.by_type("IfcElement")}
        assert guids2 == {wall2.GlobalId, opening2.GlobalId, door2.GlobalId}
        assert {s.GlobalId for s in out2.by_type("IfcBuildingStorey")} == {storey2.GlobalId}
        assert not out2.by_type("IfcSpace")
        assert len(out2.by_type("IfcRelVoidsElement")) == 1
        assert len(out2.by_type("IfcRelFillsElement")) == 1
        assert not out2.by_type("IfcRelConnectsPathElements")
        assert len(out2.by_type("IfcMaterial")) == 1
        assert {p.Name for p in out2.by_type("IfcPropertySet")} == {"Pset_WallCommon", "Pset_Shared"}

    def test_cross_storey_filling_and_placement_rebase(self, tmp_path: Path):
        _, _, _, storey1, storey2 = self._create_two_storey_skeleton()
        ifcopenshell.api.unit.assign_unit(self.file, length={"is_metric": True, "raw": "METERS"})

        # Wall + opening on storey1, window explicitly contained in storey2 but placed relative to opening1
        wall1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall", name="Wall1")
        opening1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcOpeningElement", name="Opening1")
        window2 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWindow", name="Window2")
        ifcopenshell.api.spatial.assign_container(self.file, products=[wall1], relating_structure=storey1)
        ifcopenshell.api.spatial.assign_container(self.file, products=[window2], relating_structure=storey2)
        ifcopenshell.api.feature.add_feature(self.file, feature=opening1, element=wall1)
        ifcopenshell.api.feature.add_filling(self.file, opening=opening1, element=window2)

        m_storey1 = np.eye(4)
        m_storey1[:3, 3] = [0.0, 0.0, 3.0]
        ifcopenshell.api.geometry.edit_object_placement(self.file, product=storey1, matrix=m_storey1)
        m_wall1 = np.eye(4)
        m_wall1[:3, 3] = [1.0, 2.0, 3.0]
        ifcopenshell.api.geometry.edit_object_placement(self.file, product=wall1, matrix=m_wall1)
        m_opening1 = np.eye(4)
        m_opening1[:3, 3] = [4.0, 2.0, 4.0]
        ifcopenshell.api.geometry.edit_object_placement(self.file, product=opening1, matrix=m_opening1)
        m_window2 = np.eye(4)
        m_window2[:3, 3] = [4.0, 2.5, 4.0]
        ifcopenshell.api.geometry.edit_object_placement(self.file, product=window2, matrix=m_window2)
        # Attach window2 placement directly to opening1 placement
        rel_mat = np.linalg.inv(m_opening1) @ m_window2
        window2.ObjectPlacement.PlacementRelTo = opening1.ObjectPlacement
        window2.ObjectPlacement.RelativePlacement = self.file.create_entity(
            "IfcAxis2Placement3D",
            Location=self.file.create_entity("IfcCartesianPoint", [float(v) for v in rel_mat[:3, 3]]),
            Axis=self.file.create_entity("IfcDirection", [float(v) for v in rel_mat[:3, 2]]),
            RefDirection=self.file.create_entity("IfcDirection", [float(v) for v in rel_mat[:3, 0]]),
        )

        ifcpatch.execute({"file": self.file, "recipe": "SplitByBuildingStorey", "arguments": [str(tmp_path)]})

        out1 = ifcopenshell.open(str(tmp_path / "0-Level1.ifc"))
        out2 = ifcopenshell.open(str(tmp_path / "1-Level2.ifc"))
        _assert_valid_split(self.file, out1)
        _assert_valid_split(self.file, out2)

        assert {e.GlobalId for e in out1.by_type("IfcElement")} == {wall1.GlobalId, opening1.GlobalId}
        assert not out1.by_type("IfcRelFillsElement")
        assert len(out1.by_type("IfcRelVoidsElement")) == 1

        assert {e.GlobalId for e in out2.by_type("IfcElement")} == {window2.GlobalId}
        assert not out2.by_type("IfcRelFillsElement")
        assert not out2.by_type("IfcRelVoidsElement")
        win2_out = out2.by_guid(window2.GlobalId)
        assert np.allclose(ifcopenshell.util.placement.get_placement(win2_out.ObjectPlacement), m_window2)
        # Every IfcLocalPlacement in out2 must belong to a surviving product (IFC2X3 PlacesObject SET [1:1]).
        for pl in out2.by_type("IfcLocalPlacement"):
            assert len(pl.PlacesObject) == 1

    def test_reciprocal_space_boundaries_do_not_crash(self, tmp_path: Path):
        if self.file.schema == "IFC2X3":
            pytest.skip("IfcRelSpaceBoundary2ndLevel does not exist in IFC2X3")
        _, _, _, storey1, storey2 = self._create_two_storey_skeleton()
        space1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcSpace", name="S1")
        space1b = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcSpace", name="S1B")
        space2 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcSpace", name="S2")
        ifcopenshell.api.aggregate.assign_object(self.file, products=[space1, space1b], relating_object=storey1)
        ifcopenshell.api.aggregate.assign_object(self.file, products=[space2], relating_object=storey2)
        wall1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall", name="W1")
        slab2 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcSlab", name="Slab2")
        ifcopenshell.api.spatial.assign_container(self.file, products=[wall1], relating_structure=storey1)
        ifcopenshell.api.spatial.assign_container(self.file, products=[slab2], relating_structure=storey2)

        # Same-storey reciprocal pair
        sb_a = self.file.create_entity(
            "IfcRelSpaceBoundary2ndLevel",
            GlobalId=ifcopenshell.guid.new(),
            RelatingSpace=space1,
            RelatedBuildingElement=wall1,
            PhysicalOrVirtualBoundary="PHYSICAL",
            InternalOrExternalBoundary="INTERNAL",
        )
        sb_b = self.file.create_entity(
            "IfcRelSpaceBoundary2ndLevel",
            GlobalId=ifcopenshell.guid.new(),
            RelatingSpace=space1b,
            RelatedBuildingElement=wall1,
            PhysicalOrVirtualBoundary="PHYSICAL",
            InternalOrExternalBoundary="INTERNAL",
        )
        sb_a.CorrespondingBoundary = sb_b
        sb_b.CorrespondingBoundary = sb_a

        # Cross-storey reciprocal pair
        sb_c1 = self.file.create_entity(
            "IfcRelSpaceBoundary2ndLevel",
            GlobalId=ifcopenshell.guid.new(),
            RelatingSpace=space1,
            RelatedBuildingElement=None,
            PhysicalOrVirtualBoundary="VIRTUAL",
            InternalOrExternalBoundary="INTERNAL",
        )
        sb_c2 = self.file.create_entity(
            "IfcRelSpaceBoundary2ndLevel",
            GlobalId=ifcopenshell.guid.new(),
            RelatingSpace=space2,
            RelatedBuildingElement=None,
            PhysicalOrVirtualBoundary="VIRTUAL",
            InternalOrExternalBoundary="INTERNAL",
        )
        sb_c1.CorrespondingBoundary = sb_c2
        sb_c2.CorrespondingBoundary = sb_c1

        ifcpatch.execute({"file": self.file, "recipe": "SplitByBuildingStorey", "arguments": [str(tmp_path)]})

        out1 = ifcopenshell.open(str(tmp_path / "0-Level1.ifc"))
        out2 = ifcopenshell.open(str(tmp_path / "1-Level2.ifc"))
        _assert_valid_split(self.file, out1)
        _assert_valid_split(self.file, out2)

        assert out1.by_guid(sb_a.GlobalId).CorrespondingBoundary.GlobalId == sb_b.GlobalId
        assert out1.by_guid(sb_b.GlobalId).CorrespondingBoundary.GlobalId == sb_a.GlobalId
        assert out1.by_guid(sb_c1.GlobalId).CorrespondingBoundary is None
        assert out2.by_guid(sb_c2.GlobalId).CorrespondingBoundary is None

    def test_prunes_unused_type_geometry_and_properties_with_shared_material(self, tmp_path: Path, monkeypatch):
        if self.file.schema == "IFC2X3":
            application = ifcopenshell.api.owner.add_application(self.file)
            monkeypatch.setattr(ifcopenshell.api.owner.settings, "get_application", lambda file: application)
        _, _, _, storey1, storey2 = self._create_two_storey_skeleton()
        ifcopenshell.api.unit.assign_unit(self.file, length={"is_metric": True, "raw": "METERS"})
        model = ifcopenshell.api.context.add_context(self.file, context_type="Model")
        body = ifcopenshell.api.context.add_context(
            self.file, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model
        )
        types = []
        for i, storey in enumerate((storey1, storey2), start=1):
            wall = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall")
            ifcopenshell.api.spatial.assign_container(self.file, products=[wall], relating_structure=storey)
            wall_type = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWallType", name=f"T{i}")
            types.append(wall_type)
            rep = ifcopenshell.api.geometry.add_wall_representation(self.file, context=body, height=float(i))
            ifcopenshell.api.geometry.assign_representation(self.file, product=wall_type, representation=rep)
            ifcopenshell.api.type.assign_type(
                self.file, related_objects=[wall], relating_type=wall_type, should_map_representations=False
            )
            pset = ifcopenshell.api.pset.add_pset(self.file, product=wall_type, name=f"Properties{i}")
            ifcopenshell.api.pset.edit_pset(self.file, pset=pset, properties={"Code": wall_type.Name})

        material = ifcopenshell.api.material.add_material(self.file, name="Concrete")
        ifcopenshell.api.material.assign_material(self.file, products=types, material=material)
        (rel,) = self.file.by_type("IfcRelAssociatesMaterial")
        assert set(rel.RelatedObjects) == set(types)
        source = self.file.to_string()
        ifcpatch.execute({"file": self.file, "recipe": "SplitByBuildingStorey", "arguments": [str(tmp_path)]})
        assert self.file.to_string() == source

        for i in (1, 2):
            out = ifcopenshell.open(tmp_path / f"{i - 1}-Level{i}.ifc")
            (kept,) = out.by_type("IfcTypeObject")
            assert kept.Name == f"T{i}"
            assert out.by_type("IfcRelAssociatesMaterial")[0].RelatedObjects == (kept,)
            (rep_map,) = out.by_type("IfcRepresentationMap")
            assert kept.RepresentationMaps == (rep_map,)
            assert out.by_type("IfcShapeRepresentation") == (rep_map.MappedRepresentation,)
            assert [solid.Depth for solid in out.by_type("IfcExtrudedAreaSolid")] == [float(i)]
            (pset,) = out.by_type("IfcPropertySet")
            assert kept.HasPropertySets == (pset,)
            assert pset.Name == f"Properties{i}"
            assert [prop.NominalValue.wrappedValue for prop in out.by_type("IfcPropertySingleValue")] == [kept.Name]
            assert not _validation_errors(out, express_rules=True)

    def test_preserves_layers_groups_systems_and_prunes_unused_types(self, tmp_path: Path):
        project, _, building, storey1, storey2 = self._create_two_storey_skeleton()
        ctx = ifcopenshell.api.context.add_context(self.file, context_type="Model")
        wall1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall", name="Wall1")
        wall2 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall", name="Wall2")
        ifcopenshell.api.spatial.assign_container(self.file, products=[wall1], relating_structure=storey1)
        ifcopenshell.api.spatial.assign_container(self.file, products=[wall2], relating_structure=storey2)

        # Geometry + shared presentation layer assignment across storeys + geometry profile with properties
        profile1 = self.file.create_entity("IfcRectangleProfileDef", ProfileType="AREA", XDim=1.0, YDim=0.2)
        if self.file.schema == "IFC2X3":
            self.file.create_entity("IfcGeneralProfileProperties", ProfileDefinition=profile1, Perimeter=2.4)
        else:
            self.file.create_entity(
                "IfcExternalReferenceRelationship",
                RelatingReference=self.file.create_entity("IfcClassificationReference", Identification="R1"),
                RelatedResourceObjects=[profile1],
            )
            self.file.create_entity(
                "IfcProfileProperties",
                Name="Pset_Profile",
                Properties=[
                    self.file.create_entity(
                        "IfcPropertySingleValue",
                        Name="Code",
                        NominalValue=self.file.create_entity("IfcLabel", "R1"),
                    )
                ],
                ProfileDefinition=profile1,
            )
        extrusion1 = self.file.create_entity(
            "IfcExtrudedAreaSolid",
            SweptArea=profile1,
            ExtrudedDirection=self.file.create_entity("IfcDirection", (0.0, 0.0, 1.0)),
            Depth=3.0,
        )
        rep1 = self.file.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=ctx,
            RepresentationIdentifier="Body",
            RepresentationType="SweptSolid",
            Items=[extrusion1],
        )
        ifcopenshell.api.geometry.edit_object_placement(self.file, product=wall1, matrix=np.eye(4))
        wall1.Representation = self.file.create_entity("IfcProductDefinitionShape", Representations=[rep1])

        profile2 = self.file.create_entity("IfcRectangleProfileDef", ProfileType="AREA", XDim=2.0, YDim=0.2)
        extrusion2 = self.file.create_entity(
            "IfcExtrudedAreaSolid",
            SweptArea=profile2,
            ExtrudedDirection=self.file.create_entity("IfcDirection", (0.0, 0.0, 1.0)),
            Depth=3.0,
        )
        rep2 = self.file.create_entity(
            "IfcShapeRepresentation",
            ContextOfItems=ctx,
            RepresentationIdentifier="Body",
            RepresentationType="SweptSolid",
            Items=[extrusion2],
        )
        ifcopenshell.api.geometry.edit_object_placement(self.file, product=wall2, matrix=np.eye(4))
        wall2.Representation = self.file.create_entity("IfcProductDefinitionShape", Representations=[rep2])

        self.file.create_entity("IfcPresentationLayerAssignment", Name="A-WALL", AssignedItems=[rep1, rep2])

        # Nested group hierarchy (with an excluded sibling group on storey2) + group property set
        parent_group = ifcopenshell.api.group.add_group(self.file, name="ParentGroup")
        child_group = ifcopenshell.api.group.add_group(self.file, name="ChildGroup")
        sibling_group = ifcopenshell.api.group.add_group(self.file, name="Storey2OnlyGroup")
        ifcopenshell.api.group.assign_group(self.file, products=[child_group, sibling_group], group=parent_group)
        ifcopenshell.api.group.assign_group(self.file, products=[wall1, wall2], group=child_group)
        ifcopenshell.api.group.assign_group(self.file, products=[wall2], group=sibling_group)
        group_pset = ifcopenshell.api.pset.add_pset(self.file, product=child_group, name="Pset_GroupCustom")
        ifcopenshell.api.pset.edit_pset(self.file, pset=group_pset, properties={"Tag": "G1"})

        # System servicing building whose ONLY member is on storey2 (must not fail IFC2X3 IsGroupedBy on storey1)
        sys2 = ifcopenshell.api.system.add_system(self.file, ifc_class="IfcSystem")
        sys2.Name = "Sys2"
        ifcopenshell.api.system.assign_system(self.file, products=[wall2], system=sys2)
        self.file.create_entity(
            "IfcRelServicesBuildings",
            GlobalId=ifcopenshell.guid.new(),
            OwnerHistory=building.OwnerHistory,
            RelatingSystem=sys2,
            RelatedBuildings=[building],
        )

        # Declared unused type on storey2 (must not leak into storey1)
        unused_type = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWallType", name="Storey2OnlyType")
        ifcopenshell.api.type.assign_type(self.file, related_objects=[wall2], relating_type=unused_type)
        if self.file.schema != "IFC2X3":
            self.file.create_entity(
                "IfcRelDeclares",
                GlobalId=ifcopenshell.guid.new(),
                RelatingContext=project,
                RelatedDefinitions=[unused_type],
            )
            zone1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcSpatialZone", name="Zone1")
            self.file.create_entity(
                "IfcRelReferencedInSpatialStructure",
                GlobalId=ifcopenshell.guid.new(),
                RelatedElements=[zone1],
                RelatingStructure=storey1,
            )

        ifcpatch.execute({"file": self.file, "recipe": "SplitByBuildingStorey", "arguments": [str(tmp_path)]})

        out1 = ifcopenshell.open(str(tmp_path / "0-Level1.ifc"))
        out2 = ifcopenshell.open(str(tmp_path / "1-Level2.ifc"))
        _assert_valid_split(self.file, out1)
        _assert_valid_split(self.file, out2)

        # Presentation layer preserved with ONLY storey1's representation (no leaked geometry)
        layers1 = out1.by_type("IfcPresentationLayerAssignment")
        assert len(layers1) == 1
        assert len(layers1[0].AssignedItems) == 1
        assert len(out1.by_type("IfcExtrudedAreaSolid")) == 1

        # Nested group hierarchy + group pset survive
        assert {g.Name for g in out1.by_type("IfcGroup")} == {"ParentGroup", "ChildGroup"}
        assert any(p.Name == "Pset_GroupCustom" for p in out1.by_type("IfcPropertySet"))

        # Empty system removed from storey1, retained on storey2
        assert not out1.by_type("IfcSystem")
        assert len(out2.by_type("IfcSystem")) == 1

        # Unused type pruned from storey1, kept on storey2
        assert not out1.by_type("IfcWallType")
        assert len(out2.by_type("IfcWallType")) == 1

        assert len(out1.by_type("IfcProfileProperties")) == 1
        if self.file.schema != "IFC2X3":
            (reference,) = out1.by_type("IfcExternalReferenceRelationship")
            assert reference.RelatingReference.Identification == "R1"
            assert reference.RelatedResourceObjects == (out1.by_type("IfcProfileDef")[0],)
            assert not out2.by_type("IfcExternalReferenceRelationship")
            assert len(out1.by_type("IfcSpatialZone")) == 1
            assert not out2.by_type("IfcSpatialZone")

    def test_grid_placement_retains_referenced_grid(self, tmp_path: Path):
        _, _, _, storey1, storey2 = self._create_two_storey_skeleton()
        grid1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcGrid", name="Grid1")
        ifcopenshell.api.spatial.assign_container(self.file, products=[grid1], relating_structure=storey1)
        p0 = self.file.create_entity("IfcCartesianPoint", (0.0, 0.0))
        p1 = self.file.create_entity("IfcCartesianPoint", (10.0, 0.0))
        p2 = self.file.create_entity("IfcCartesianPoint", (0.0, 10.0))
        axis_u = self.file.create_entity(
            "IfcGridAxis", AxisTag="A", AxisCurve=self.file.create_entity("IfcPolyline", [p0, p1]), SameSense=True
        )
        axis_v = self.file.create_entity(
            "IfcGridAxis", AxisTag="1", AxisCurve=self.file.create_entity("IfcPolyline", [p0, p2]), SameSense=True
        )
        grid1.UAxes = [axis_u]
        grid1.VAxes = [axis_v]
        vgi = self.file.create_entity(
            "IfcVirtualGridIntersection", IntersectingAxes=[axis_u, axis_v], OffsetDistances=[0.0, 0.0]
        )
        col2 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcColumn", name="Col2")
        ifcopenshell.api.spatial.assign_container(self.file, products=[col2], relating_structure=storey2)
        col2.ObjectPlacement = self.file.create_entity("IfcGridPlacement", PlacementLocation=vgi)

        ifcpatch.execute({"file": self.file, "recipe": "SplitByBuildingStorey", "arguments": [str(tmp_path)]})

        out2 = ifcopenshell.open(str(tmp_path / "1-Level2.ifc"))
        _assert_valid_split(self.file, out2)
        assert {g.GlobalId for g in out2.by_type("IfcGrid")} == {grid1.GlobalId}

    def test_preserves_self_weight_load_case_and_combination_factors(self, tmp_path: Path):
        _, _, building, storey1, storey2 = self._create_two_storey_skeleton()
        wall1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall", name="Wall1")
        wall2 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcWall", name="Wall2")
        ifcopenshell.api.spatial.assign_container(self.file, products=[wall1], relating_structure=storey1)
        ifcopenshell.api.spatial.assign_container(self.file, products=[wall2], relating_structure=storey2)

        # Unrelated group whose only member is on storey2 must still be removed on storey1.
        unrelated_parent = ifcopenshell.api.group.add_group(self.file, name="ParentGroup")
        unrelated_empty = ifcopenshell.api.group.add_group(self.file, name="EmptyGroup")
        ifcopenshell.api.group.assign_group(self.file, products=[wall1, unrelated_empty], group=unrelated_parent)
        ifcopenshell.api.group.assign_group(self.file, products=[wall2], group=unrelated_empty)

        # Retained analysis model with a structural member (structural items resolve to no storey
        # container, so Member1 and RetainedModel survive in both split outputs).
        analysis_model = ifcopenshell.api.structural.add_structural_analysis_model(self.file)
        analysis_model.Name = "RetainedModel"
        ifcopenshell.api.structural.assign_to_building(
            self.file, structural_analysis_model=analysis_model, building=building
        )
        member1 = ifcopenshell.api.root.create_entity(
            self.file, ifc_class="IfcStructuralCurveMember", name="Member1", predefined_type="RIGID_JOINED_MEMBER"
        )
        ifcopenshell.api.structural.assign_structural_analysis_model(
            self.file, products=[member1], structural_analysis_model=analysis_model
        )

        # Pattern A: self-weight-only load case in LoadedBy, combined alongside a live load case
        # with an action into ULS_Direct (not directly in LoadedBy), plus a load-case property set.
        dead_direct = ifcopenshell.api.structural.add_structural_load_case(
            self.file, name="DeadDirect", action_type="PERMANENT_G", action_source="DEAD_LOAD_G"
        )
        if self.file.schema != "IFC2X3":
            dead_direct.SelfWeightCoefficients = (0.0, 0.0, -1.0)
        dead_pset = ifcopenshell.api.pset.add_pset(self.file, product=dead_direct, name="Pset_LoadCaseCustom")
        ifcopenshell.api.pset.edit_pset(self.file, pset=dead_pset, properties={"Source": "SelfWeight"})

        live_case = ifcopenshell.api.structural.add_structural_load_case(
            self.file, name="LiveCase", action_type="VARIABLE_Q", action_source="LIVE_LOAD_Q"
        )
        live_force = self.file.create_entity("IfcStructuralLoadSingleForce", ForceZ=-1000.0)
        live_action = ifcopenshell.api.root.create_entity(
            self.file, ifc_class="IfcStructuralPointAction", name="LiveAction"
        )
        live_action.AppliedLoad = live_force
        live_action.GlobalOrLocal = "GLOBAL_COORDS"
        live_action.DestabilizingLoad = False
        ifcopenshell.api.group.assign_group(self.file, products=[live_action], group=live_case)

        uls_direct = ifcopenshell.api.structural.add_structural_load_combination(
            self.file, name="ULS_Direct", purpose="ULS"
        )
        ifcopenshell.api.structural.assign_structural_load_combination(
            self.file, load_case=dead_direct, load_combination=uls_direct, factor=1.35
        )
        ifcopenshell.api.structural.assign_structural_load_combination(
            self.file, load_case=live_case, load_combination=uls_direct, factor=1.5
        )

        # Pattern B: load combination in LoadedBy referencing a self-weight-only load case (not directly in LoadedBy).
        dead_via_combo = ifcopenshell.api.structural.add_structural_load_case(
            self.file, name="DeadViaCombo", action_type="PERMANENT_G", action_source="DEAD_LOAD_G"
        )
        if self.file.schema != "IFC2X3":
            dead_via_combo.SelfWeightCoefficients = (0.0, 0.0, -1.0)
        uls_loaded = ifcopenshell.api.structural.add_structural_load_combination(
            self.file, name="ULS_Loaded", purpose="ULS"
        )
        ifcopenshell.api.structural.assign_structural_load_combination(
            self.file, load_case=dead_via_combo, load_combination=uls_loaded, factor=1.2
        )

        ifcopenshell.api.structural.assign_structural_load_group(
            self.file, load_groups=[dead_direct, uls_loaded], structural_analysis_model=analysis_model
        )

        # Pattern C: combination reached only through IfcStructuralResultGroup.ResultForLoadGroup
        # (e.g. RFEM-style models where LoadedBy is empty), grouping a self-weight-only load case.
        dead_via_result = ifcopenshell.api.structural.add_structural_load_case(
            self.file, name="DeadViaResult", action_type="PERMANENT_G", action_source="DEAD_LOAD_G"
        )
        if self.file.schema != "IFC2X3":
            dead_via_result.SelfWeightCoefficients = (0.0, 0.0, -1.0)
        uls_result = ifcopenshell.api.structural.add_structural_load_combination(
            self.file, name="ULS_Result", purpose="ULS"
        )
        ifcopenshell.api.structural.assign_structural_load_combination(
            self.file, load_case=dead_via_result, load_combination=uls_result, factor=1.4
        )
        result_group = ifcopenshell.api.root.create_entity(
            self.file, ifc_class="IfcStructuralResultGroup", name="ResultGroup"
        )
        result_group.TheoryType = "FIRST_ORDER_THEORY"
        result_group.ResultForLoadGroup = uls_result
        result_group.IsLinear = True
        reaction_force = self.file.create_entity("IfcStructuralLoadSingleForce", ForceZ=1000.0)
        reaction = ifcopenshell.api.root.create_entity(
            self.file, ifc_class="IfcStructuralPointReaction", name="Reaction1"
        )
        reaction.AppliedLoad = reaction_force
        reaction.GlobalOrLocal = "GLOBAL_COORDS"
        ifcopenshell.api.group.assign_group(self.file, products=[reaction], group=result_group)

        # Excluded analysis model (servicing building, grouped with storey2's wall2 so it becomes
        # empty on storey1) must NOT leak its load group into storey1.
        unused_model = ifcopenshell.api.structural.add_structural_analysis_model(self.file)
        unused_model.Name = "Storey2OnlyModel"
        ifcopenshell.api.structural.assign_to_building(
            self.file, structural_analysis_model=unused_model, building=building
        )
        ifcopenshell.api.group.assign_group(self.file, products=[wall2], group=unused_model)
        unused_dead = ifcopenshell.api.structural.add_structural_load_case(
            self.file, name="Storey2Dead", action_type="PERMANENT_G", action_source="DEAD_LOAD_G"
        )
        if self.file.schema != "IFC2X3":
            unused_dead.SelfWeightCoefficients = (0.0, 0.0, -1.0)
        ifcopenshell.api.structural.assign_structural_load_group(
            self.file, load_groups=[unused_dead], structural_analysis_model=unused_model
        )

        source = self.file.to_string()
        ifcpatch.execute({"file": self.file, "recipe": "SplitByBuildingStorey", "arguments": [str(tmp_path)]})
        assert self.file.to_string() == source

        out1 = ifcopenshell.open(str(tmp_path / "0-Level1.ifc"))
        out2 = ifcopenshell.open(str(tmp_path / "1-Level2.ifc"))
        _assert_valid_split(self.file, out1)
        _assert_valid_split(self.file, out2)

        # Retained model on storey1 keeps all three self-weight-only load cases, psets, and combination factors.
        models1 = out1.by_type("IfcStructuralAnalysisModel")
        assert [m.GlobalId for m in models1] == [analysis_model.GlobalId]
        assert {g.GlobalId for g in (models1[0].LoadedBy or ())} == {dead_direct.GlobalId, uls_loaded.GlobalId}

        out_dead_direct = out1.by_guid(dead_direct.GlobalId)
        out_live_case = out1.by_guid(live_case.GlobalId)
        out_dead_via_combo = out1.by_guid(dead_via_combo.GlobalId)
        out_dead_via_result = out1.by_guid(dead_via_result.GlobalId)
        out_uls_direct = out1.by_guid(uls_direct.GlobalId)
        out_uls_loaded = out1.by_guid(uls_loaded.GlobalId)
        out_uls_result = out1.by_guid(uls_result.GlobalId)

        if self.file.schema != "IFC2X3":
            for case in (out_dead_direct, out_dead_via_combo, out_dead_via_result):
                assert case.is_a("IfcStructuralLoadCase")
                assert case.SelfWeightCoefficients == (0.0, 0.0, -1.0)
            factor_rels = out1.by_type("IfcRelAssignsToGroupByFactor")
            assert len(factor_rels) == 4

        assert ifcopenshell.util.structural.get_combination_factors(out_uls_direct) == {
            out_dead_direct: 1.35,
            out_live_case: 1.5,
        }
        assert ifcopenshell.util.structural.get_combination_factors(out_uls_loaded) == {out_dead_via_combo: 1.2}
        assert ifcopenshell.util.structural.get_combination_factors(out_uls_result) == {out_dead_via_result: 1.4}
        assert any(p.Name == "Pset_LoadCaseCustom" for p in out1.by_type("IfcPropertySet"))

        # Unrelated empty group and excluded storey2 model/load group are not retained on storey1.
        group_names1 = {g.Name for g in out1.by_type("IfcGroup")}
        assert "EmptyGroup" not in group_names1
        assert "Storey2OnlyModel" not in group_names1
        assert "Storey2Dead" not in group_names1

        # Storey2 retains both the shared structural model and its storey2-only model/load case.
        models2 = {m.GlobalId: m for m in out2.by_type("IfcStructuralAnalysisModel")}
        assert set(models2) == {analysis_model.GlobalId, unused_model.GlobalId}
        assert [g.GlobalId for g in (models2[unused_model.GlobalId].LoadedBy or ())] == [unused_dead.GlobalId]

    def test_sanitizes_storey_name_for_filename(self, tmp_path: Path):
        _, _, _, storey1, storey2 = self._create_two_storey_skeleton()
        storey1.Name = "Ground/First"
        storey2.Name = "Level 2: Roof"

        ifcpatch.execute({"file": self.file, "recipe": "SplitByBuildingStorey", "arguments": [str(tmp_path)]})

        assert (tmp_path / "0-Ground_First.ifc").is_file()
        assert (tmp_path / "1-Level 2_ Roof.ifc").is_file()

    def test_output_dir_file_raises(self, tmp_path: Path):
        file_path = tmp_path / "not_a_dir.ifc"
        file_path.write_text("", encoding="utf-8")
        with pytest.raises(ValueError, match="not a directory"):
            ifcpatch.execute({"file": self.file, "recipe": "SplitByBuildingStorey", "arguments": [str(file_path)]})


class TestSplitByBuildingStoreyIFC2X3(test.bootstrap.IFC2X3, TestSplitByBuildingStorey):
    def test_preserves_ifc2x3_ports_and_optional_realizing_element(self, tmp_path: Path):
        _, _, _, storey1, storey2 = self._create_two_storey_skeleton()
        pump1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcFlowMovingDevice", name="Pump1")
        pump1b = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcFlowMovingDevice", name="Pump1B")
        pump2 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcFlowMovingDevice", name="Pump2")
        port1 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcDistributionPort", name="Port1")
        port1b = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcDistributionPort", name="Port1B")
        port2 = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcDistributionPort", name="Port2")
        ifcopenshell.api.spatial.assign_container(self.file, products=[pump1, pump1b], relating_structure=storey1)
        ifcopenshell.api.spatial.assign_container(self.file, products=[pump2], relating_structure=storey2)
        for port, el in ((port1, pump1), (port1b, pump1b), (port2, pump2)):
            self.file.create_entity(
                "IfcRelConnectsPortToElement",
                GlobalId=ifcopenshell.guid.new(),
                OwnerHistory=el.OwnerHistory,
                RelatingPort=port,
                RelatedElement=el,
            )
        # Intra-storey port connection whose OPTIONAL RealizingElement is on storey2 must survive with RealizingElement=None
        self.file.create_entity(
            "IfcRelConnectsPorts",
            GlobalId=ifcopenshell.guid.new(),
            OwnerHistory=pump1.OwnerHistory,
            RelatingPort=port1,
            RelatedPort=port1b,
            RealizingElement=pump2,
        )
        # Cross-storey port connection must be dropped
        self.file.create_entity(
            "IfcRelConnectsPorts",
            GlobalId=ifcopenshell.guid.new(),
            OwnerHistory=pump1.OwnerHistory,
            RelatingPort=port1,
            RelatedPort=port2,
        )
        # IFC2X3 IfcMechanicalMaterialProperties must survive
        steel = ifcopenshell.api.material.add_material(self.file, name="Steel")
        ifcopenshell.api.material.assign_material(self.file, products=[pump1], material=steel)
        self.file.create_entity("IfcMechanicalMaterialProperties", Material=steel, YoungModulus=210e9)

        ifcpatch.execute({"file": self.file, "recipe": "SplitByBuildingStorey", "arguments": [str(tmp_path)]})

        out1 = ifcopenshell.open(str(tmp_path / "0-Level1.ifc"))
        out2 = ifcopenshell.open(str(tmp_path / "1-Level2.ifc"))
        _assert_valid_split(self.file, out1)
        _assert_valid_split(self.file, out2)

        assert {p.GlobalId for p in out1.by_type("IfcDistributionPort")} == {port1.GlobalId, port1b.GlobalId}
        assert {p.GlobalId for p in out2.by_type("IfcDistributionPort")} == {port2.GlobalId}
        conns1 = out1.by_type("IfcRelConnectsPorts")
        assert len(conns1) == 1
        assert conns1[0].RealizingElement is None
        assert not out2.by_type("IfcRelConnectsPorts")
        assert len(out1.by_type("IfcMechanicalMaterialProperties")) == 1


@pytest.mark.skipif(
    not any(name.startswith("IFC4X3") for name in ifcopenshell.ifcopenshell_wrapper.schema_names()),
    reason="IFC4X3 schema not available in this build.",
)
class TestSplitByBuildingStoreyIFC4X3(test.bootstrap.IFC4X3, TestSplitByBuildingStorey):
    def test_preserves_ifc4x3_surface_features(self, tmp_path: Path):
        _, _, _, storey1, _ = self._create_two_storey_skeleton()
        slab = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcSlab", name="Slab1")
        marking = ifcopenshell.api.root.create_entity(self.file, ifc_class="IfcSurfaceFeature", name="Marking1")
        ifcopenshell.api.spatial.assign_container(self.file, products=[slab], relating_structure=storey1)
        self.file.create_entity(
            "IfcRelAdheresToElement",
            GlobalId=ifcopenshell.guid.new(),
            RelatingElement=slab,
            RelatedSurfaceFeatures=[marking],
        )

        ifcpatch.execute({"file": self.file, "recipe": "SplitByBuildingStorey", "arguments": [str(tmp_path)]})

        out1 = ifcopenshell.open(str(tmp_path / "0-Level1.ifc"))
        _assert_valid_split(self.file, out1)
        assert {e.GlobalId for e in out1.by_type("IfcElement")} == {slab.GlobalId, marking.GlobalId}
        assert len(out1.by_type("IfcRelAdheresToElement")) == 1
