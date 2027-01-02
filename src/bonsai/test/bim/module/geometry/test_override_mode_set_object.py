# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
#
# This file is part of Bonsai.
#
# Bonsai is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This file is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Bonsai.  If not, see <http://www.gnu.org/licenses/>.
#
# This file was generated with the assistance of an AI coding tool.

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import bonsai.bim.module.geometry.operator as geometry_operator
import bonsai.tool as tool
from bonsai.bim.module.geometry.operator import DirectProfileEdit, OverrideModeSetObject

pytestmark = pytest.mark.geometry


def test_execute_without_invoke_initialized_object_lists():
    operator = SimpleNamespace(should_save=True)
    context = SimpleNamespace(active_object=object())

    assert OverrideModeSetObject._execute(operator, context) == {"FINISHED"}


def test_direct_profile_exit_invokes_override_mode_operator(monkeypatch):
    override_mode_set_object = Mock(return_value={"FINISHED"})
    monkeypatch.setattr(
        geometry_operator,
        "bpy",
        SimpleNamespace(ops=SimpleNamespace(bim=SimpleNamespace(override_mode_set_object=override_mode_set_object))),
    )
    monkeypatch.setattr(tool.Geometry, "is_representation_item", lambda obj: False)
    monkeypatch.setattr(tool.Ifc, "get_entity", lambda obj: None)
    context = SimpleNamespace(active_object=object())

    assert DirectProfileEdit.handle_exit_edit_mode(SimpleNamespace(), context) == {"FINISHED"}
    override_mode_set_object.assert_called_once_with("INVOKE_DEFAULT")
