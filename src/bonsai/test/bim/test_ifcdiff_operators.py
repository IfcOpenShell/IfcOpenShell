# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026 Dion Moult <dion@thinkmoult.com>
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
#
# This file was generated with the assistance of an AI coding tool.

from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

import ifcopenshell
import pytest

pytestmark = pytest.mark.misc

DUPLICATE_GUID = "0000000000000000000002"


def _write_ifc(path: Path, count: int, *, missing_guid: bool = False) -> None:
    ifc = ifcopenshell.file(schema="IFC4")
    for i in range(count):
        if missing_guid:
            ifc.create_entity("IfcSlab", Name=f"Slab{i}")
        else:
            ifc.create_entity("IfcSlab", GlobalId=DUPLICATE_GUID, Name=f"Slab{i}")
    ifc.write(str(path))


def _make_op(**fields):
    op = Mock()
    for key, value in fields.items():
        setattr(op, key, value)
    op.report = MagicMock()
    return op


def test_execute_ifc_diff_reports_error_and_cancels_on_duplicate_global_id(tmp_path):
    from bonsai.bim.module.diff import operator as diff_operator

    old_path = tmp_path / "old.ifc"
    new_path = tmp_path / "new.ifc"
    out_path = tmp_path / "diff.json"
    _write_ifc(old_path, 1)
    _write_ifc(new_path, 2)

    props = Mock(
        active_file="NONE",
        old_file=str(old_path),
        new_file=str(new_path),
        diff_relationships=[],
        filter_groups=[],
        diff_json_file="",
    )
    op = _make_op(filepath=str(out_path), load_changed_elements=MagicMock())

    with (
        patch.object(diff_operator.tool.Blender, "get_diff_props", return_value=props),
        patch.object(diff_operator.tool.Ifc, "get", return_value=None),
        patch.object(diff_operator.tool.Search, "export_filter_query", return_value=""),
        patch.object(diff_operator.bonsai.bim.handler, "refresh_ui_data") as refresh_ui,
    ):
        result = diff_operator.ExecuteIfcDiff.execute(op, context=MagicMock())

    assert result == {"CANCELLED"}
    op.report.assert_called_once()
    level, message = op.report.call_args.args
    assert level == {"ERROR"}
    assert "Duplicate GlobalId(s)" in message
    assert DUPLICATE_GUID in message
    assert not out_path.exists()
    assert props.diff_json_file == ""
    op.load_changed_elements.assert_not_called()
    refresh_ui.assert_not_called()


def test_reload_ifc_file_reports_error_and_cancels_on_duplicate_global_id(tmp_path):
    from bonsai.bim import operator as bim_operator

    old_ifc = ifcopenshell.file(schema="IFC4")
    old_ifc.create_entity("IfcSlab", GlobalId=DUPLICATE_GUID, Name="Old")
    old_ifc = ifcopenshell.file.from_string(old_ifc.to_string())

    new_path = tmp_path / "new.ifc"
    _write_ifc(new_path, 2)

    op = _make_op(filepath=str(new_path))

    with (
        patch.object(bim_operator.tool.Ifc, "get", return_value=old_ifc),
        patch.object(bim_operator.tool.Ifc, "set") as ifc_set,
    ):
        result = bim_operator.ReloadIfcFile._execute(op, context=MagicMock())

    assert result == {"CANCELLED"}
    op.report.assert_called_once()
    level, message = op.report.call_args.args
    assert level == {"ERROR"}
    assert "Duplicate GlobalId(s)" in message
    assert DUPLICATE_GUID in message
    ifc_set.assert_not_called()


def test_reload_ifc_file_reports_error_and_cancels_on_missing_global_id(tmp_path):
    from bonsai.bim import operator as bim_operator

    old_ifc = ifcopenshell.file(schema="IFC4")
    old_ifc.create_entity("IfcSlab", GlobalId=DUPLICATE_GUID, Name="Old")
    old_ifc = ifcopenshell.file.from_string(old_ifc.to_string())

    new_path = tmp_path / "missing.ifc"
    _write_ifc(new_path, 1, missing_guid=True)

    op = _make_op(filepath=str(new_path))

    with (
        patch.object(bim_operator.tool.Ifc, "get", return_value=old_ifc),
        patch.object(bim_operator.tool.Ifc, "set") as ifc_set,
    ):
        result = bim_operator.ReloadIfcFile._execute(op, context=MagicMock())

    assert result == {"CANCELLED"}
    op.report.assert_called_once()
    level, message = op.report.call_args.args
    assert level == {"ERROR"}
    assert "Missing GlobalId(s)" in message
    ifc_set.assert_not_called()


class TestIfcDiffOperatorsInBlender:
    @pytest.fixture(autouse=True)
    def _setup_blender(self, monkeypatch):
        import types as _types

        bpy = pytest.importorskip("bpy")

        if not isinstance(bpy, _types.ModuleType) or hasattr(bpy, "_mock_name"):
            pytest.skip("requires real Blender")

        import bonsai
        import bonsai.bim.handler
        from bonsai.bim.ifc import IfcStore

        monkeypatch.setattr(bonsai, "last_error", None)
        IfcStore.purge()
        bpy.ops.wm.read_homefile(app_template="")
        if bpy.data.objects:
            bpy.data.batch_remove(bpy.data.objects)
            bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
        bonsai.bim.handler.load_post(None)
        try:
            yield
        finally:
            IfcStore.purge()
            bpy.ops.wm.read_homefile(app_template="")
            bonsai.bim.handler.load_post(None)

    def test_execute_ifc_diff_duplicate_global_id_in_blender(self, tmp_path):
        import bpy

        import bonsai.tool as tool

        old_path = tmp_path / "old.ifc"
        new_path = tmp_path / "new.ifc"
        out_path = tmp_path / "diff.json"
        _write_ifc(old_path, 1)
        _write_ifc(new_path, 2)

        props = tool.Blender.get_diff_props()
        props.old_file = str(old_path)
        props.new_file = str(new_path)

        with pytest.raises(RuntimeError) as exc_info:
            bpy.ops.bim.execute_ifc_diff(filepath=str(out_path))

        msg = str(exc_info.value)
        assert "Duplicate GlobalId(s)" in msg
        assert DUPLICATE_GUID in msg
        assert "Traceback" not in msg
        assert not out_path.exists()
        assert props.diff_json_file == ""

    def test_reload_ifc_file_duplicate_global_id_in_blender(self, tmp_path):
        import bpy

        import bonsai
        import bonsai.tool as tool

        old_path = tmp_path / "old.ifc"
        new_path = tmp_path / "new.ifc"
        _write_ifc(old_path, 1)
        _write_ifc(new_path, 2)

        old_ifc = ifcopenshell.open(str(old_path))
        tool.Ifc.set(old_ifc)
        bim_props = tool.Blender.get_bim_props()
        bim_props.ifc_file = str(old_path)

        with pytest.raises(RuntimeError) as exc_info:
            bpy.ops.bim.reload_ifc_file(filepath=str(new_path))

        msg = str(exc_info.value)
        assert "Duplicate GlobalId(s)" in msg
        assert DUPLICATE_GUID in msg
        assert "Traceback" not in msg
        assert bonsai.last_error is None
        assert tool.Ifc.get() is old_ifc
        assert bim_props.ifc_file == str(old_path)
