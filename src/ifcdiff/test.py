# IfcOpenShell - IFC toolkit and geometry engine
# Copyright (C) 2022 Dion Moult <dion@thinkmoult.com>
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

import json
import logging
import os
import tempfile

import ifcopenshell
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.unit
import ifcopenshell.util.representation
import pytest

import ifcdiff


def setup_project() -> ifcopenshell.file:
    ifc_file = ifcopenshell.file(schema="IFC4")
    ifcopenshell.api.root.create_entity(ifc_file, ifc_class="IfcProject")
    unit = ifcopenshell.api.unit.add_si_unit(ifc_file, unit_type="LENGTHUNIT", prefix="MILLI")
    ifcopenshell.api.unit.assign_unit(ifc_file, units=[unit])
    model = ifcopenshell.api.context.add_context(ifc_file, "Model")
    ifcopenshell.api.context.add_context(ifc_file, "Model", "Body", "MODEL_VIEW", parent=model)
    return ifc_file


class TestIfcDiff:
    def test_add_element(self):
        ifc_file = setup_project()

        new_file = ifc_file.from_string(ifc_file.to_string())
        wall = ifcopenshell.api.root.create_entity(new_file, ifc_class="IfcWall")

        ifc_diff = ifcdiff.IfcDiff(ifc_file, new_file)
        ifc_diff.diff()
        assert ifc_diff.added_elements == {wall.GlobalId}
        assert ifc_diff.deleted_elements == set()
        assert ifc_diff.change_register == {}

    def test_remove_element(self):
        ifc_file = setup_project()
        wall = ifcopenshell.api.root.create_entity(ifc_file, ifc_class="IfcWall")

        new_file = ifc_file.from_string(ifc_file.to_string())
        wall_new = new_file.by_id(wall.id())
        ifcopenshell.api.root.remove_product(new_file, wall_new)

        ifc_diff = ifcdiff.IfcDiff(ifc_file, new_file)
        ifc_diff.diff()
        assert ifc_diff.added_elements == set()
        assert ifc_diff.deleted_elements == {wall.GlobalId}
        assert ifc_diff.change_register == {}

    def test_changed_attribute(self):
        ifc_file = setup_project()
        wall = ifcopenshell.api.root.create_entity(ifc_file, ifc_class="IfcWall", name="Foo")

        new_file = ifc_file.from_string(ifc_file.to_string())
        wall_new = new_file.by_id(wall.id())
        wall_new.Name = "Bar"

        ifc_diff = ifcdiff.IfcDiff(ifc_file, new_file, relationships=["attributes"])
        ifc_diff.diff()
        assert ifc_diff.added_elements == set()
        assert ifc_diff.deleted_elements == set()
        assert ifc_diff.change_register == {wall.GlobalId: {"attributes_changed": True}}

    def test_changed_predefined_type_is_caught_by_default(self):
        # Regression test for #8214: a plain diff (no relationships specified)
        # must report a modified or removed PredefinedType. Previously the
        # default only compared geometry, so attribute-only edits were missed.
        ifc_file = setup_project()
        wall = ifcopenshell.api.root.create_entity(ifc_file, ifc_class="IfcWall", name="Foo")
        wall.PredefinedType = "SOLIDWALL"

        new_file = ifc_file.from_string(ifc_file.to_string())
        new_file.by_id(wall.id()).PredefinedType = "NOTDEFINED"

        ifc_diff = ifcdiff.IfcDiff(ifc_file, new_file)
        ifc_diff.diff()
        assert ifc_diff.added_elements == set()
        assert ifc_diff.deleted_elements == set()
        assert ifc_diff.change_register == {wall.GlobalId: {"attributes_changed": True}}

    def test_property_diff_exports_to_json(self):
        # Regression test for #8905: comparing "property" relationships makes
        # DeepDiff report a dictionary_item_added as a SetOrdered, which
        # json.dump couldn't serialise, crashing export() with no results.
        ifc_file = setup_project()
        wall = ifcopenshell.api.root.create_entity(ifc_file, ifc_class="IfcWall", name="Foo")

        new_file = ifc_file.from_string(ifc_file.to_string())
        wall_new = new_file.by_id(wall.id())
        pset = ifcopenshell.api.pset.add_pset(new_file, product=wall_new, name="Pset_WallCommon")
        ifcopenshell.api.pset.edit_pset(new_file, pset=pset, properties={"FireRating": "2HR"})

        ifc_diff = ifcdiff.IfcDiff(ifc_file, new_file, relationships=["property"])
        ifc_diff.diff()
        assert ifc_diff.change_register[wall.GlobalId]["properties_changed"]

        with tempfile.TemporaryDirectory() as tmp_dir:
            output = os.path.join(tmp_dir, "diff.json")
            ifc_diff.export(output)
            with open(output) as f:
                results = json.load(f)
            assert "Pset_WallCommon" in str(results["changed"][wall.GlobalId]["properties_changed"])

    def test_changed_geometry(self):
        ifc_file = setup_project()
        wall = ifcopenshell.api.root.create_entity(ifc_file, ifc_class="IfcWall", name="Foo")
        context = ifcopenshell.util.representation.get_context(ifc_file, "Model", "Body", "MODEL_VIEW")
        assert context
        representation = ifcopenshell.api.geometry.add_slab_representation(ifc_file, context, depth=0.2)
        ifcopenshell.api.geometry.assign_representation(ifc_file, wall, representation)

        new_file = ifc_file.from_string(ifc_file.to_string())
        extrusion = new_file.by_type("IfcExtrudedAreaSolid")[0]
        extrusion.Depth = 500.0

        ifc_diff = ifcdiff.IfcDiff(ifc_file, new_file, relationships=["geometry"])
        ifc_diff.diff()
        assert ifc_diff.added_elements == set()
        assert ifc_diff.deleted_elements == set()
        assert ifc_diff.change_register == {wall.GlobalId: {"geometry_changed": True}}

    def test_duplicate_global_id_in_new_model_raises(self):
        # Regression test for #10595: duplicate GlobalIds must fail early
        # instead of being silently collapsed into a set.
        guid = "0000000000000000000002"
        old_file = ifcopenshell.file(schema="IFC4")
        old_file.create_entity("IfcSlab", GlobalId=guid, Name="Same")
        old_file = ifcopenshell.file.from_string(old_file.to_string())

        new_file = ifcopenshell.file(schema="IFC4")
        s1_id = new_file.create_entity("IfcSlab", GlobalId=guid, Name="Same").id()
        s2_id = new_file.create_entity("IfcSlab", GlobalId=guid, Name="Same").id()
        new_file = ifcopenshell.file.from_string(new_file.to_string())

        ifc_diff = ifcdiff.IfcDiff(old_file, new_file, relationships=["attributes"])
        with pytest.raises(ValueError) as exc_info:
            ifc_diff.diff()

        msg = str(exc_info.value)
        assert "new model" in msg
        assert f"{guid} (#{s1_id} IfcSlab, #{s2_id} IfcSlab)" in msg
        assert logging.root.manager.disable < logging.CRITICAL

    def test_duplicate_global_id_in_old_model_raises(self):
        guid = "0000000000000000000003"
        old_file = ifcopenshell.file(schema="IFC4")
        slab_ids = [old_file.create_entity("IfcSlab", GlobalId=guid, Name="Same").id() for _ in range(3)]
        old_file = ifcopenshell.file.from_string(old_file.to_string())

        new_file = ifcopenshell.file(schema="IFC4")
        new_file.create_entity("IfcSlab", GlobalId=guid, Name="Same")
        new_file = ifcopenshell.file.from_string(new_file.to_string())

        ifc_diff = ifcdiff.IfcDiff(old_file, new_file, relationships=["attributes"])
        with pytest.raises(ValueError) as exc_info:
            ifc_diff.diff()

        msg = str(exc_info.value)
        assert "old model" in msg
        expected_ids = ", ".join(f"#{slab_id} IfcSlab" for slab_id in slab_ids)
        assert f"{guid} ({expected_ids})" in msg

    def test_duplicate_global_id_across_different_classes_raises(self):
        guid = "0000000000000000000004"
        old_file = ifcopenshell.file(schema="IFC4")
        old_file.create_entity("IfcWall", GlobalId=guid, Name="Wall")
        old_file = ifcopenshell.file.from_string(old_file.to_string())

        new_file = ifcopenshell.file(schema="IFC4")
        wall_id = new_file.create_entity("IfcWall", GlobalId=guid, Name="Wall").id()
        slab_id = new_file.create_entity("IfcSlab", GlobalId=guid, Name="Slab").id()
        new_file = ifcopenshell.file.from_string(new_file.to_string())

        for filter_query in (None, "IfcWall"):
            ifc_diff = ifcdiff.IfcDiff(old_file, new_file, relationships=["attributes"], filter_elements=filter_query)
            with pytest.raises(ValueError) as exc_info:
                ifc_diff.diff()

            msg = str(exc_info.value)
            assert f"{guid} (#{wall_id} IfcWall, #{slab_id} IfcSlab)" in msg

    def test_duplicate_global_id_with_excluded_root_entity_raises(self):
        # An IfcOpeningElement is excluded from default element selection,
        # yet still overwrites the model's by_guid index at parse time.
        guid = "0000000000000000000005"
        old_file = ifcopenshell.file(schema="IFC4")
        wall_id = old_file.create_entity("IfcWall", GlobalId=guid, Name="Wall").id()
        opening_id = old_file.create_entity("IfcOpeningElement", GlobalId=guid, Name="Opening").id()
        old_file = ifcopenshell.file.from_string(old_file.to_string())

        new_file = ifcopenshell.file(schema="IFC4")
        new_file.create_entity("IfcWall", GlobalId=guid, Name="Wall")
        new_file = ifcopenshell.file.from_string(new_file.to_string())

        ifc_diff = ifcdiff.IfcDiff(old_file, new_file, relationships=["attributes"])
        with pytest.raises(ValueError) as exc_info:
            ifc_diff.diff()

        msg = str(exc_info.value)
        assert "old model" in msg
        assert f"{guid} (#{wall_id} IfcWall, #{opening_id} IfcOpeningElement)" in msg

    def test_duplicate_global_id_in_both_models_reports_both(self):
        guid_old = "0000000000000000000006"
        guid_new = "0000000000000000000007"
        old_file = ifcopenshell.file(schema="IFC4")
        o1_id = old_file.create_entity("IfcWall", GlobalId=guid_old, Name="A").id()
        o2_id = old_file.create_entity("IfcWall", GlobalId=guid_old, Name="B").id()
        old_file = ifcopenshell.file.from_string(old_file.to_string())

        new_file = ifcopenshell.file(schema="IFC4")
        n1_id = new_file.create_entity("IfcSlab", GlobalId=guid_new, Name="C").id()
        n2_id = new_file.create_entity("IfcSlab", GlobalId=guid_new, Name="D").id()
        new_file = ifcopenshell.file.from_string(new_file.to_string())

        ifc_diff = ifcdiff.IfcDiff(old_file, new_file, relationships=["attributes"])
        with pytest.raises(ValueError) as exc_info:
            ifc_diff.diff()

        msg = str(exc_info.value)
        assert f"old model: {guid_old} (#{o1_id} IfcWall, #{o2_id} IfcWall)" in msg
        assert f"new model: {guid_new} (#{n1_id} IfcSlab, #{n2_id} IfcSlab)" in msg

    def test_duplicate_empty_global_id_reports_repr(self):
        old_file = ifcopenshell.file(schema="IFC4")
        new_file = ifcopenshell.file(schema="IFC4")
        w1_id = new_file.create_entity("IfcWall", GlobalId="", Name="A").id()
        w2_id = new_file.create_entity("IfcWall", GlobalId="", Name="B").id()
        new_file = ifcopenshell.file.from_string(new_file.to_string())

        ifc_diff = ifcdiff.IfcDiff(old_file, new_file, relationships=["attributes"])
        with pytest.raises(ValueError) as exc_info:
            ifc_diff.diff()

        msg = str(exc_info.value)
        assert f"new model: '' (#{w1_id} IfcWall, #{w2_id} IfcWall)" in msg

    def test_missing_global_id_in_selected_elements_raises(self):
        old_file = ifcopenshell.file(schema="IFC4")
        o1_id = old_file.create_entity("IfcSlab", Name="OldMissing").id()
        old_file = ifcopenshell.file.from_string(old_file.to_string())

        new_file = ifcopenshell.file(schema="IFC4")
        n1_id = new_file.create_entity("IfcSlab", Name="NewMissingA").id()
        n2_id = new_file.create_entity("IfcSlab", Name="NewMissingB").id()
        new_file = ifcopenshell.file.from_string(new_file.to_string())

        ifc_diff = ifcdiff.IfcDiff(old_file, new_file, relationships=["attributes"])
        with pytest.raises(ValueError) as exc_info:
            ifc_diff.diff()

        msg = str(exc_info.value)
        assert f"old model: #{o1_id} IfcSlab" in msg
        assert f"new model: #{n1_id} IfcSlab, #{n2_id} IfcSlab" in msg
        assert logging.root.manager.disable < logging.CRITICAL

    def test_duplicate_global_id_on_unrelated_entities_does_not_fail(self):
        dup_pset_guid = "0000000000000000000008"
        old_file = setup_project()
        wall_guid = ifcopenshell.api.root.create_entity(old_file, ifc_class="IfcWall", name="Foo").GlobalId
        old_file.create_entity("IfcPropertySet", GlobalId=dup_pset_guid, Name="PsetA")
        old_file.create_entity("IfcPropertySet", GlobalId=dup_pset_guid, Name="PsetB")
        old_file.create_entity("IfcPropertySet", Name="PsetMissingGuid")
        old_file = ifcopenshell.file.from_string(old_file.to_string())

        new_file = ifcopenshell.file.from_string(old_file.to_string())
        new_file.by_guid(wall_guid).Name = "Bar"

        ifc_diff = ifcdiff.IfcDiff(old_file, new_file, relationships=["attributes"])
        ifc_diff.diff()
        assert ifc_diff.added_elements == set()
        assert ifc_diff.deleted_elements == set()
        assert ifc_diff.change_register == {wall_guid: {"attributes_changed": True}}

    def test_many_duplicate_global_ids_message_is_capped(self):
        # Cap long missing/duplicate GlobalId error messages to keep reports readable,
        # inserting in reverse order to lock deterministic sorting before capping.
        old_file = ifcopenshell.file(schema="IFC4")
        new_file = ifcopenshell.file(schema="IFC4")
        guids = [f"00000000000000000000{i:02d}" for i in range(1, 9)]
        for guid in reversed(guids):
            new_file.create_entity("IfcSlab", GlobalId=guid, Name="A")
            new_file.create_entity("IfcSlab", GlobalId=guid, Name="B")
        new_file = ifcopenshell.file.from_string(new_file.to_string())

        ifc_diff = ifcdiff.IfcDiff(old_file, new_file, relationships=["attributes"])
        with pytest.raises(ValueError) as exc_info:
            ifc_diff.diff()

        msg = str(exc_info.value)
        positions = [msg.index(guid) for guid in guids[:5]]
        assert positions == sorted(positions)
        for guid in guids[5:]:
            assert guid not in msg
        assert msg.endswith(", and 3 more")

    def test_many_duplicate_global_ids_in_both_models_are_capped_independently(self):
        # Both old and new models should keep their own capped summary and remaining count.
        old_guids = [f"00000000000000000001{i:02d}" for i in range(1, 8)]
        new_guids = [f"00000000000000000002{i:02d}" for i in range(1, 9)]

        old_file = ifcopenshell.file(schema="IFC4")
        for guid in reversed(old_guids):
            old_file.create_entity("IfcWall", GlobalId=guid, Name="A")
            old_file.create_entity("IfcWall", GlobalId=guid, Name="B")
        old_file = ifcopenshell.file.from_string(old_file.to_string())

        new_file = ifcopenshell.file(schema="IFC4")
        for guid in reversed(new_guids):
            new_file.create_entity("IfcSlab", GlobalId=guid, Name="C")
            new_file.create_entity("IfcSlab", GlobalId=guid, Name="D")
        new_file = ifcopenshell.file.from_string(new_file.to_string())

        ifc_diff = ifcdiff.IfcDiff(old_file, new_file, relationships=["attributes"])
        with pytest.raises(ValueError) as exc_info:
            ifc_diff.diff()

        msg = str(exc_info.value)
        assert "old model:" in msg
        assert "new model:" in msg
        old_section, new_section = msg.split("; new model: ", 1)
        assert old_section.endswith(", and 2 more")
        assert new_section.endswith(", and 3 more")
        for guid in old_guids[:5]:
            assert guid in old_section
        for guid in old_guids[5:]:
            assert guid not in old_section
        for guid in new_guids[:5]:
            assert guid in new_section
        for guid in new_guids[5:]:
            assert guid not in new_section

    def test_duplicate_global_id_with_many_entities_message_is_capped(self):
        # Cap per-GlobalId entity lists when many entities share one GlobalId.
        guid = "0000000000000000000099"
        old_file = ifcopenshell.file(schema="IFC4")
        new_file = ifcopenshell.file(schema="IFC4")
        slab_ids = [new_file.create_entity("IfcSlab", GlobalId=guid, Name=f"S{i}").id() for i in range(8)]
        new_file = ifcopenshell.file.from_string(new_file.to_string())

        ifc_diff = ifcdiff.IfcDiff(old_file, new_file, relationships=["attributes"])
        with pytest.raises(ValueError) as exc_info:
            ifc_diff.diff()

        msg = str(exc_info.value)
        expected_shown = ", ".join(f"#{slab_id} IfcSlab" for slab_id in slab_ids[:5])
        assert f"{guid} ({expected_shown}, and 3 more)" in msg
        for slab_id in slab_ids[5:]:
            assert f"#{slab_id} IfcSlab" not in msg

    def test_many_missing_global_ids_message_is_capped(self):
        # Cap long lists of elements with missing GlobalIds.
        old_file = ifcopenshell.file(schema="IFC4")
        new_file = ifcopenshell.file(schema="IFC4")
        slab_ids = [new_file.create_entity("IfcSlab", Name=f"Missing{i}").id() for i in range(8)]
        new_file = ifcopenshell.file.from_string(new_file.to_string())

        ifc_diff = ifcdiff.IfcDiff(old_file, new_file, relationships=["attributes"])
        with pytest.raises(ValueError) as exc_info:
            ifc_diff.diff()

        msg = str(exc_info.value)
        expected_shown = ", ".join(f"#{slab_id} IfcSlab" for slab_id in slab_ids[:5])
        assert f"new model: {expected_shown}, and 3 more" in msg
        for slab_id in slab_ids[5:]:
            assert f"#{slab_id} IfcSlab" not in msg
