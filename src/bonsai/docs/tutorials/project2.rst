==============================
Project 2: Building a Bungalow
==============================

.. include:: /_incomplete_message.rst

In this project, we'll take your Bonsai skills to the next level by designing a complete bungalow.
You'll learn about roof design, advanced foundations, structural elements, and more complex MEP systems.
We'll also introduce basic costing and scheduling concepts.

The bungalow is a single-storey masonry house of 10m by 8m with strip footings,
a concrete base slab and ceiling, and a 35° gable roof with one dormer. It
stands on a small plot with a fictitious georeferenced location. You build it
from scratch, so you do not need any files from earlier projects.

Prerequisites
=============

- Completion of Project 0: Designing a Room
- Bonsai installed and activated

Learning Objectives
===================

- Set up a project with a plot and a georeferenced location
- Design and model a complete roof structure
- Create advanced foundations
- Incorporate structural elements
- Model roof openings and dormers
- Design underground services
- Create running services in subfloor space
- Generate detailed drawings
- Introduce basic costing and scheduling

Before You Start: the Bonsai Interface
======================================

Every button, field and tab this tutorial asks you to click is shown and named
before you use it for the first time. Most of them are on this first picture.
When a step uses something new, it comes with its own picture.

.. figure:: images/project2-ui.png
   :width: 100%
   :alt: The Bonsai interface with its areas numbered.

   The Bonsai interface. The numbers match the table below.

.. csv-table::
   :header: "No.", "Name", "What it is for"
   :widths: 6, 26, 68

   "1", "**Menu bar**", "**File**, **Edit**, **Render**, **Window**, **Help**. Bonsai adds its project commands to **File**."
   "2", "**Workspace tabs**", "Switch between layouts. Always work in the **BIM** tab."
   "3", "**Outliner**", "List of everything in the project. Click a row to select it."
   "4", "**3D Viewport**", "The model. Click an element here to select it."
   "5", "**Viewport header**", "**Object Mode**, **View**, **Select**, **Add**, **Object** and the display options."
   "6", "**Toolbar**", "The tools. The labels show the first tool of each group; hold the mouse on a tool to see the others in its group."
   "7", "**Navigation**", "Turn, zoom and move the view with the mouse."
   "8", "**Properties editor**", "All settings of the project and of the selected element."
   "9", "**Properties tabs**", "Choose what the Properties editor shows. See the next picture."
   "10", "**Status bar**", "Bonsai and Blender versions, hints for the current tool."

The **Properties tabs** (9) are small icons without names. Hold the mouse on an
icon to see its name.

.. figure:: images/project2-ui-tabs.png
   :width: 100%
   :alt: The tabs of the Properties editor, numbered from left to right.

   The tabs of the Properties editor, numbered from left to right.

.. csv-table::
   :header: "No.", "Tab", "No.", "Tab"
   :widths: 6, 44, 6, 44

   "1", "**Project Overview**", "7", "**Costing and Scheduling**"
   "2", "**Object Information**", "8", "**Facility Management**"
   "3", "**Geometry and Materials**", "9", "**Quality and Coordination**"
   "4", "**Drawings and Documents**", "10", "**Bookmark**"
   "5", "**Services and Systems**", "11", "**Blender Properties**"
   "6", "**Structural Analysis**", "", ""

Tutorial Steps
==============

1. Project Initialization
-------------------------

**Create the project**

.. figure:: images/project2-s1-file-menu.png
   :alt: The File menu with New IFC Project.

   **File** (1) > **New IFC Project** (2) > **New Metric (m) Project** (3).

1. Open Blender. In the **Workspace tabs**, click **BIM**.
2. In the **Menu bar**, click **File** (1). Move the mouse onto
   **New IFC Project** (2). A second list opens to the right. Click
   **New Metric (m) Project** (3).

   Bonsai creates the project at once, without a dialog. The **Outliner** now
   shows four new elements: ``IfcProject/My Project``, ``IfcSite/My Site``,
   ``IfcBuilding/My Building`` and ``IfcBuildingStorey/My Storey``.

**Rename the project**

.. figure:: images/project2-s1-outliner.png
   :alt: The four new elements in the Outliner.

   The four elements in the **Outliner**. Click the rows with the small
   brown axes icon, not the rows with the box icon above them.

3. In the **Outliner**, click the row ``IfcProject/My Project`` (4). It turns
   blue.

