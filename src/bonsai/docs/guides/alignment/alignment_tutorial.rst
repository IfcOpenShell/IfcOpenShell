..
   This file was generated with the assistance of an AI coding tool.

Getting Started with Alignments
===============================

This tutorial walks you through one alignment from start to finish. You'll draw a short road, give
it two curves, add a vertical profile, cant and stationing, and then learn how to change it. It
takes about 30 minutes.

You don't need any civil engineering software, but it helps to know what a PI, a tangent and a
horizontal curve are. The words used here are explained in the `Glossary`_ at the end. For a
reference to every alignment tool, see :doc:`alignment`.

What you'll build is a road called **Main Street**:

- It starts at the origin and runs east for 400 m, turns 30° left, runs 500 m, turns 45° right,
  and runs 400 m to its end.
- The first turn is a circular curve with a 300 m radius.
- The second turn is a 400 m radius curve with 60 m clothoid spirals on each side.
- The profile climbs at 2 %, falls at 1.2 % and climbs again at 0.8 %, with parabolic vertical
  curves at each change of grade.
- Its stationing starts at 1+000.

.. image:: main_street_plan_profile.png
   :alt: Main Street roadway plan and profile
   :width: 100%
   :align: center

   Main Street horizontal and vertical alignment.


.. contents:: Contents
   :local:
   :depth: 1

Before you start
----------------

You need:

- Blender with a Bonsai build that includes the alignment authoring tools. If you don't see buttons
  such as **Draw Horizontal Alignment**, your build doesn't have them yet.
- A new, empty Blender scene.

Some things work differently from the rest of Bonsai:

- **Alignments need an IFC4X3 project.** IFC4 and IFC2X3 have no alignment layouts. You can't
  convert an existing IFC4 project by adding an alignment to it.
- **The alignment is the design.** You don't edit its geometry by moving vertices in Edit Mode.
  You edit PIs, curves and segments, and Bonsai rebuilds the geometry from them.
- **The tools are in their own tab.** In the Bonsai properties panel, open the **Alignments** tab.
  Its icon looks like an animation curve. All the panels named below (**Add Alignment**,
  **Vertical Alignment**, **Stationing**, **Alignment Segments**) are in that tab.

Create an IFC4X3 project
------------------------

1. In the Bonsai **Project Overview** tab, find the new-project settings.
2. Set **IFC Schema** to **IFC4X3**.
3. Set the length unit to metres. The numbers in this tutorial are in metres.
4. Set the Template to IFC4X3 Road Template.
4. Create the project.

.. image:: create_project.png
   :alt: Create project dialog in Bonsai
   :width: 100%
   :align: center

   Create project dialog in Bonsai


You now have an empty project with a site and a road. The site and road are spatial containers. What we need is an alignment, which is a linear referencing element.
An alignment doesn't belong to the road, but the elements of the road can be positioned relative to the alignment.

.. note::

   If your project uses a map conversion (a real-world coordinate system), the Eastings and
   Northings that Bonsai shows include it, and bearings are grid bearings. This tutorial works
   without one. Everything is near the origin.

Add an alignment
----------------

1. Open the **Alignments** tab.
2. Click **Add Alignment**.
3. Set **Name** to ``Main Street``.
4. Set **Definition** to **Layouts (PI method)**. This gives you horizontal, vertical and cant
   layouts that you draw PI by PI. It is the usual choice for design work.
5. Leave **Define Start Station** on and set **Start Station** to ``1+000``. You could type
   ``1000`` instead, which means the same thing.
6. Click **OK**.

.. image:: new_alignment.png
   :alt: Add alignment dialog in Bonsai
   :width: 100%
   :align: center

   Add alignment dialog in Bonsai


The alignment exists, but it has no geometry yet. Nothing appears in the viewport until you draw
the horizontal alignment.

Draw the horizontal alignment
-----------------------------

