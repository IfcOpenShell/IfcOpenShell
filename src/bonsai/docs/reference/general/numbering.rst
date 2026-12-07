.. This file was generated with the assistance of an AI coding tool.

Naming and Numbering
====================

Open an IFC project, select the objects you want to number or name in the 3D
Viewport, and choose **Object > IFC Naming and Numbering…**. The dialog has
three steps.

You can also open it from a field. While editing an object's attributes or
one of its property sets, click the numbering button beside a text attribute
or text property. The dialog opens on the **Numbering** step with that field
as the destination.

1. **Elements** starts with the IFC objects that were selected when the
   dialog opened. Review the counts and narrow the scope in the scrollable
   IFC class list. **Structural Only** includes elements with a true
   ``LoadBearing`` property and foundations that lack that property.
   To include objects outside that selection, turn off **Opening Selection**.
2. **Numbering** sets the spatial order and the parts of the number. For
   doors, for example, use one ``count`` row with the prefix ``D-``.
3. **Storage and Review** chooses the destination, such as **Tag**. Review
   the counts, warnings and scrollable list of before and after values. Then
   choose **Assign Numbers** or switch to **Clear** to review and remove
   numbering values.

To select different objects, close the dialog and reopen it after changing
the selection in the viewport. The preset bar above the three steps is
available throughout the dialog. Loading a preset keeps the dialog's
opening-selection, visibility, and structural scope choices.

The class list shows how many objects match the current scope.
Choose **All** to check every class, then uncheck any classes you want to
exclude. Choose **None** to clear the checkboxes, then check the classes
you want to include. Searching the list keeps classes outside the search
results in their current selection state. Choose **Other IFC Class** to
enter a parent class from the IFC schema.

Spatial order
-------------

Choose the axes in priority order, a direction for each axis and the tolerance
in millimetres. On each axis, a new group starts when an object exceeds the
tolerance measured from the first object in the group. The next axis sorts
within that group. Reversing an axis reverses its groups and leaves group
membership intact. The reference location can be the bounding-box minimum
or centre.

Number parts
------------

The number is made of the rows in the **Number Parts** table, joined from top
to bottom. Each row writes its prefix, its value and its suffix. The prefix
and suffix are left out when the value is empty. Use the arrows to move a row
earlier or later in the number, **Add Part** to add a row at the end, and the
cross to remove one. The default numbering produces labels such as
``Door-1``, ``Door-2``, and ``Wall-1`` with these two rows.

- ``class`` with **From Character to End** starting at character 4 and a
  hyphen suffix. The first three characters are the ``Ifc`` prefix.
- ``count(class)``, which restarts the counter for each exact IFC class.

The syntax uses IfcOpenShell selector queries:

``count``
    Counts up through the objects in spatial order.
``count(query)``
    Counts up, restarting for each distinct value of the query, for example
    ``count(class)`` or ``count(type)``.
``query.count``
    The ordinal of the query's value, in the order the values first appear.
    ``type.count`` is 1 for the first type, 2 for the second. An object with
    no value receives ``x``.
any other query
    Inserts the value, for example ``space.Name``, ``type.Description`` or
    ``Pset_DoorCommon.FireRating``.
a format expression
    Uses the selector format functions, for example ``upper({{space.Name}})``,
    ``lower(...)``, ``title(...)``, ``round({{material.TotalThickness}}, 0.5)``
    or ``substr({{class}}, 3, 4)``. When none of the ``{{...}}`` values
    exist on an object, the part is empty rather than ``NONE`` or ``0``.
empty
    Writes only the prefix and suffix, for example a separator.

Click the search button beside a row's syntax to browse counters and IFC
values across the current scope. Counters and class shortcuts are available
while the IFC values load. Values shared by every element in scope appear
first among IFC values. The fraction beside an IFC value shows its coverage.
Select a result and choose **Use Value**. The class shortcuts fill both the
syntax and the character range.

The **Format** column formats counters as numbers, zero-padded numbers, or
letters. For lettered or zero-padded counters, click the start value to type
it, for example ``aa``. The number of leading zeroes depends on the numbering
range.

For text values, **Format** controls casing and the part of the text to keep.
Use **Keep Uppercase Letters** to make an abbreviation, such as ``CW`` for
``IfcCurtainWall``. For decimal values, **Round to** rounds to the nearest
multiple of the entered value, with halves rounded away from zero, and shows
as many decimal places as that value: ``0.1`` turns 12 into ``12.0`` and
2.45 into ``2.5``.

``storey.count`` uses the storey order by elevation. Open **Storey Indices**
to see all building storeys and their indices. Click an index to edit it or
use its reset button to restore the automatic value. The row's start value
is added to the index.

The example under the table shows the first three numbers of the current
scope and updates as you type. It also notes a query that has no value on
any element in scope.

Storage and presets
-------------------

The default destination is the IFC ``Tag`` attribute. You can also use
another IFC text attribute or a text property in a property set. The
attribute list shows the text attributes that every selected object can
store a number in. The property set and property fields rank existing
choices shared by the scope first. They also show schema suggestions,
partial coverage, and any restrictions on writing the value. **Common Pset
per class** uses each class's common property set, such as
``Pset_DoorCommon`` and ``Pset_WallCommon``. A custom set is created where
needed. Assigning a number to a property inherited from a type creates an
occurrence override. Removing that override can make the inherited value
visible again.

**Clear Outside Scope** starts disabled. Enable it explicitly to clear
other objects of the chosen classes when assigning numbers. Assigning and
clearing from that operation use one undo step. Close the Naming and
Numbering dialog with **Esc** before pressing **Ctrl+Z** in the 3D Viewport.
The Blender status bar confirms when you undo or redo a numbering change.
The review counts outside-scope
clears separately from assignments, lists them first and marks them with an X.
Presets store the number parts. JSON import and IFC preset loading always
reset **Clear Outside Scope** to disabled.