.. figure:: images/project2-s1-attributes.png
   :alt: The Object Information tab with Object Attributes and the Edit button.

   The **Object Information** tab (1) with the panel **Object Attributes** (2),
   the **Edit** button (3) and the current **Name**.

4. In the **Properties tabs**, click **Object Information** (1), the cube icon.
5. Look for the panel **Object Attributes** (2). If it is closed, click its
   title to open it. Click **Edit** (3).

.. figure:: images/project2-s1-attributes-edit.png
   :alt: Object Attributes in edit mode.

   After **Edit**: **Save Attributes** (1), the **Name** field (2) and the
   button to cancel without saving (3).

6. The attributes are now fields. Double-click the **Name** field (2), press
   :kbd:`Ctrl+A` to select the text, type ``Bungalow`` and press :kbd:`Enter`.
7. Click **Save Attributes** (1). To leave without saving, click the
   cross (3) instead.

   In the **Outliner**, the row is now called ``IfcProject/Bungalow``.

.. note:: The row with the box icon above it in the **Outliner** keeps the old
   name ``IfcProject/My Project``. That is only a Blender collection. The IFC
   file uses the new name.

**Rename the site, the building and the storey**

8. Repeat steps 3 to 7 for the rows (1), (2) and (3) of the **Outliner**
   picture:

   .. csv-table::
      :header: "Row in the Outliner", "New Name"

      "(1) ``IfcSite/My Site``", "``Bungalow Site``"
      "(2) ``IfcBuilding/My Building``", "``Bungalow``"
      "(3) ``IfcBuildingStorey/My Storey``", "``Ground Floor``"

**Set the elevation of the storey**

.. figure:: images/project2-s1-elevation.png
   :alt: The storey in edit mode with the row Elevation.

   The storey after **Edit**: the row **Elevation, m** (1) and its blue
   circle (2).

9. With ``IfcBuildingStorey/Ground Floor`` still selected, click **Edit** in
   **Object Attributes** once more.
10. Look at the row **Elevation, m** (1). It shows 0.00, but the field is
    greyed out: the value is empty, and other programs will read no elevation
    at all. Click the blue circle (2) at the right of the row. It turns white,
    and the elevation is now really 0.00.
11. Click **Save Attributes**.

    Click the **Project Overview** tab. Its panel **Spatial Decomposition**
    now shows ``Bungalow``, ``Bungalow Site``, ``Bungalow`` and
    ``Ground Floor`` at 0.000 m.

**Save the project**

.. figure:: images/project2-s1-save.png
   :alt: The Blender File View window.

   The **Blender File View** window: folder (1), file name (2) and
   **Save IFC** (3).

12. In the **Menu bar**, click **File > Save IFC Project**. The
    **Blender File View** window opens. If you have more than one screen, it
    may open on the other one.
13. At the top, choose the folder (1). At the bottom, double-click the file
    name (2), type ``project2.ifc`` and click **Save IFC** (3).

.. note:: See :doc:`/guides/authoring/starting_new_project` for other ways to
   start a project.

.. container:: blockbutton

  `Download project2-setup.ifc <files/project2-setup.ifc>`__

2. Plot and Location
--------------------

.. figure:: images/project2-site.png
   :width: 100%
   :alt: The plot of the bungalow and its georeferencing.

   The plot of the bungalow and its georeferencing.

The house stands on a plot of 20m by 25m with the street to the south. The
south-west corner of the house will be at 0,0. The ground is 0.30m below the
floor, so the plot lies at -0.30m.

**Add the plot**

.. figure:: images/project2-s2-add-menu.png
   :alt: The Add menu of the 3D Viewport with Mesh and Plane.

   **Add** (1) > **Mesh** (2) > **Plane** (3).

1. In the **Viewport header**, click **Add** (1). Move the mouse onto
   **Mesh** (2). A second list opens to the right. Click **Plane** (3).

   A small square of 2m by 2m appears at 0,0. At the bottom left of the
   **3D Viewport**, the panel **Add Plane** opens.

.. figure:: images/project2-s2-add-plane.png
   :alt: The Add Plane panel with the location fields.

   The panel **Add Plane** with the fields **Location X**, **Y** and **Z** (1).

2. In the panel **Add Plane**, set the location (1) to the centre of the plot.
   Double-click **Location X**, press :kbd:`Ctrl+A`, type ``5`` and press
   :kbd:`Tab` to go to the next field. Type ``6.5`` for **Y**, :kbd:`Tab`,
   ``-0.3`` for **Z**, and press :kbd:`Enter`.

