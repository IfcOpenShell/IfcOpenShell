# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
# SPDX-License-Identifier: GPL-3.0-or-later
# This file was generated with the assistance of an AI coding tool.

import ifcopenshell
import pytest

from bonsai.bim.module.drawing import svg_gpu_linework as subject


@pytest.mark.parametrize(
    ("classes", "expected"),
    (
        (("IfcCartesianPoint",), True),
        (("IfcCartesianPoint", "IfcAnnotation"), False),
        (("IfcDocumentReference",), False),
        ((), False),
    ),
)
def test_only_some_edits_affect_linework(classes, expected):
    file = ifcopenshell.file()
    file.begin_transaction()
    for ifc_class in classes:
        file.create_entity(ifc_class)
    file.end_transaction()
    assert subject.affects_linework(file, file.history) is expected


def test_removing_something_affects_linework():
    file = ifcopenshell.file()
    point = file.create_entity("IfcCartesianPoint", (0.0, 0.0, 0.0))
    file.begin_transaction()
    file.remove(point)
    file.end_transaction()
    assert subject.affects_linework(file, file.history)