A horizontal alignment is drawn as a series of straight tangents that meet at PIs (points of
intersection). Every PI starts as a sharp corner. You add the curves afterwards, in the next
section.

1. With **Main Street** selected, click **Draw Horizontal Alignment**.
2. **Start point:** click at the origin. Snapping works as it does in Bonsai's other polyline
   tools, so snap to the world origin if you can.
3. **PI 1:** type the leg instead of clicking.

   - Press :kbd:`D` and type ``400`` for the distance.
   - Press :kbd:`A` and type ``0`` for the angle. For the first leg, a plain angle is measured
     counter-clockwise from east, so ``0`` points due east.
   - Confirm the point. PI 1 is now at (400, 0).

4. **PI 2:** press :kbd:`D` and type ``500``, then press :kbd:`A` and type ``30 00 Lt``. This is a
   *deflection*: turn 30° 00′ left of the tangent you're on. PI 2 lands at about (833.01, 250.00).
5. **End point:** press :kbd:`D` and type ``400``, then press :kbd:`A` and type ``45 00 Rt``. The
   end point lands at about (1219.38, 146.47).
6. Right-click or press :kbd:`Enter` to finish. If you make a mistake, press :kbd:`Esc` to cancel
   without creating anything, and start again.


.. image:: draw_alignment.gif
   :alt: Draw alignment
   :width: 100%
   :align: center

   Draw alignment


While you type, the **Bearing** readout shows the direction of the tangent you're drawing. The
second tangent is north 60° east, and the last one is south 75° east.

The **Angle** field accepts three kinds of input:

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - You type
     - It means
   * - ``30``
     - A plain angle in degrees
   * - ``N 30 15 24 E``
     - A quadrant bearing: north 30° 15′ 24″ east
   * - ``12 30 Rt``
     - A deflection of 12° 30′ to the right of the last tangent

For any leg after the first, a plain angle is measured from the previous leg, the same way
Bonsai's polyline tool measures it. Bearings and deflections are easier to read, so this tutorial
uses those.

When you finish, the alignment is a sharp-cornered line with a marker at PI 1 and at PI 2.

Add curves at the PIs
---------------------

PI 1: a circular curve
^^^^^^^^^^^^^^^^^^^^^^

1. Click the PI 1 marker in the viewport. Its settings appear in the **Alignments** tab.
2. Set **Curve Type** to **Circular**.
3. Set **Radius** to ``300``.
4. Click **Apply Curve**. Bonsai regenerates the whole alignment from the markers.

PI 2: a curve with spirals
^^^^^^^^^^^^^^^^^^^^^^^^^^

1. Click the PI 2 marker.
2. Set **Curve Type** to **Spiral-Circular-Spiral**.
3. Set **Radius** to ``400``.
4. Set both spiral lengths to ``60``.
5. Leave **Spiral Family** as **Clothoid**, the usual spiral.
6. Click **Apply Curve**.

Finish
^^^^^^

Click **Finish** to remove the markers.


.. image:: add_curves_at_pi.gif
   :alt: Add curves at PI
   :width: 100%
   :align: center

   Add curves at PI 1 and PI 2

The horizontal alignment now has 7 segments, about 1278.8 m in all:

.. list-table::
   :header-rows: 1
   :widths: 10 30 30 30

   * - #
     - Segment
     - Length (m)
     - Radius (m)
   * - 1
     - Line
     - 319.615
     -
   * - 2
     - Circular
     - 157.080
     - 300
   * - 3
     - Line
     - 223.780
     -
   * - 4
     - Clothoid
     - 60.000
     - ∞ → 400
   * - 5
     - Circular
     - 254.159
     - 400
   * - 6
     - Clothoid
     - 60.000
     - 400 → ∞
   * - 7
     - Line
     - 204.165
     -

The table may also list a zero-length segment at the end. IFC requires it to mark the end point,
and it isn't an error.

.. tip::

   **Apply Curve** reports an error when the tangents on either side of a PI are too short for its
   curve and spirals. Try a smaller radius or shorter spirals.