.. figure:: images/project2-s2-dimensions.png
   :alt: The Sidebar of the 3D Viewport with the Item tab and Dimensions.

   The **Sidebar** with the tab **Item** (1) and the fields **Dimensions X**
   and **Y** (2).

3. Move the mouse into the **3D Viewport** and press :kbd:`N`. The
   **Sidebar** opens at the right edge of the viewport. Click its tab
   **Item** (1) if another tab is open.
4. Under **Dimensions** (2), double-click **X**, press :kbd:`Ctrl+A`, type
   ``20``, press :kbd:`Tab`, type ``25`` for **Y** and press :kbd:`Enter`.

   The plot now has the right size. **Scale** shows 10 and 12.5, because
   Blender has stretched the small square.

.. figure:: images/project2-s2-apply-scale.png
   :alt: The Apply menu with Scale.

   The menu **Apply** with **Scale** (1).

5. Keep the mouse in the **3D Viewport** and press :kbd:`Ctrl+A`. The menu
   **Apply** opens. Click **Scale** (1).

   **Scale** is now 1 again, and **Dimensions** still shows 20m by 25m. The
   size is now part of the shape itself, which is what the IFC file needs.

.. figure:: images/project2-s2-rename.png
   :alt: The Object Name field.

   The field **Object Name** (1).

6. Keep the mouse in the **3D Viewport** and press :kbd:`F2`. The field
   **Object Name** (1) opens. Press :kbd:`Ctrl+A`, type ``Plot`` and press
   :kbd:`Enter`.

**Make the plot an IFC element**

So far, the plot is only a Blender object. It becomes part of the IFC model
when you give it an IFC class.

.. figure:: images/project2-s2-class.png
   :alt: The Object Information tab with the fields to assign an IFC class.

   The **Object Information** tab (1) with **Products** (2), **Class** (3),
   **Predefined Type** (4) and **Assign IFC Class** (5).

7. In the **Properties tabs**, click **Object Information** (1). The panel
   **Object** shows four fields and a button.
8. Click **Products** (2) and choose **IfcElement** from the list.
9. Click **Class** (3). A long list of classes opens.

.. figure:: images/project2-s2-class-list.png
   :alt: Part of the list of classes with IfcGeographicElement.

   A part of the list of classes with **IfcGeographicElement** (1).

10. Click **IfcGeographicElement** (1). **Predefined Type** (4) changes to
    **TERRAIN**. Leave it as it is.
11. Click **Assign IFC Class** (5).

    In the **Outliner**, the plot is now called
    ``IfcGeographicElement/Plot``. The panel shows its attributes, and the
    lock icons next to **Scale** in the **Sidebar** are closed: Bonsai keeps the
    scale of IFC elements at 1.

**Move the plot to the site**

Bonsai puts every new element into the storey you are working on, here the
``Ground Floor``. The plot belongs to the site, not to the house.

.. figure:: images/project2-s2-container.png
   :alt: The panel Spatial Container with the storey and the edit button.

   The panel **Spatial Container** with the current container (1) and the
   pencil button (2).

12. In the **Object Information** tab, look for the panel
    **Spatial Container**. It shows ``IfcBuildingStorey/Ground Floor`` (1).
    Click the pencil button (2) at the right of the row.

.. figure:: images/project2-s2-container-edit.png
   :alt: The list of spatial containers with the site.

   The container field (1), the site in the list (2) and the button to
   save (3).

13. Click the container field (1). A list of the site, the building and the
    storey opens. Click ``IfcSite/Bungalow Site`` (2).
14. Click the tick (3) at the right of the field.

    In the **Outliner**, the plot has moved from the storey to
    ``IfcSite/Bungalow Site``.

**Give the project a location**

The coordinates in Bonsai are local: the corner of the house is at 0,0. The
georeferencing tells other programs where 0,0 lies on the map and at what
height.

.. figure:: images/project2-s2-georef-add.png
   :alt: The panel Georeferencing before anything is set.

   The panel **Georeferencing** (1) with the type **IfcMapConversion** (2) and
   the plus button (3).

15. In the **Properties tabs**, click **Project Overview**. Scroll down to the
    panel **Geometry** and click **Georeferencing** (1) to open it. It shows
    *Not Georeferenced*.
16. Leave the type at **IfcMapConversion** (2) and click the plus button (3).

.. figure:: images/project2-s2-georef-added.png
   :alt: The Georeferencing panel with the default values and the edit button.

   After the plus button: the default values and the pencil button (1).

