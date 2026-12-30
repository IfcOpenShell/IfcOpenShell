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

import ifcopenshell
import ifcopenshell.api.root
import ifcopenshell.util.constraint as subject
import test.bootstrap


class TestConstraint(test.bootstrap.IFC4):
    def test_constraints_metrics_references_and_locks(self):
        ifc_file = ifcopenshell.file(schema="IFC4")
        ifcopenshell.api.root.create_entity(
            ifc_file, ifc_class="IfcProject", name="Constraint Test"
        )
        wall = ifcopenshell.api.root.create_entity(
            ifc_file, ifc_class="IfcWall", name="Wall1"
        )

        inner_ref = ifc_file.create_entity(
            "IfcReference", AttributeIdentifier="NominalValue"
        )
        outer_ref = ifc_file.create_entity(
            "IfcReference",
            AttributeIdentifier="RelatingPropertyDefinition",
            InnerReference=inner_ref,
        )

        hard_metric = ifc_file.create_entity(
            "IfcMetric",
            Name="NameLock",
            ConstraintGrade="HARD",
            Benchmark="EQUALTO",
            ReferencePath=outer_ref,
        )
        soft_metric = ifc_file.create_entity(
            "IfcMetric",
            Name="SoftCheck",
            ConstraintGrade="SOFT",
            Benchmark="GREATERTHAN",
            ReferencePath=inner_ref,
        )
        objective = ifc_file.create_entity(
            "IfcObjective",
            Name="WallObjective",
            ConstraintGrade="HARD",
            ObjectiveQualifier="CODECOMPLIANCE",
            BenchmarkValues=[hard_metric, soft_metric],
        )

        ifc_file.create_entity(
            "IfcRelAssociatesConstraint",
            GlobalId=ifcopenshell.guid.new(),
            RelatedObjects=[wall],
            RelatingConstraint=objective,
        )

        assert subject.get_constraints(wall) == [objective]
        assert subject.get_constrained_elements(objective) == {wall}
        assert subject.get_metrics(objective) == [hard_metric, soft_metric]

        assert (
            subject.get_metric_reference(hard_metric, is_deep=True)
            == "RelatingPropertyDefinition.NominalValue"
        )
        assert (
            subject.get_metric_reference(hard_metric, is_deep=False)
            == "RelatingPropertyDefinition"
        )

        matched_deep = subject.get_metric_constraints(
            wall, "RelatingPropertyDefinition.NominalValue"
        )
        assert matched_deep == [hard_metric]
        matched_shallow = subject.get_metric_constraints(
            wall, "RelatingPropertyDefinition"
        )
        assert matched_shallow == [hard_metric]
        assert subject.get_metric_constraints(wall, "UnmatchedAttr") is None

        assert subject.is_hard_constraint(hard_metric) is True
        assert subject.is_hard_constraint(soft_metric) is False
        assert subject.is_attribute_locked(wall, "RelatingPropertyDefinition") is True
        assert subject.is_attribute_locked(wall, "NominalValue") is False