Review what you made
--------------------

Open the **Alignment Segments** panel. Main Street should be selected. If it isn't, choose it from
the list at the top or click it in the viewport.

- **Horizontal** rows show each segment's type, length, radius, bearing, and start Easting and
  Northing.
- **Click a segment's number** to highlight that segment. For segment 2, the circular curve, the
  viewport shows:

  - grey tangent lines from the P.C. and P.T. to the P.I.;
  - radial lines to the centre of the curve;
  - labels with the station and Easting/Northing of the P.C., P.I., P.T. and centre;
  - a **curve data** box listing R, T, Δ, L, LC, E and M.

For segment 2 you should see R = 300, Δ = 30° 00′ 00″ Lt and L = 157.08. T = 300 tan 15° ≈ 80.38.

.. image:: segment_2.png
   :alt: Segment 2 curve data
   :width: 100%
   :align: center

   Segment 2 curve data

Try segment 4 or 6 as well. A spiral shows R1 and R2 (∞ at the straight end), T1 and T2, and short
normal ticks instead of radial lines.

The text icon on a layout's row turns these labels on and off.

Draw the vertical alignment
---------------------------

The vertical alignment (the profile) gives elevations along the horizontal alignment. You draw it
in the **profile view**, a graph that docks below the 3D viewport. Its horizontal axis is station
and its vertical axis is elevation.

Open the profile view
^^^^^^^^^^^^^^^^^^^^^

- In the Alignments tab, click the graph icon next to **Vertical Profile**.
- :kbd:`Shift` + mouse wheel pans along the alignment.
- :kbd:`Home` fits the whole alignment in the view.
- **VE** sets the vertical exaggeration. Try 10 so the grades are easy to see.

Draw the VPIs
^^^^^^^^^^^^^

The profile is a series of grades that meet at VPIs (vertical points of intersection). You'll type
each VPI's **Elevation** and **Slope** from the previous VPI. Any two of Elevation, Slope and
Distance Along fix a VPI. With only one typed, the mouse supplies the other.

1. Select Main Street. In the **Vertical Alignment** panel, click **Draw Vertical Alignment**. The
   profile view opens if it isn't open already.
2. **Start point:** press :kbd:`E` and type ``100``. The start point is always at the start of the
   alignment, so its elevation is the only value you can type.
3. **VPI 1:** press :kbd:`E` and type ``110``, then press :kbd:`S` and type ``2``. A 2 % grade
   rising 10 m puts it 500 m along.
4. **VPI 2:** press :kbd:`E` and type ``104``, then :kbd:`S` and ``-1.2``. That puts it 500 m
   further on, 1000 m along.
5. **End point:** press :kbd:`E` and type ``106``, then :kbd:`S` and ``0.8``. That puts it 1250 m
   along.
6. Right-click or press :kbd:`Enter` to finish.

Use :kbd:`Tab` to cycle through the fields, and :kbd:`Backspace` to remove the last VPI if you
place one wrongly.


.. image:: draw_vertical_alignment.gif
   :alt: Draw vertical alignment
   :width: 100%
   :align: center

   Draw vertical alignment


Add the vertical curves
^^^^^^^^^^^^^^^^^^^^^^^

The VPIs are now listed in the **Vertical Alignment** panel.

1. For VPI 1, set **Curve** to parabolic and the length to ``150``.
2. For VPI 2, set **Curve** to parabolic and the length to ``120``.
3. Click **Apply Vertical Curves**, then **Finish**.


.. image:: add_vertical_curves.gif
   :alt: Add vertical curves
   :width: 100%
   :align: center

   Add vertical curves

Make it the same length as the horizontal
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

The profile ends 1250 m along, but the horizontal is about 1278.8 m long. In the **Alignment
Segments** panel, the vertical's row shows that it ends about 28.8 m short of the horizontal.
Click **Match**, and its last grade is extended to the end of the horizontal.