17. Bonsai adds a georeferencing with the placeholder ``EPSG:3857`` and all
    values at 0. Click the pencil button (1) next to **Projected CRS**.

.. figure:: images/project2-s2-georef-edit.png
   :alt: The Georeferencing panel in edit mode with all values filled in.

   The fields to fill in (1) to (5) and the tick to save (6).

18. Fill in the fields. For each one, double-click it, press :kbd:`Ctrl+A`,
    type the value and press :kbd:`Enter`. Leave all other fields empty.

    .. csv-table::
       :header: "No.", "Field", "Value"
       :widths: 6, 34, 60

       "1", "**Name**", "``EPSG:25832`` (ETRS89 / UTM zone 32N)"
       "2", "**Description**", "``fictitious location``"
       "3", "**VerticalDatum**", "``DHHN2016``"
       "4", "**Eastings**, **Northings**, **OrthogonalHeight**", "``500000``, ``5500000``, ``200.3``"
       "5", "**Scale**", "``1``"

    **Angle** stays empty, so that the north of the project is the north of
    the map grid. **OrthogonalHeight** is the height of 0.00 above sea level:
    the floor is at 200.30m, the ground at 200.00m.
19. Click the tick (6) to save.

**Save the project**

20. Press :kbd:`Ctrl+S` with the mouse in the **3D Viewport**, or click
    **File > Save IFC Project**. Bonsai saves to ``project2.ifc`` again,
    without a dialog.

.. note:: The location is fictitious. In a real project, the surveyor provides
   the coordinate system and the values. See
   :doc:`/guides/authoring/advanced_modeling/georeferencing` for what they
   mean.

.. container:: blockbutton

  `Download project2-site.ifc <files/project2-site.ifc>`__

3. Advanced Foundation Design
-----------------------------

1. Model foundation walls and footings
2. Create a slab-on-grade foundation
3. Add insulation and damp-proofing elements
4. Model foundation vents and access points

4. Structural Elements
----------------------

1. Add load-bearing walls
2. Incorporate steel or wooden beams and columns
3. Model floor joists and subfloor
4. Create lintels for openings

5. Roof Design
--------------

1. Choose a roof style (gable, hip, combination)
2. Model roof trusses or rafters
3. Add roof sheathing and finishing materials
4. Create eaves, fascias, and soffits

6. Roof Openings and Dormers
----------------------------

1. Design and place skylights
2. Create chimney openings
3. Model dormers (if applicable)
4. Add roof vents

7. Underground Services
-----------------------

1. Design and model a septic system or sewer connection
2. Create water supply lines
3. Add electrical service entrance
4. Model gas lines (if applicable)

8. Subfloor Services
--------------------

1. Design HVAC ductwork in the subfloor space
2. Create plumbing runs
3. Model electrical conduits
4. Add insulation between floor joists

9. Interior and Exterior Finishes
---------------------------------

1. Apply wall finishes (drywall, plaster, etc.)
2. Add flooring materials
3. Model ceiling finishes
4. Create exterior cladding (siding, brick, stone)

10. MEP Systems
---------------

1. Design a more complex electrical system
2. Create a comprehensive HVAC layout
3. Model a complete plumbing system
4. Add smart home or security system elements

11. Detailed Drawings
---------------------

1. Generate foundation plans
2. Create framing plans (floor and roof)
3. Produce detailed sections showing construction assemblies
4. Design detail drawings for complex junctions (roof-wall, foundation-wall)

12. Basic Costing
-----------------

1. Assign basic cost data to building elements
2. Create a simple bill of quantities
3. Generate a basic cost estimate

13. Introduction to Scheduling
------------------------------

1. Break down the project into basic construction phases
2. Assign durations to major tasks
3. Create a simple Gantt chart

14. Final Steps and Export
--------------------------

1. Review and refine all IFC properties
2. Generate a complete set of drawings
3. Create a basic project manual with drawings, cost estimate, and schedule

Conclusion
==========

Congratulations on designing a complete bungalow!
You've now expanded your skills to include more complex architectural and engineering concepts,
as well as basic project management tools.

Next Steps
==========

- Experiment with different bungalow styles and layouts
- Dive deeper into structural engineering concepts
- Explore more advanced MEP system designs
- Learn about energy modeling and sustainability features
- Develop more detailed cost estimates and construction schedules

In the next project, we'll scale up to a multi-story single-family home, introducing concepts like complex roofs,
advanced MEP systems, and basic site landscaping.
