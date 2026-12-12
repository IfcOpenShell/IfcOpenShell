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

import datetime

import ifcopenshell
import ifcopenshell.api.nest
import ifcopenshell.api.root
import ifcopenshell.api.sequence
import ifcopenshell.util.sequence as subject
import test.bootstrap


class TestSequence(test.bootstrap.IFC4):
    def test_work_schedule_hierarchy_dates_and_assignments(self):
        ifc_file = ifcopenshell.file(schema="IFC4")
        ifcopenshell.api.root.create_entity(
            ifc_file, ifc_class="IfcProject", name="Test Project"
        )
        schedule = ifcopenshell.api.sequence.add_work_schedule(
            ifc_file, name="Main Schedule"
        )

        parent_task = ifcopenshell.api.sequence.add_task(
            ifc_file, work_schedule=schedule, name="Parent Task", identification="1"
        )
        child_task = ifcopenshell.api.sequence.add_task(
            ifc_file, parent_task=parent_task, name="Child Task"
        )
        grandchild_task = ifcopenshell.api.sequence.add_task(
            ifc_file, parent_task=child_task, name="Grandchild Task"
        )

        task_time = ifc_file.create_entity(
            "IfcTaskTime",
            ScheduleStart="2026-05-01T08:00:00",
            ScheduleFinish="2026-05-10T17:00:00",
        )
        child_task.TaskTime = task_time

        assert subject.get_root_tasks(schedule) == [parent_task]
        assert list(subject.get_work_schedule_tasks(schedule)) == [
            parent_task,
            child_task,
            grandchild_task,
        ]
        assert subject.get_nested_tasks(parent_task) == [child_task]
        assert subject.get_parent_task(child_task) == parent_task
        assert list(subject.get_all_nested_tasks(parent_task)) == [
            child_task,
            grandchild_task,
        ]
        assert subject.get_task_work_schedule(grandchild_task) == schedule

        assert subject.derive_date(
            parent_task, "ScheduleStart", is_earliest=True
        ) == datetime.datetime(2026, 5, 1, 8, 0, 0)
        assert subject.derive_date(
            parent_task, "ScheduleFinish", is_latest=True
        ) == datetime.datetime(2026, 5, 10, 17, 0, 0)

        wall = ifcopenshell.api.root.create_entity(ifc_file, ifc_class="IfcWall")
        ifcopenshell.api.sequence.assign_product(
            ifc_file, relating_product=wall, related_object=child_task
        )
        assert subject.has_task_outputs(child_task) is True
        assert wall in subject.get_task_outputs(child_task)
        assert wall in subject.get_task_outputs(parent_task, is_recursive=True)
        assert wall.id() in subject.get_related_products(related_object=child_task)

        resource = ifc_file.create_entity("IfcLaborResource", Name="Crew A")
        rel_res = ifc_file.create_entity(
            "IfcRelAssignsToProcess",
            GlobalId=ifcopenshell.guid.new(),
            RelatedObjects=[resource, wall],
            RelatingProcess=child_task,
        )
        assert rel_res is not None
        assert resource in subject.get_task_resources(child_task)
        assert wall in subject.get_task_inputs(child_task)
        assert subject.has_task_inputs(child_task) is True

        inputs, outputs = subject.get_tasks_for_product(wall, schedule=schedule)
        assert child_task in inputs
        assert child_task in outputs

        rel_seq = ifcopenshell.api.sequence.assign_sequence(
            ifc_file, relating_process=parent_task, related_process=child_task
        )
        assert rel_seq in subject.get_sequence_assignment(
            parent_task, sequence="successor"
        )
        assert rel_seq in subject.get_sequence_assignment(
            child_task, sequence="predecessor"
        )
        assert subject.get_sequence_assignment(parent_task, sequence="invalid") == []

    def test_calendars_working_days_and_date_offsets(self):
        ifc_file = ifcopenshell.file(schema="IFC4")
        ifcopenshell.api.root.create_entity(
            ifc_file, ifc_class="IfcProject", name="Calendar Project"
        )
        schedule = ifcopenshell.api.sequence.add_work_schedule(
            ifc_file, name="Cal Schedule"
        )
        task = ifcopenshell.api.sequence.add_task(
            ifc_file, work_schedule=schedule, name="Task A"
        )

        calendar = ifcopenshell.api.sequence.add_work_calendar(
            ifc_file, name="Weekdays"
        )
        work_time = ifcopenshell.api.sequence.add_work_time(
            ifc_file, work_calendar=calendar, time_type="WorkingTimes"
        )
        recurrence = ifc_file.create_entity(
            "IfcRecurrencePattern",
            RecurrenceType="WEEKLY",
            WeekdayComponent=[1, 2, 3, 4, 5],
        )
        work_time.RecurrencePattern = recurrence

        ifc_file.create_entity(
            "IfcRelAssignsToControl",
            GlobalId=ifcopenshell.guid.new(),
            RelatedObjects=[task],
            RelatingControl=calendar,
        )
        assert subject.get_calendar(task) == calendar
        assert subject.derive_calendar(task) == calendar

        # 2026-05-01 is a Friday (weekday 5 -> 5 in [1..5]), 2026-05-02 is Saturday (not working)
        friday = datetime.date(2026, 5, 1)
        saturday = datetime.date(2026, 5, 2)
        monday = datetime.date(2026, 5, 4)

        assert subject.is_calendar_applicable(friday, calendar) is True
        assert subject.is_working_day(friday, calendar) is True
        assert subject.is_working_day(saturday, calendar) is False
        assert subject.get_soonest_working_day(saturday, "WORKTIME", calendar) == monday
        assert subject.get_recent_working_day(saturday, "WORKTIME", calendar) == friday

        # Same start and finish returns 0 working days
        assert subject.count_working_days(friday, friday, calendar) == 0
        # Friday May 1 to Monday May 4 includes Friday and Monday (2 weekdays)
        assert subject.count_working_days(friday, monday, calendar) == 2

        # Zero-day duration returns start directly
        milestone_dur = datetime.timedelta(days=0)
        assert (
            subject.get_start_or_finish_date(
                friday, milestone_dur, "WORKTIME", calendar, "FINISH"
            )
            == friday
        )

        # Positive duration from Friday with 2 working days
        dur_two = datetime.timedelta(days=2)
        finish_dt = subject.get_start_or_finish_date(
            friday, dur_two, "WORKTIME", calendar, "FINISH"
        )
        assert finish_dt.time() == datetime.time(17, 0)
        start_dt = subject.get_start_or_finish_date(
            monday, dur_two, "WORKTIME", calendar, "START"
        )
        assert start_dt.time() == datetime.time(9, 0)

        # ELAPSEDTIME skips calendar working-day filtering
        assert (
            subject.offset_date(
                friday, datetime.timedelta(days=1), "ELAPSEDTIME", calendar
            )
            == saturday
        )