.. image:: match_alignment_length.png
   :alt: Match alignment length
   :width: 100%
   :align: center

   Match alignment length


This is normal. The horizontal is shorter than the sum of its tangents, because curves cut the
corners. You often won't know its exact length when you draw the profile.

Look at the 3D result
^^^^^^^^^^^^^^^^^^^^^

Orbit the 3D viewport. The alignment now rises and falls. Click a vertical segment's number in the
Alignment Segments panel to highlight it in the profile view.

Add cant
--------

Cant (superelevation) is the height difference between the two rails of a railway, or the two
edges of a carriageway. You can skip this section for a simple road.

1. In the **Alignment Segments** panel, click **Generate Cant Layout** on the vertical's row.
2. Set **Cant** to ``0.1``, which is 100 mm in a project in metres. This is the full difference in
   height on the curves.
3. Click **OK**.

.. image:: generate_cant_layout.png
   :alt: Generate cant layout
   :width: 100%
   :align: center

   Generate cant layout


Bonsai builds the cant from the horizontal segments:

- The tangents have no cant.
- The circular curves have full cant, with the outer rail raised.
- On a spiral, the cant changes in a straight line from 0 to full.

Look at the two curves:

- **PI 2 has spirals**, so the cant runs up smoothly over the 60 m spirals.
- **PI 1 has no spirals**, so its cant steps from 0 to full at the P.C., and back at the P.T. This
  is why spirals are recommended wherever the cant changes. Try giving PI 1 spirals in
  `Change the design`_ and watch the step disappear.

The cant rows in the Alignment Segments panel show the left and right rail cant at the start and
end of each segment, multiplied by 1000. In a project in metres, that is millimetres.

When you edit the horizontal later, the cant layout is updated to match it.

Stationing and key points
-------------------------

.. image:: station_equation_and_key_point_layout.png
   :alt: Station equation and key point layout
   :width: 100%
   :align: center

   Station equation and key point layout


Stations
^^^^^^^^

A station is a position along the alignment. Main Street's stations start at 1+000, so a point
250 m along is at station 1+250. You can see the start station in the **Stationing** panel.

- Click the pencil icon next to the start station to change it.
- Click **Add Station Equation** to change the numbering part-way along. For example, enter a
  **Distance Along** of ``600``, an **Incoming Station** of ``1+600`` and an **Outgoing Station**
  of ``2+000``. That makes a gap in the numbering: the station jumps from 1+600 to 2+000 at that
  point. A smaller outgoing station makes an overlap instead.


.. image:: station_equation.png
   :alt: Station equation
   :width: 100%
   :align: center

   Station equation

Key points
^^^^^^^^^^

Click **Generate Key Points**. Bonsai adds a referent at every point where one segment meets the
next, named with the alignment, the station and the kind of point. For the horizontal alignment
they are:

.. code-block:: text

   Main Street 1+000.000 (P.O.B.)
   Main Street 1+319.615 (P.C.)
   Main Street 1+476.695 (P.T.)
   Main Street 1+700.475 (T.S.)
   Main Street 1+760.475 (S.C.)
   Main Street 2+014.634 (C.S.)
   Main Street 2+074.634 (S.T.)
   Main Street 2+278.799 (P.O.E.)

The vertical alignment adds P.V.C., P.V.I. and P.V.T. points as well.

The key points update whenever you edit the alignment. Use **Regenerate Key Points** to rebuild
them, or the cross to remove them.

Change the design
-----------------

Designs change. Here are the most common edits.

Move a PI
^^^^^^^^^

1. Select Main Street and click **Edit PIs**, the marker icon next to **Draw Horizontal
   Alignment**. Markers appear at the start, the end and each PI.
2. Drag a marker, or select one and use **Move with Distance/Angle** to move it a typed distance.
   For example, a distance of ``20`` at an angle of ``90`` moves it 20 m north.
3. Click **Apply Curve**, then **Finish**.

The curves you set are kept. Segments keep their GlobalIds wherever they still belong to the same
PI, so anything that refers to them stays connected.

