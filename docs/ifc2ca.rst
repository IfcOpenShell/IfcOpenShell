Ifc2CA
======

Ifc2CA converts IFC structural analysis models to FEM structural analytical models to be used in
Code_Aster, runs the analysis, and reads its results.

It reads an ``IfcStructuralAnalysisModel``: its curve and surface members, their materials and
profiles, the point, curve and surface connections with their boundary conditions, and the actions
grouped in load groups, load cases and load combinations. From these it writes:

- a JSON description of the analytical model;
- a Salome script that builds the geometry and the mesh;
- the Code_Aster command (``.comm``) and export files.

After Code_Aster has run, Ifc2CA checks the run (the load conversion and the solution equilibrium,
below) and reads its displacements, internal forces and support reactions as tables, in CSV or JSON.
They can also be written into the IFC model: one ``IfcStructuralResultGroup`` per load case or load
combination, holding one group per result type, holding ``IfcStructuralCurveReaction`` and
``IfcStructuralSurfaceReaction`` entities, and for support reactions ``IfcStructuralPointReaction`` at a
point support and ``IfcStructuralCurveReaction`` along a curve support.

Requirements
------------

- IfcOpenShell-Python, numpy, jinja2, meshlane and h5py (meshlane reads Code_Aster's MED result files).
- `Salome <https://www.salome-platform.org>`_, to run the meshing script, installed or in a container image.
  The default image is ``docker.io/simvia/salome:9.16.0``.
- `Code_Aster <https://code-aster.org>`_, run directly or in a container image, with its ``run_aster`` or
  ``as_run`` launcher. The default image is ``docker.io/simvia/code_aster:17.4.22``.

The images are run with docker, or with podman where it is asked for with ``--engine podman`` or where only podman
is installed; either pulls an image on its first run. With podman the run folder is relabelled for SELinux and the
container runs as you, so the files it writes are yours; under ``sudo podman`` they belong to root. On Fedora, for
example, ``podman`` is all that is needed:

.. code-block:: console

    $ sudo dnf install podman
    $ podman pull docker.io/simvia/salome:9.16.0 docker.io/simvia/code_aster:17.4.22

Where ``podman-docker`` is installed, ``docker`` is podman's stand-in and ifc2ca takes it for docker: pass
``--engine podman``.

Rootless podman maps 65536 user ids by default, fewer than the Salome image holds files of, and its pull fails with
``potentially insufficient UIDs or GIDs available in user namespace``. Pull it once with ``podman --storage-opt
overlay.ignore_chown_errors=true pull docker.io/simvia/salome:9.16.0``, which gives those files to you, or widen
the range in ``/etc/subuid`` and ``/etc/subgid`` and run ``podman system migrate``.

The Code_Aster images run only on processors with AVX2 (x86-64-v3); on an older one Python stops at once with
``Illegal instruction``.

Each structural item needs a topology representation (``Vertex``, ``Edge`` or ``Face``), preferably
in the ``Reference`` subcontext with the ``GRAPH_VIEW`` target view. Models that keep it in the top
level ``Model`` context are read as well. Every item of the analysis model uses the model's
``SharedPlacement``, as IFC asks, so that their topology shares one frame; a model with an item placed
elsewhere is refused, naming the items.

Each member needs a material that states a ``YoungModulus``. A curve member takes its material and its
profile from an ``IfcMaterialProfileSet``, and a surface member its material from an ``IfcMaterial`` or an
``IfcMaterialLayerSet`` and its ``Thickness``, which must be above zero. A load-transfer panel (below) needs
neither. A profile gives its section by the ``CrossSectionArea``, ``MomentOfInertiaY``, ``MomentOfInertiaZ``
and ``TorsionalConstantX`` of its ``Pset_ProfileMechanical``. An I-shape takes from its
dimensions the values the pset leaves out, with a warning naming them, or all four where it has no such pset.
A solid or hollow rectangle that states none of them is given by its dimensions. A material may state a
``PoissonRatio``, a ``ShearModulus`` or both. One that states both, and a shear modulus more than a hundredth from the
E / 2(1 + ν) of an isotropic material, as timber does, twists by the shear modulus it states: a beam in torsion, and a
surface member in its plane and in bending, along its local axes. A member without these is refused before any file is written, naming it, its
material or its profile.

Every curve member is run as a beam, in a linear analysis. Its ``PredefinedType`` may say it carries less: axial
force only for a ``PIN_JOINED_MEMBER``, axial tension only for a ``CABLE``, no axial compression for a
``TENSION_MEMBER`` and no axial tension for a ``COMPRESSION_MEMBER``. ``parse`` and ``mesh`` name these members in a
warning. The results of a load case or combination hold where every one of them stays within its type. For example,
with bracing of ``TENSION_MEMBER``, they hold where no bracing is in compression.

Every surface member is run as a shell, whatever its ``PredefinedType``, but for load-transfer panels. Of the
bounds of its face, the one around the largest area is its outline and the others are openings: it is not meshed
there, and its loads and its weight act on the area that is left. The same holds for a surface connection, which
holds nothing in its openings, and for a load-transfer panel.

A load-transfer panel passes its loads on without stiffness of its own: cladding, a deck that is not modelled,
or the surface a wind load acts on. It is an ``IfcStructuralSurfaceMember`` with the ``PredefinedType``
``USERDEFINED`` and the ``ObjectType`` ``LOAD_TRANSFER``, as `agreed for IFC
<https://github.com/IfcOpenShell/analysis-models/issues/9>`_. It is not meshed. It bears on each of its
``IfcStructuralCurveConnection`` that also joins another member or has a condition that holds it, along the part
of the connection's line that lies on the panel. A connection joined to panels alone takes nothing, and neither
does a point or surface connection, such as a column at the panel's corner, which a warning names. The load at
each point of the panel is shared by the lever rule between the nearest bearing edge and the next one that a line
from there through the load meets, so that its force and its moment are kept: a uniform load on a rectangle with
four bearing edges gives the usual trapezia and triangles, and with two opposite ones half to each.

- Where all the bearing edges lie on one line, as at a balcony, they take the moment of the load about them as well.
- Where they lie on two parallel lines, the panel spans from line to line. Where it hangs over one of them, as at
  eaves, that line takes more than the load there and the other is lifted. Where the line through the load meets no
  edge opposite, each line takes its share at the nearest point of its edges, and some of the moment is lost.
- Otherwise, where no bearing edge is opposite, the nearest takes the whole load, and the moment of moving it there
  is lost.

``parse`` and ``mesh`` name a panel that loses some of its load's moment in a warning, with the moment. The edges are
taken as a file draws them: one a thousandth of the panel's size from it lies on it, and edges whose lines are less than
a hundredth of its size apart, such as those of walls of different thickness in a row, are on one line. A connection
that bears and lies farther off is refused, naming it.

The panel's own weight is passed on in the same way, where it has a material and a thickness, and so are point loads
and line loads on connections joined to panels alone. The loads go to the curve connections, whose relationships
carry them on to beams, walls and slabs, or whose own condition takes them to the ground. A panel with a load and no
bearing edge is refused, naming it. The IFC file keeps the panel's loads alone: what ifc2ca works out from them is
in the JSON that ``parse`` writes, as ``line_loads`` of the connections.

Each member meets the connections it is related to. A relationship that joins a member to a connection
its topology does not reach, such as a beam drawn short of its column or below its slab, stops ``mesh``
before it writes any file, and ``run`` before it writes the command file, naming the member, the connection
and their distance. An intended offset is stated with ``IfcRelConnectsWithEccentricity``. To a point
connection, its ``PointOnRelatingElement`` gives the point on the member in the member's local axes: along a
curve member from its start, and on a surface member by the axes of its surface. A point within 2 mm of the
surface, as the rounding of a file may leave it, is taken on it, and one farther off is stopped as a gap is. A curve or
surface connection lies on the members related to it, together: a line support running past its slab's
corners, across its opening or past the end of its beam, a line support that a beam only crosses, or a surface
support larger than its slab's outline is stopped the same way, naming the connection and a point of it off its members. A surface
support related to a beam holds the beam's line, and may be wider. ``--skip-connection-check`` meshes, writes
and runs the model as it is, with the report as a warning, where Salome may stop on a connection it cannot
find on a member. Shapes closer than the model's tolerance, a millionth of its extent, meet: the mesh joins a
member and a connection that close as the connection check takes them, so that a beam drawn a hair past its
connection or beside a support, or a support drawn a hair off a slab, is meshed and tied as one drawn exactly.

A relationship that states no condition, or leaves a value of its condition unset, is rigid in that
direction. A connection's own condition is free where it leaves a value unset. A stiffness in a relationship's
condition is a spring between the member and the connection, along the relationship's axes, as at the end of a beam
with a semi-rigid joint. A stiffness in a connection's own condition is a spring to the ground, along the connection's
axes. A negative stiffness at a point or along a line is applied as it stands, as IFC4 allows, and named in a warning:
a file that means a rigid direction by -1, as IFC2X3 wrote it, is to state true instead.

A member may meet only part of a curve connection's line: a beam crossing a line support that a slab or
another beam lies along, or one of two beams lying end to end along it. The member is tied to the line where
they meet, and a spring of its relationship stands for the length of line it lies on, none for a beam that
only crosses it. Two lines of one member that cross, such as two line supports under a slab, are tied there
as lines meeting at their ends are.

A surface connection with a condition holds the nodes of its members that lie on it, a slab's inside its
face or a beam's along the stretch of the beam on it, in the directions that both its condition and the
relationship hold rigidly. It has no mesh of its own. Where another support holds such a node already, a
line or point support, or a second surface connection beside it, the command file leaves out the rows that
would repeat at that node, working them out on the mesh Code_Aster reads. The reactions are written as an
``IfcStructuralSurfaceReaction`` with a value at each node. The springs of a surface connection are not
written yet: a warning names the connection, and its members are held only in its rigid directions.

Each connection needs every direction of its nodes reached by a member, a restraint or a spring. For
example, at a hinge between a column and a beam, make the column's relationship to the connection rigid
and release the rotations of the beam's only. If every relationship releases a rotation, nothing holds
the connection's own rotation and Code_Aster cannot solve the model as it is. ifc2ca then restrains the
connection in those directions, which changes no result, and names each such connection and the directions
in a warning, so that the model can be corrected. A load along such a direction has no path through the
model, and the model is refused, naming the connection, the direction and the load cases.

Point loads are read on point connections, and line and planar loads over the whole of the member or
connection they act on. A load along a curve connection goes to the connection's nodes, each taking what is beside
it. A point load on a member, or a load with geometry of its own, is refused by name
before any file is written: put a point load on a point connection joined to the member, and split a
member where a load acts on part of it.

Every value is read in SI units, whatever units the file uses: in the unit its property states, if it states
one, else in the unit the project's ``IfcUnitAssignment`` gives its kind. IFC does not say what a value whose
kind has no unit there means. ifc2ca reads it as ``ifcopenshell.util.unit.get_project_si_scale`` does, in a
unit made of the file's other units: a load, a stiffness or a modulus of elasticity or shear of its force and
length units, and an area, an inertia or another section property of its length unit. In a file in millimetres
and kilonewtons, a planar load and a modulus of elasticity with no unit are read in kN/mm². Some kinds do not
follow the file's units: a rotational stiffness is read per radian, also in a file in degrees, a density in
kg/m³, or in lb/ft³ where the file's length unit is imperial, such as a foot or an inch, and a length, force,
mass, angle or pressure in SI. Where the file's unit of length, force, mass, angle or pressure is not SI, a
warning names each such kind and the unit it is read in. The mesh, the command file and Code_Aster work in SI,
and ``parse`` writes the model in SI, with the file's length unit under ``length_unit``. Messages give lengths
in the file's length unit.

A load case's ``SelfWeightCoefficients`` load every member with its own weight, along the coefficients in
global axes: a curve member by its density times g times its section's area per length, a surface member by
its density times g times its thickness per area, with g = 9.81 m/s². They are
written as the members' other distributed loads are, so that a beam carries one distributed load, which
Code_Aster requires. A material that states no ``MassDensity`` is refused when a load case includes
self-weight, naming it and its members.

Source installation
-------------------

1. :doc:`Install IfcOpenShell <ifcopenshell-python/installation>`
2. `Clone the source code <https://github.com/IfcOpenShell/IfcOpenShell/tree/v0.9.0/src/ifc2ca>`_.
3. ``pip install /path/to/IfcOpenShell/src/ifc2ca``

The last step installs Ifc2CA with numpy, jinja2, meshlane and h5py, and keeps the IfcOpenShell
installed in the first step. Ifc2CA was tested with IfcOpenShell built from the same branch and with
the 0.9.0.post1 release from PyPI. That release lacks ``ifcopenshell.util.placement.get_placement``;
where it is missing, ``ifc2ca.placement.get_placement`` reads the placement itself.

Command line
------------

Installing Ifc2CA puts an ``ifc2ca`` command on the ``PATH``; ``python -m ifc2ca`` runs the same from a
source tree.

.. code-block:: text

    $ ifc2ca -h
    usage: ifc2ca [-h] [-m MODEL] ifc {info,parse,mesh,run,results} ...

    Convert IFC structural analysis models to Code_Aster and read the results

    positional arguments:
      ifc                   The IFC file
      {info,parse,mesh,run,results}
        info                Summarise the structural analysis models
        parse               Write the model as JSON
        mesh                Write the Salome meshing script, and run it if Salome is given
        run                 Write the Code_Aster command and export files and run Code_Aster
        results             Write Code_Aster results as CSV tables or a JSON document, or into the IFC file

    options:
      -h, --help            show this help message and exit
      -m MODEL, --model MODEL
                            GlobalId of the structural analysis model, if the file has several

Each command has its own help, for example ``ifc2ca model.ifc run -h``. A full analysis
runs the commands in order:

.. code-block:: console

    $ ifc2ca model.ifc info
    $ ifc2ca model.ifc mesh --mesh-size 0.5 --salome-image
    $ ifc2ca model.ifc run --mesh Model_14_v0.5
    $ ifc2ca model.ifc results --mesh Model_14_v0.5 --fields Displacements Reactions

The JSON, the scripts, the mesh and the result files are written to a folder next to the IFC file, named after
it with an ``_ifc2ca`` suffix. The mesh command prints the mesh name that the later commands take. The last
command writes one CSV file per field into the same folder, named as the run's files are, by the mesh name, the
run label and the field: for a model with load cases only, ``Model_14_v0.5_LC_Displacements.csv`` and
``Model_14_v0.5_LC_Reactions.csv``. The run label is ``LC`` for load cases, ``COMB`` for load combinations and
``LC_COMB`` for both, as ``--target`` selects them. Each model of an IFC file has mesh names of its own, so the
files of several models keep apart in the one folder. The command file is the model's, ``Model_14_LC.comm``, and
runs on any of its meshes: what depends on the mesh, it works out on the mesh Code_Aster reads. Each mesh's
export file, ``Model_14_v0.5_LC.export``, names the command file, the mesh and the result files. The commands'
options:

``parse``
    - ``-o FILE``: the JSON file to write. Without it, the JSON is printed to standard output.

``mesh``
    - ``--mesh-size SIZE``: the target element size, in the file's length unit, which the mesh name keeps:
      ``Model_14_v500`` for 500 mm. Required.
    - ``--salome PATH``: the Salome launcher. Without it or ``--salome-image``, the meshing script is written
      but not run.
    - ``--salome-image [IMAGE]``: run Salome in a container of the image, ``docker.io/simvia/salome:9.16.0``
      where none is named.
    - ``--engine``: ``docker`` or ``podman``, to run the image with. Without it, docker, or podman where only it
      is installed.
    - ``--skip-connection-check``: mesh a model whose members do not reach their connections, reporting them
      as a warning.

``run``
    - ``--mesh NAME``: a mesh created by ``mesh``. Required.
    - ``--target``: ``Any`` (the default), ``LoadCase`` or ``LoadCombination``.
    - ``--image IMAGE``: the container image with Code_Aster, ``docker.io/simvia/code_aster:17.4.22`` by
      default. Where the image has ``/opt/activate.sh``, as Code_Aster's spack-built images do, it is sourced
      before the launcher.
    - ``--engine``: as for ``mesh``.
    - ``--launcher NAME``: the Code_Aster launcher, ``run_aster`` (the default) or ``as_run``.
    - ``--no-docker``: call the launcher from the ``PATH`` in place of a container.
    - ``--skip-connection-check``: run a model whose members do not reach their connections, reporting them
      as a warning. Code_Aster may then report the model as singular.

``results``
    - ``--mesh NAME``: the mesh the results were computed on. Required.
    - ``--target``: as for ``run``.
    - ``--fields``: any of ``InternalForces`` (the default), ``Displacements``, ``Reactions`` and, for ``csv``
      and ``json``, ``LoadConversion``, ``SolutionEquilibrium`` and ``SurfaceElements``.
    - ``--format``: ``csv`` (the default) and ``json`` write the results read from Code_Aster's result file,
      and leave the IFC file as it is. ``csv`` writes a table per field, one file each with its own columns;
      ``json`` writes one document for the run, nested by field, case and item (below). Each file written is
      printed with its number of rows. ``ifc`` writes the results into the IFC file.
    - ``-o FILE``: the file to write. Without it, ``csv`` and ``json`` are written into the ``_ifc2ca``
      folder, named as above: ``Model_14_v0.5_LC_Displacements.csv`` for a field, ``Model_14_v0.5_LC_results.json``
      for the document. ``ifc`` overwrites the input file. With several fields, ``-o results.csv`` writes
      ``results_Displacements.csv``, ``results_Reactions.csv`` and so on. ``-o -`` prints the document, or one
      ``csv`` field, to standard output, and refuses several ``csv`` fields.

The table has one row per member, load case or combination, and node of the member for displacements
(``DX`` to ``DRZ``, global axes) and internal forces (curve members ``N``, ``VY``, ``VZ``, ``MT``, ``MFY``,
``MFZ``; surface members ``NXX``, ``NYY``, ``NXY``, ``MXX``, ``MYY``, ``MXY``), with the node's position.
Reactions have one row per case and support point, ``FX`` to ``MZ`` in global axes: the forces the supports
apply to the structure, the ground restraints and the forces of the springs to the ground. A point where two
supports meet is one row naming both. Results written into an IFC file that holds results of the same kind for the
case, from an earlier run of ifc2ca, take their place; any other results of the case stay. Values are written
to CSV, JSON and IFC with nine significant digits, a change of 5e-10 of each value at most, in shorter files;
``Ifc2CA.read_results`` returns them with every digit.

The internal forces at a node of a member are the mean over the member's own elements that meet there. Between
the ends of a curve member they may jump where a point connection joins it, with a support, a load or another
member, where a curve connection crosses it, and where a curve or surface connection along it begins or ends.
The node there stands twice: first with the forces before it along the member, then with those after it.

The shear at the end of a beam under a load-transfer panel, or under a line load on a connection along it, is that
of the load spread along the beam, so that it equals the support's reaction there. Where a support or another member
lies along the beam too, what each carries of the load is not known apart, and the forces are those of loads at the
nodes: the shear at the end leaves out the load of half an element, as it does under a slab.

On a surface member they may jump across a curve connection: a line support, or another member that meets the
surface along a line. A node on such a line has a row for each side of it, one after the other: two where the line
passes through the node, three where a second line ends on it, four where two lines cross. A node where a line ends
inside the member has one row, and so has a node on a line along the member's edge where no other line meets it.
The rows are there whatever the condition of the connection. Where the line brings the member no force, they
differ only by the error of the mesh.

Point and surface connections add no rows on a surface member: over a column away from lines, and at the edge of a
surface support, the one row is the mean over all the elements at the node. The forces may jump at the edge of a
surface support, and the mean does not show it.

The rows of a node have the same ``node`` and the same place on the member, and every load case has the same
rows, whether its forces jump there or not. The IFC file holds one value at a node, as IFC allows no more: the mean
over all the member's elements there. A result file written by an earlier version of Ifc2CA does not hold the
forces these are made from: run Code_Aster again to get them.

``SurfaceElements`` gives the elements of the surface members, to draw results over them, one row per element.
``nodes`` holds the element's nodes in order around it, numbered as ``node`` is. ``rows`` says, for each of these
nodes, which of the member's rows of internal forces is the one on the element's side: 0 is the member's first row
in a load case. ``rows`` is for ``InternalForces`` alone. ``Displacements`` have one row per node: find them by
``node``. The elements are the same in every load case, so the JSON document holds them by item alone:

.. code-block:: python

    wall = data["SurfaceElements"]["1X9hJNEW16neephvIt_lyG"]
    forces = data["InternalForces"]["LC1"]["1X9hJNEW16neephvIt_lyG"]
    for row in wall["rows"][0]:  # the corners of the first element
        print(forces["x"][row], forces["y"][row], forces["z"][row], forces["MXX"][row])

Results are given in the file's units, in CSV, JSON and IFC and by ``read_results``: positions and
displacements in its length unit, rotations in its angle unit, forces in its force unit and moments in its
torque unit. A surface member's forces and moments are per length, in its ``LINEARFORCEUNIT`` and
``LINEARMOMENTUNIT``, and are written into the IFC file as ``IfcStructuralLoadLinearForce`` values. A CSV
header names each column's unit, as ``DX [mm]``. A kind of result the file assigns no unit is given in the
unit such a value is read in, and writing into the IFC file adds that unit to its ``IfcUnitAssignment``, so
that the file states the units of the results it holds.

The JSON document holds the same values, nested by field, then case, then item, after the unit of each
column under ``units``. An item is keyed by its
``GlobalId`` and holds its name under ``item`` and each column once, as the list of its values in the order of
the rows, which for a member is the order of its nodes. A check has no item: under its case are its values.
The file has no indentation; shortened, and broken into lines here:

.. code-block:: text

    {"units": {"x": "m", ..., "MYY": "N.m/m", ...},
     "InternalForces": {"LC1": {"1X9hJNEW16neephvIt_lyG": {"item": "Wall S", "node": [0, 1, ...],
        "x": [0.0, 0.0, ...], ..., "MYY": [-9.7999823, -0.555713652, ...], ...}, ...}},
     "SolutionEquilibrium": {"LC1": {"applied_FX": 0.0, ..., "relative_force": 1.37273083e-13, ...}}}

so that, in Python:

.. code-block:: python

    data = json.load(open("Model_14_v0.5_LC_results.json"))
    wall = data["InternalForces"]["LC1"]["1X9hJNEW16neephvIt_lyG"]
    wall["MYY"][i]  # MYY at the wall's node wall["node"][i], at (wall["x"][i], wall["y"][i], wall["z"][i])
    data["SolutionEquilibrium"]["LC1"]["relative_force"]
    data["units"]["MYY"]  # "N.m/m"

A point where two supports meet is keyed by both ``GlobalId`` values, as its row names them. Rows the document
cannot keep apart are refused, for example an item without a ``GlobalId`` or two names under one.
``ifc2ca.results.nested_rows`` builds the document from the rows of ``read_results``.

Two checks tell whether a run can be trusted. After every run, ``run`` prints one line per check and case on
standard error, as a warning naming the case when a difference is above a millionth of the load; the results
are kept either way. As a library, ``run_code_aster`` logs the same lines through Python's ``logging``, at
``INFO`` and ``WARNING``. Both checks give forces and moments about the global origin, in global axes.

- **Load conversion**: the load totals the IFC model states against the loads Code_Aster received, for example
  ``Load conversion LC1: IFC (0, 0, -240000), received (0, 0, -240000), difference 0 of the load (moments
  0)``. The IFC totals are read from the IFC apart from the conversion: point loads at their points, line loads
  as intensity times the member's length, or its length projected along the load for ``PROJECTED_LENGTH``,
  planar loads as intensity times the surface's area, or its projected area, local loads turned to global axes,
  self-weight as each member's weight at its middle or centroid, load groups and cases by their coefficients and
  combinations by their factors. It catches a load lost, added or
  scaled between the IFC and Code_Aster. The moment that load-transfer panels are known to lose (above) is in the
  difference the row gives, and not in the share of the load. It cannot see a load the IFC model itself states wrongly, nor an action
  on an item outside the model or in no load group or load case, which neither side counts. ``--fields LoadConversion``
  gives the same per case as a row.
- **Solution equilibrium**: the support reactions against the loads Code_Aster received, for example
  ``Solution equilibrium LC1: applied (0, 0, -240000), reactions (0, 0, 240000), residual 1.4e-13 of the load
  (moments 6.3e-14)``. It catches a restraint or spring that no support holds, and a solve out of equilibrium.
  It cannot see a load lost in the conversion, which is missing from both of its sides: the load conversion
  check does. ``--fields SolutionEquilibrium`` gives the same per case as a row.

Library
-------

.. code-block:: python

    from ifc2ca import Ifc2CA

    ifc2ca = Ifc2CA("/path/to/model.ifc")
    model = ifc2ca.get_models()[0]
    data = ifc2ca.parse_model(model)

    ifc2ca.set_salome_image()  # or set_salome_path("/path/to/salome") for an installed Salome
    ifc2ca.container_engine = "podman"  # optional: found on the PATH where None
    mesh = ifc2ca.create_mesh(model, {"mesh_size": 0.5})
    ifc2ca.run_code_aster(mesh, "Any")
    rows = ifc2ca.read_results(mesh, "Any", ["Displacements", "Reactions", "LoadConversion", "SolutionEquilibrium"])

    # Optionally, the results written into the IFC model, and read back from it.
    ifc2ca.write_results_to_ifc(mesh, "Any", ["InternalForces", "Displacements", "Reactions"])
    ifc2ca.save()
    results = ifc2ca.parse_model_results(model, result_type="INTERNAL_FORCE")

``Ifc2CA`` also accepts an open file, ``Ifc2CA(ifc_file=ifcopenshell.open(path))``.

.. seealso::

   For more information on how to use Ifc2CA as a library, check out the :doc:`API
   reference <autoapi/ifc2ca/index>`.

Analysis models
---------------

Example analysis models with their input and output files are in the `analysis-models
<https://github.com/IfcOpenShell/analysis-models>`_ repository.
