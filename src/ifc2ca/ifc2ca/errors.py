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

"""The error ifc2ca raises for a model it refuses or a run that fails, and the names it gives the entities of a
model, in the model's data and in its messages."""

from __future__ import annotations

import ifcopenshell


class Ifc2CAError(Exception):
    pass


def ref_id(entity: ifcopenshell.entity_instance) -> str:
    """The name of an entity in the model's data: its class and its id, as IfcStructuralCurveMember|36."""
    return f"{entity.is_a()}|{entity.id()}"


def message_name(reference: str, name: str | None) -> str:
    """An entity as a message names it, from its ref_id and its name: IfcStructuralCurveMember #36 'Beam'."""
    return f"{reference.replace('|', ' #')} '{name or ''}'"