Change a curve
^^^^^^^^^^^^^^

1. Click **Edit PIs** and select the PI's marker.
2. Change its settings. For example, give PI 1 the curve type **Spiral-Circular-Spiral** with
   40 m spirals.
3. Click **Apply Curve**, then **Finish**.

Add or remove a PI
^^^^^^^^^^^^^^^^^^

In **Edit PIs**:

- select a marker and click **Insert PI** to add a PI halfway along the next tangent;
- select a PI and click **Delete PI** to remove it.

Type exact values in a table
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Edit PIs (Table)** lists every PI's Easting, Northing and curve settings. This is the quickest
way to type survey coordinates or change many curves at once. Click **Apply Horizontal Curves**,
then **Finish**.

Extend the road
^^^^^^^^^^^^^^^

Click **Extend**, the arrow icon, and draw more PIs past the end, as in
`Draw the horizontal alignment`_. The old end point becomes a sharp PI. The vertical and cant
layouts aren't extended, so use **Match** or **Extend Vertical** afterwards.

Edit the profile
^^^^^^^^^^^^^^^^

In the **Alignment Segments** panel, click **Edit PIs** on the vertical's row. Change the VPIs in
the list, or click **Drag PIs in Profile** and drag them in the profile view. Then click **Apply
Vertical Curves** and **Finish**.

Save and check the file
-----------------------

1. Save the IFC with :kbd:`Ctrl` + :kbd:`S`, or **File > Save Project** in the Bonsai menu.
2. If you like, open the file in another IFC4X3 viewer to check it.

The file contains:

- an ``IfcAlignment`` named Main Street;
- an ``IfcAlignmentHorizontal``, an ``IfcAlignmentVertical`` and an ``IfcAlignmentCant``, each with
  its ``IfcAlignmentSegment`` entities. These are the design.
- an ``IfcCompositeCurve``, an ``IfcGradientCurve`` and an ``IfcSegmentedReferenceCurve``. These are
  the geometry built from the design.
- ``IfcReferent`` entities for the stationing and the key points.

Bonsai keeps the design and the geometry in step. If you edit one in another tool, the other may
not follow.

Do the same thing in Python
---------------------------

Everything above can also be scripted with ``ifcopenshell.api.alignment``. This script builds the
same horizontal and vertical alignments, and prints the segment lengths listed in
`Add curves at the PIs`_.

.. code-block:: python

   import math
   import ifcopenshell.api.alignment
   import ifcopenshell.api.project
   import ifcopenshell.api.root
   import ifcopenshell.api.unit

   model = ifcopenshell.api.project.create_file(version="IFC4X3")
   ifcopenshell.api.root.create_entity(model, ifc_class="IfcProject", name="Alignment Tutorial")
   ifcopenshell.api.unit.assign_unit(model, length={"is_metric": True, "raw": "METERS"})

   # Horizontal PIs (X, Y): the start, PI 1, PI 2 and the end
   pi2 = (400 + 500 * math.cos(math.radians(30)), 500 * math.sin(math.radians(30)))
   end = (pi2[0] + 400 * math.cos(math.radians(15)), pi2[1] - 400 * math.sin(math.radians(15)))
   hpoints = [(0.0, 0.0), (400.0, 0.0), pi2, end]

   # One entry per interior PI: a radius, or (radius, spiral in, spiral out) for clothoid spirals
   radii = [300.0, (400.0, 60.0, 60.0)]

   # Vertical PIs (distance along, elevation), and one parabolic curve length per interior VPI
   vpoints = [(0.0, 100.0), (500.0, 110.0), (1000.0, 104.0), (1250.0, 106.0)]
   lengths = [150.0, 120.0]

   alignment = ifcopenshell.api.alignment.create_by_pi_method(
       model, "Main Street", hpoints, radii, vpoints, lengths, start_station=1000.0
   )

   horizontal = ifcopenshell.api.alignment.get_horizontal_layout(alignment)
   for segment in ifcopenshell.api.alignment.get_layout_segments(horizontal):
       params = segment.DesignParameters
       print(params.PredefinedType, round(params.SegmentLength, 3))

   model.write("main_street.ifc")

