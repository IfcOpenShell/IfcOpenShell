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

import importlib
import sys
import types

import pytest

import ifcopenshell
import test.bootstrap


def _ensure_lxml(monkeypatch):
    try:
        import lxml.etree  # noqa: F401

        return None
    except ModuleNotFoundError:
        import xml.etree.ElementTree as std_et

        class _LxmlCompatElement:
            def __init__(self, elem):
                self._elem = elem

            @property
            def tag(self):
                return self._elem.tag

            @property
            def text(self):
                return self._elem.text

            @text.setter
            def text(self, val):
                self._elem.text = val

            def get(self, key, default=None):
                return self._elem.attrib.get(key, default)

            def find(self, path):
                found = self._elem.find(path)
                return _LxmlCompatElement(found) if found is not None else None

            def findall(self, path):
                return [_LxmlCompatElement(c) for c in self._elem.findall(path)]

            def getchildren(self):
                return [_LxmlCompatElement(c) for c in list(self._elem)]

        def fromstring(xml_str):
            return _LxmlCompatElement(std_et.fromstring(xml_str))

        lxml_mod = types.ModuleType("lxml")
        etree_mod = types.SimpleNamespace(fromstring=fromstring)
        lxml_mod.etree = etree_mod
        monkeypatch.setitem(sys.modules, "lxml", lxml_mod)
        monkeypatch.setitem(sys.modules, "lxml.etree", etree_mod)
        sys.modules.pop("ifcopenshell.util.generate_pset_templates", None)
        return importlib.import_module("ifcopenshell.util.generate_pset_templates")


class TestGeneratePsetTemplates(test.bootstrap.IFC4):
    def test_parse_psets_data_and_property_types(self, monkeypatch, tmp_path):
        loaded = _ensure_lxml(monkeypatch)
        subject = loaded or importlib.import_module(
            "ifcopenshell.util.generate_pset_templates"
        )

        xml_content = """<PropertySetDef templatetype="PSET_TYPEDRIVENOVERRIDE">
  <Name>Pset_TestWallCommon</Name>
  <Definition>Test wall property set.</Definition>
  <ApplicableClasses>
    <ClassName>IfcWall</ClassName>
  </ApplicableClasses>
  <PropertyDefs>
    <PropertyDef>
      <Name>IsExternal</Name>
      <Definition>Whether the element is external.</Definition>
      <PropertyType>
        <TypePropertySingleValue>
          <DataType type="IfcBoolean"/>
        </TypePropertySingleValue>
      </PropertyType>
    </PropertyDef>
    <PropertyDef>
      <Name>Status</Name>
      <Definition>Element status.</Definition>
      <PropertyType>
        <TypePropertyEnumeratedValue>
          <EnumList name="PEnum_Status">
            <EnumItem>NEW</EnumItem>
            <EnumItem>EXISTING</EnumItem>
          </EnumList>
        </TypePropertyEnumeratedValue>
      </PropertyType>
    </PropertyDef>
    <PropertyDef>
      <Name>ComplexGroup</Name>
      <Definition>Grouped properties.</Definition>
      <PropertyType>
        <TypeComplexProperty name="GroupUsage">
          <PropertyDef>
            <Name>SubProp</Name>
            <Definition>Sub property.</Definition>
            <PropertyType>
              <TypePropertySingleValue>
                <DataType type="IfcReal"/>
              </TypePropertySingleValue>
            </PropertyType>
          </PropertyDef>
        </TypeComplexProperty>
      </PropertyType>
    </PropertyDef>
  </PropertyDefs>
</PropertySetDef>
"""
        xml_file = tmp_path / "Pset_TestWallCommon.xml"
        xml_file.write_text(xml_content, encoding="utf-8")
        out_ifc = tmp_path / "out.ifc"

        gen = subject.PsetTemplatesGenerator()
        gen.parse_psets_data(
            "IFC4X3", str(tmp_path / "*.xml"), "Test Psets", str(out_ifc)
        )

        assert out_ifc.exists()
        psets = gen.ifc_file.by_type("IfcPropertySetTemplate")
        assert len(psets) == 1
        assert psets[0].Name == "Pset_TestWallCommon"
        assert len(psets[0].HasPropertyTemplates) == 3

        assert gen.get_unit("USERDEFINED") is None
        assert gen.get_unit("LENGTHUNIT") is None

    def test_get_pset_template_type_ifc2x3_and_missing_archives(
        self, monkeypatch, tmp_path
    ):
        loaded = _ensure_lxml(monkeypatch)
        subject = loaded or importlib.import_module(
            "ifcopenshell.util.generate_pset_templates"
        )

        ifc_file = ifcopenshell.file(schema="IFC4X3_ADD2")
        gen = subject.PsetTemplatesGenerator()
        gen.ifc_file = ifc_file

        t_history = ifc_file.create_entity(
            "IfcPropertySetTemplate",
            Name="Pset_PHistoryTest",
            ApplicableEntity="IfcWall",
        )
        assert gen.get_pset_template_type_ifc2x3(t_history) == "PSET_PERFORMANCEDRIVEN"

        t_type = ifc_file.create_entity(
            "IfcPropertySetTemplate",
            Name="Pset_WallTypeTest",
            ApplicableEntity="IfcWallType",
        )
        assert gen.get_pset_template_type_ifc2x3(t_type) == "PSET_TYPEDRIVENOVERRIDE"

        t_occ = ifc_file.create_entity(
            "IfcPropertySetTemplate",
            Name="Pset_WallOccTest",
            ApplicableEntity="IfcWall",
        )
        assert gen.get_pset_template_type_ifc2x3(t_occ) == "PSET_OCCURRENCEDRIVEN"

        monkeypatch.setattr(subject, "RUN_FROM_DEV_REPO", False)
        monkeypatch.setattr(
            subject, "IFC4x3_HTML_ZIP_LOCATION", tmp_path / "missing_4x3.zip"
        )
        monkeypatch.setattr(
            subject, "IFC2x3_HTML_ZIP_LOCATION", tmp_path / "missing_2x3.zip"
        )

        with pytest.raises(Exception, match="Ifc4.3.2.0"):
            gen.parse_ifc4x3_data()
        with pytest.raises(Exception, match="IFC2x3 TC1"):
            gen.parse_ifc2x3_data()
