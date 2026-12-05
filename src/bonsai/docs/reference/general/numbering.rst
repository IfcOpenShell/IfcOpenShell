.. This file was generated with the assistance of an AI coding tool.

Numbering Tool
==============

Open an IFC project, select the objects you want to number in the 3D
Viewport, and choose **Object > IFC Numbering…**. The dialog has three steps.

1. **Elements** starts with the IFC objects that were selected when the
   dialog opened. Review the counts and narrow the scope in the scrollable
   IFC class list. **Structural Only** includes elements with a true
   ``LoadBearing`` property and foundations that lack that property.
   To include objects outside that selection, turn off **Opening Selection**.
2. **Numbering** sets the spatial order, counters and number format. For
   doors, for example, use the format ``D-{E}``.
3. **Storage and Review** chooses the destination, such as **Tag**. Review
   the counts, warnings and scrollable list of before and after values. Then
   choose **Assign Numbers** or switch to **Clear** to review and remove
   numbering values.

To select different objects, close the dialog and reopen it after changing
the selection in the viewport. The preset bar above the three steps is
available throughout the dialog. Loading a preset keeps the dialog's
opening-selection, visibility, and structural scope choices.

The class list shows how many objects match the current selection and
visibility filters. Click a class to select it individually, then click
other classes to add them. **All** includes every class under the parent.
Choose **Other IFC Class** to enter a parent class from the IFC schema.
Use the search field to find classes in a long list.

Spatial order
-------------

Choose the axes in priority order, a direction for each axis and the tolerance
in millimetres. On each axis, a new group starts when an object exceeds the
tolerance measured from the first object in the group. The next axis sorts
within that group. Reversing an axis reverses its groups and leaves group
membership intact. The reference location can be the bounding-box minimum
or centre.

Number formats
--------------

Use ``{E}`` for the overall counter, ``{T}`` for a counter per IFC class,
and ``{S}`` for the building storey. A missing storey is represented by
``x``. Use ``[T]``, ``[TT]``, or ``[TF]`` for the first letter,
capital letters, or full IFC class name without the ``Ifc`` prefix.
Choose **Custom** for the storey counter to see all building storeys and
their indices. Click an index to edit it or use its reset button to restore
the automatic value. The storey counter adds its start value to the index.
For lettered or zero-padded starts, use the arrows to step through values
or click the start value to type it, for example ``aa``. The number of
leading zeroes in the assigned values depends on the numbering range.

Storage and presets
-------------------

The default destination is the IFC ``Tag`` attribute. You can also use
another IFC text attribute or a text property in a property set. A property
set inherited from a type is overridden on the occurrence when assigning a
number. Removing a local override can make an inherited value visible again.

**Clear Outside Scope** starts disabled. Enable it explicitly to clear
other objects of the chosen classes when assigning numbers. Assigning and
clearing from that operation use one undo step. Close the Numbering
dialog with **Esc** before pressing **Ctrl+Z** in the 3D Viewport.
The Blender status bar confirms when you undo or redo a numbering change.
The review counts outside-scope
clears separately from assignments, lists them first and marks them with an X.
Saving or loading presets
uses the original numbering preset format. JSON import and IFC preset loading
always reset **Clear Outside Scope** to disabled.