This script doesn't use **Match**, so its vertical ends 1250 m along.

Other functions you'll find useful are ``create_as_polyline``, ``create_as_offset_curve``,
``add_stationing_referent``, ``station_from_distance_along`` and
``get_horizontal_curve_parameters``. The last one returns the values in the curve data box. You
can also build an alignment from a CSV file of PIs with **File > Import > Alignment (.csv)**. The
CSV format is described in :doc:`alignment`.

Troubleshooting
---------------

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Problem
     - What to check
   * - There's no **Alignments** tab, or its tools are missing
     - A project must be loaded, your Bonsai build must include the alignment tools, and alignments
       need an IFC4X3 project.
   * - **Add Alignment** doesn't offer **Offset Curve**
     - Offset curves need another alignment in the project to offset from.
   * - **Apply Curve** reports an error
     - The curve and spirals don't fit between the PIs on either side. Use a smaller radius or
       shorter spirals, or move the PIs apart.
   * - A VPI won't go where you want it
     - VPIs must stay in order along the alignment and can't go past its end.
   * - The vertical's row says it ends short or past
     - Click **Match** on that row.
   * - **Viennese bend** isn't in the Spiral Family list
     - It is only offered once the alignment has a cant layout.
   * - A compound or reverse curve won't close
     - On the side where the two curves join, neither curve may have a spiral. See "Compound and
       reverse curves" in :doc:`alignment`.
   * - You can't delete the horizontal layout
     - Layouts are deleted from the top down: the cant first, then the vertical, then the
       horizontal.

Next steps
----------

:doc:`alignment` covers these, which this tutorial doesn't:

- **Compound and reverse curves:** two curves that meet with no tangent between them.
- **Multiple verticals:** for example the profiles of the left and right edges of a road.
- **Polyline alignments:** straight legs only, in 2D or 3D, for early planning or survey data.
- **Offset curve alignments:** an edge of pavement, a curb or a second track at a set offset,
  which can vary along its length.
- **Editing segments in a table:** for layouts that weren't made by the PI method.

Glossary
--------

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Term
     - Meaning
   * - Alignment
     - The reference line a road, railway, bridge or tunnel is built along.
   * - Horizontal alignment
     - The alignment in plan: tangents, circular curves and spirals.
   * - Vertical alignment (profile)
     - Elevation along the horizontal alignment: grades joined by parabolic curves.
   * - Cant (superelevation)
     - The height difference between the two rails, or the two edges of the road.
   * - Tangent
     - A straight segment.
   * - PI
     - Point of intersection: where two tangents would meet if there were no curve.
   * - VPI (P.V.I.)
     - Vertical point of intersection: where two grades meet.
   * - Spiral (transition)
     - A curve whose radius changes gradually, easing between a tangent and a circular curve. The
       clothoid is the usual one.
   * - Deflection (Δ)
     - How far the alignment turns at a PI.
   * - Station
     - A position along the alignment, written like ``1+250`` (1250 m from station 0+000).
   * - Station equation
     - A point where the station numbering jumps or overlaps.
   * - P.O.B. / P.O.E.
     - Point of beginning / point of ending.
   * - P.C. / P.T.
     - Point of curvature (tangent to curve) / point of tangency (curve to tangent).
   * - T.S., S.C., C.S., S.T.
     - Tangent to spiral, spiral to curve, curve to spiral, spiral to tangent.
   * - P.C.C. / P.R.C.
     - Point of compound curve / point of reverse curve.
   * - R, T, L, LC, E, M
     - Radius, tangent length, curve length, long chord, external distance, middle ordinate.
   * - Referent
     - An IFC point on the alignment that carries a station or a name, such as a key point.
