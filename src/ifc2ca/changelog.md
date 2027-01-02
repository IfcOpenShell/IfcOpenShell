# A change log of the ifc2ca files

## 02/01/27

- A `ShearModulus` stated beside a `PoissonRatio` is taken, where it was left out and the members twisted and sheared by E / 2(1 + ν): a timber beam or plate was several times too stiff in it. A material that states a `ShearModulus` alone, from which no `PoissonRatio` up to 0.5 comes, as timber's, gets a ratio of 0, where Code_Aster refused the one worked out
- A negative stiffness at a point or along a line is applied as it stands, as IFC4 allows, where its direction was left free without a word. A warning names it, as IFC2X3 wrote -1 for a rigid direction, which IFC4 states as true
- A surface member joined to a point connection with an eccentricity is joined at the point its `PointOnRelatingElement` gives in the axes of the member's surface, and one off the surface is named. The point was taken along the surface's first edge, so that a slab whose far corner rests on a post was held at the corner before it
- The openings in the face of a surface member or a surface connection are read. Only the first bound of the face was, so that a wall with a window was run whole, with the weight and the load of the window, or as the window alone where the file lists that bound first
- A curve connection along a side of a sloped surface lies on it, also where the rounding of the file leaves the surface's corners a little off one plane. `mesh` stopped there, naming the connection as off its member
- A surface member with the `ObjectType` `LOAD_TRANSFER`, such as cladding or a deck that is not modelled, passes its loads and its weight on to the curve connections it bears on, where it was refused. Each part of its load is shared by the lever rule between the nearest bearing edge and the one opposite, as agreed on https://github.com/IfcOpenShell/analysis-models/issues/9. It is not meshed and adds no stiffness. Point and line loads on connections joined to such members alone are passed on as well
- A line load on a curve connection is applied to the connection's nodes. A connection's line has no element to load, so that Code_Aster stopped on it in a model without beams (`CALCUL_38`), and left the load out in a model with any, which the load conversion check alone reported
- The shear at the end of a beam that carries such a load alone is the support's reaction: the load of half an element goes straight into the support's node, and is given back to the element
- The plane of a surface member far from the origin, as in map coordinates, is found without the error of rounding
- The springs of a member's relationship to a point connection, such as a beam's semi-rigid end, are written to the command file. They were left out without a word, and the member was released there as at a hinge. A mesh made before can be run again, and is to be made again where Code_Aster refuses the spring (`MODELISA_90`), as it does where the member's node is a rounding error away from the connection's
- The axes of a relationship's condition that its `ConditionCoordinateSystem` states are read along the member's own axes, as IFC gives them. The two turns were taken in the wrong order, so that a release, a restraint or a spring of such a relationship could act along another axis
- The reactions of a support joined to its members by springs are read: the force of those springs was taken out of the reaction, which was given as about zero, and the solution equilibrium check reported the load as unbalanced. Results of an earlier run can be read again without running Code_Aster
- `results --format ifc` writes into a file that already holds results for a case, where it stopped with an `AttributeError`. The results ifc2ca wrote before of the same kind and case are replaced, and any other results of the case stay

## 31/12/26

- A warning names the curve members whose `PredefinedType` carries less than the beam they are run as, such as a `TENSION_MEMBER` or a `PIN_JOINED_MEMBER`, and says when the results hold all the same. They were run without a word

## 30/12/26

- A value whose kind the file assigns no unit is read as `ifcopenshell.util.unit.get_project_si_scale` reads it. A modulus of elasticity or shear is now in force per length squared, where it was in the pressure unit: in a file in millimetres and newtons 210000 is steel, and a modulus typed in pascals needs its unit assigned. An inertia, a section modulus and a warping constant are now in powers of the length unit, where they were in SI. A density is now in lb/ft3 in a file whose length unit is imperial, so that steel at 490 is read as 7849 kg/m3, where it was 490 kg/m3; in any other file it is still in kg/m3. A rotational stiffness is still read per radian, and a file that assigns these units is read as before

## 24/12/26

- The internal forces at a node are the mean over the member's own elements that meet there. On a member held by springs along a line their values change: the mean Code_Aster gives took in the force of the spring at the node, so that a moment of 3.93 was given as 2.62
- Between the ends of a curve member, a node has two rows of internal forces in CSV and JSON, before it along the member and after it, in every load case, where a point connection joins the member, with a support, a load or another member, where a line crosses it, and where a line or surface connection along it begins or ends. One mean hid the jump there: over a support with a moment on one side alone it was half that moment. The IFC file keeps one value at such a node, the mean
- A node of a surface member on a curve connection, such as a line support or a wall under a slab, has a row of internal forces in CSV and JSON for each side of the line. One mean hid the jump there: 45 kN.m/m on one side of a clamped line and 20 on the other were given as 32.5. The IFC file keeps one value at such a node, the mean over all the elements there
- `results --fields SurfaceElements`, for CSV and JSON, gives the nodes of each element of the surface members, and the row of internal forces on the element's side of each node, to draw results over them
- The command file asks for the forces of the members' elements (`EFGE_ELNO`) in place of Code_Aster's means at the nodes (`EFGE_NOEU`). A result file written before has none, and `results` asks to run Code_Aster again for the internal forces
- `results` for CSV and JSON ends with the message alone where the result file is missing, where it printed a traceback
- Results are written faster: the factor of each unit is found once, where it was found for every value

## 17/12/26

- A member's node on a curve connection with springs is moved onto the connection's node where the two lie a rounding error apart, as at 0.43 m along a beam meshed in segments of 0.43 m. The line and the member are meshed apart, and Code_Aster refused the spring between two such nodes as a segment of non-zero length (`MODELISA_90`), so two 2.15 m beams on a sprung line did not run at a mesh size of 0.5 m

## 16/12/26

- A failed `ExportMED` in the Salome script raises with its cause, where it printed a line and went on
- A test checks that the mesh file is MED 4.0, which Code_Aster 17.4 reads
- Remove `_deprecated`, the scripts of the first version
- Refuse, before any file is written and naming them, the members without what the analysis needs: a material with a `YoungModulus` for every member, an `IfcMaterialProfileSet` with a material and a profile whose section ifc2ca can write for a curve member, and a material and a `Thickness` above zero for a surface member. They stopped with an `AttributeError`, or failed in Code_Aster. A `LOAD_TRANSFER` member is refused, naming it, as it passes its loads on without stiffness of its own, which ifc2ca does not do yet
- A profile's section takes the values its `Pset_ProfileMechanical` states, and those it leaves out from an I-shape's dimensions, with a warning naming them. A value missing without a formula for the shape is refused. A pset that left out the `TorsionalConstantX` wrote three section values, which Code_Aster refused, and a solid or hollow rectangle with a pset of other properties is now given by its dimensions
- A material without a `MassDensity` is refused when a load case includes self-weight, naming it and its members. Without self-weight its `RHO` is written as 0.0, where it was left empty and the command file did not parse
- A value a relation's condition leaves unset is rigid, as a relation that states no condition is, where it was free. A connection's own condition stays free where it leaves a value unset
- Directions of connection nodes that no member, restraint or spring reaches, such as the rotations of a hinge that every relationship releases, are restrained on the connection, which changes no result, with a warning naming the connections and the directions and asking for the model to restrain them. A load along such a direction has no path through the model, so the model is refused, naming the connection, the direction and the load cases. The model was refused, and run with Code_Aster stopping on the singular matrix under `--skip-connection-check`, which now concerns the relationships that do not reach their connections alone
- Salome joins the members and connections that the connection check takes as meeting: each partition merges shapes closer than the model's tolerance. With its own tolerance, 1e-7 in the model's unit, a member drawn 2 micrometres past its connection got an element that short, on which Code_Aster stopped with a zero pivot (`FACTOR_11`), and a connection drawn a hair beside a member, or a support a hair off a slab, was left unjoined to it
- Points are given to Code_Aster as (x, y) only when every node of the mesh lies at one z, exactly, as Code_Aster then takes the mesh as plane; the command file looks at the nodes of the mesh it reads. A support a hair off a slab's plane stopped the run (`MODELISA9_23`)
- A surface connection with a condition holds its members' nodes on it, in the directions both its condition and the relationship hold rigidly, where it wrote no row. It is not meshed itself. The command file works out, on the mesh Code_Aster reads, the nodes that another support holds already and leaves the repeated rows out there (`runtime.py`, whose source the command file carries). The reactions are written as an `IfcStructuralSurfaceReaction`, one value at each node. Its springs are not written yet, with a warning naming the connection
- A curve member on a surface connection is held along its stretch on the surface, where the Salome script stopped
- A curve connection is also split where the border of a surface connection of one of its members meets it, so that its nodes and the member's pair up
- A member that meets only part of a curve connection's line, as a beam crossing a line support that a slab or another beam lies along, or one of two beams end to end along it, is tied to the line where they meet. The member's group took in the whole line, nodes without its rotations included, and Code_Aster stopped (`CHARGES2_31`). The line is split where the member's line or a surface's border crosses it, and a spring of such a relationship stands for the length of line the member lies on: none for a beam that only crosses it
- Two curve connections of one member that cross inside both lines, as two line supports crossing under a slab, are split where they cross and tied there once, as where connections end. The member's node there was tied to both restrained lines, a relation too many, and Code_Aster stopped on a singular matrix (`FACTOR_11`)
- Every value is read in SI units, in the unit its property states, else the unit the project assigns its kind (`units.py`). A kind with no unit there is read as ifc_structural_mechanics reads it, in units made of the file's length, force and pressure units (`units.MADE_OF`), and a density, an inertia or a pressure in SI. Values went to Code_Aster as the file states them, so that a file whose units are not one consistent set was misread: in millimetres with planar loads in kN/m2, 2 kN/m2 loaded 2 per square millimetre, and the load conversion check passed as it read the load the same way. The weight of a member is its density times g = 9.81 m/s2 times its area or thickness, in SI, where g was taken as the weight of the file's mass unit in its force unit. A file that assigns no unit to a kind of value it uses, while its length, force, mass, angle or pressure unit is not SI, gets a warning naming those kinds and the unit each is read in
- `--mesh-size` is in the file's length unit, and goes to Salome in metres
- Results are given in the file's units, in CSV, JSON and IFC and by `read_results`. A CSV header names each column's unit, as `DX [mm]`, and the JSON document holds them under `units`. A kind of result the file assigns no unit is written in the unit such a value is read in, and writing into the IFC file adds that unit to its `IfcUnitAssignment`
- A surface member's internal forces are written into the IFC file as `IfcStructuralLoadLinearForce`, forces and moments per length, where they were written as `IfcStructuralLoadSingleForce`, a force and a moment
- Messages give lengths in the file's length unit, with its symbol
- One command file serves every mesh of a model, `Model_<id>_<label>.comm`, and each mesh's export file names it with its own mesh and result files. The command file was written for one mesh, which it read for the length each node of a curve connection with springs stands for and for the ties to leave out at nodes other ties hold, and had to be written again after meshing again. It works these out on the mesh Code_Aster reads (`runtime.py`) and makes the groups they need in one `DEFI_GROUP` call, as each call that adds groups takes seconds on a mesh with thousands of groups, picking the cells and nodes by their positions in the groups Salome writes (`NUME_INIT`, `NUME_FIN`) rather than searching the whole mesh around a point for each; `create_comm` reads no mesh
- `mesh` checks that each member reaches the connections it is related to before it writes any file, as `run` does, and refuses the model naming them, with `--skip-connection-check` (`create_mesh(check_connections=False)`) to mesh it as it is. Salome stopped on such a model, unable to find the connection on the member (`GetInPlace`), before the check named it
- Refuse, before any file is written and naming them, the curve and surface connections that lie partly off the members related to them, as a line support running past its slab's corners or past the end of its beam, one that a beam only crosses, or a surface support larger than its slab. The part off the members holds nothing, and such a line stopped Code_Aster (`CHARGES2_31`). A surface support related to a beam holds the beam's line, and may be wider. `--skip-connection-check` reports them as a warning
- The code is split into modules and functions of a size one can read: the structural items (`structural_items.py`), the member data (`member_data.py`), the loads (`loads.py`), the results read back from an IFC file (`ifc_results.py`) and the container runs (`containers.py`) leave `ifc2ca.py`, the geometry leaves `connectivity.py` (`geometry.py`), and the Salome script, the command file writer, the command line and the writing of results into IFC are split by step. The command file marks where its copy of `runtime.py` starts and ends, and lists the surface supports one per line. Results are unchanged. `Ifc2CA.toJSON`, which failed when called, is removed, and the warnings on loads are logged under `ifc2ca.loads`

## 14/12/26

- Read actions grouped directly in a load case, as IFC allows a `LOAD_CASE` to group actions as well as load groups: they load that case, and the load conversion check counts them, where they were skipped as in no load group. An action that applies an `IfcStructuralLoadConfiguration` is skipped with a warning, as ifc2ca does not read it yet
- Read a plain `IfcStructuralLoadGroup` whose `PredefinedType` is `LOAD_CASE` as a load case, as IFC allows and RFEM writes, where only an `IfcStructuralLoadCase` was read
- Refuse a model whose structural items are not all placed at the analysis model's `SharedPlacement`, or at the identity when it has none, naming them: IFC asks every item of a model to use it, and ifc2ca reads the items' topology in that one frame
- Refuse a relationship that joins a member to a connection its topology does not reach, naming the member, the connection and their distance, with the free connections (`--skip-connection-check` makes both warnings). An `IfcRelConnectsWithEccentricity` states such an offset and is not checked. This replaces the distances the Salome script printed after meshing
- Install an `ifc2ca` command, the same as `python -m ifc2ca`

## 13/12/26

- Run the containers with podman: `--engine docker|podman` (`Ifc2CA.container_engine`) chooses, and podman is taken where docker is not installed; docker stays the default. Under podman the run folder is relabelled for SELinux (`:Z`) and the container runs as its root (`--user 0:0`), which rootless podman maps to the user, who then owns the files it writes
- Mesh in a container: `mesh --salome-image [IMAGE]` (`Ifc2CA.set_salome_image`) runs the Salome script in `docker.io/simvia/salome:9.16.0` or the image named, with the run folder mounted as for Code_Aster. A failed run, or one that writes no mesh, is raised
- An installed Salome (`mesh --salome PATH`) is checked as the container is: a failed run, or one that writes no mesh, is raised
- The default Code_Aster image is named in full, `docker.io/simvia/code_aster:17.4.22`, as podman refuses a short name it cannot resolve without asking

## 10/12/26

- A surface connection with a condition no longer fails for want of rotations: a face condition has none, and they are free

## 09/12/26

- Read conditions that leave some stiffness values unset; an unset value is free
- Write the ties of connections in few occurrences: the rows of one equation, such as the members' x tied to the connection's, share one `LIAISON_GROUP` occurrence when their connections lie further apart than the model's tolerance, and Code_Aster pairs their nodes by position. A row of an eccentric relation keeps an occurrence of its own. The ties of point connections are written the same way, in place of one `LIAISON_DDL` occurrence each. A tower of 640 curve and 664 surface members ties 41,914 rows in 839 occurrences, in place of 41,914: its command file is 3.7 MB in place of 15.2 MB, and Code_Aster reads its ties in 172 s in place of 573 s, with the same results (displacements within 3e-7 mm)
- Write each tie without its terms of coefficient exactly zero, `DDL_1 = ('DY',)` in place of three degrees of freedom with the coefficients (0.0, 1.0, 0.0), and with its first coefficient positive, the equation negated exactly where need be

## 08/12/26

- Fix relations along other axes that together repeat others, such as a support restraining x and y and a second support at the same point restraining along 45 degrees, both tied whole to one beam: their rows were all written and Code_Aster refused them as redundant. Where the axes of a connection's partial relations are not at right angles to each other, a row is left out when it depends on the rows kept before it, found by its rank; where they are, rows are checked axis by axis as before, and the command files are the same
- Read a model and write its command file in time that grows with its size, not with its square: a connection is found by its id, and the points where connections end are tested against every connection at once. A tower (640 curve and 664 surface members, 3,679 connections) takes 19 s in place of about 340 s; the files written are the same
- Mesh a model with many connections quickly: the Salome script makes the 0D elements of every connection node in one operation, then each connection's group of them, in place of one operation per connection whose cost grew with the mesh (86 ms each on a mesh of 74,000 nodes, now 0.2 ms); the results are the same

## 06/12/26

- The rigid arms of eccentric connections carry no mass: they take a material of their own, `mat_arm`, with unit stiffness (E = 1, NU = 0) and no density, in place of the first member material's; the solid links (`LIAISON_SOLIDE`) hold them rigid. The self-weight is written on the members alone, so no static result changes

## 29/11/26

- Read the self-weight a load case states, its `SelfWeightCoefficients`: every member carries its own weight along them, a curve member per length (density, g and its section's area) and a surface member per area (density, g and its thickness), with g = 9.81 m/s2 taken as the weight of the model's mass unit in its force unit, written as the members' other distributed loads; Code_Aster refuses gravity (`PESANTEUR`) beside another distributed load on a beam. The load conversion check counts the weight in the IFC's totals. A member whose material states no `MassDensity` is refused by name

- Fix curve connections whose line has a point of a related member inside it, such as another connection ending on a joint between two slabs, which Code_Aster refused because the joint's nodes and the member's edge nodes did not pair up: the line and the edges of every member it relates are now split at those points before meshing, so they are meshed with the same nodes
- Fix a curve connection meshed as one segment between two points where connections end, such as a short joint or any joint at a mesh size longer than it, which Code_Aster refused as a tie of no node: a tie row left out at points that hold all the line's nodes is not written, as the ties written at those points hold them
- Fix connections that end inside a curve connection's line, such as a wall meeting another in a T, whose ties there were not checked and could be redundant: the line, and the edges of the members it relates, are split at every point where another connection ends inside it, and the relations there are written once, as where connections end
- Fix curve connections that overlap along a stretch and tie their members in a loop there, such as two walls tied to each other and each to the same slab, which Code_Aster refused as redundant: the Salome script groups the nodes inside each stretch where lines overlap, and a relation that repeats others along the stretch is left out on them

## 24/11/26

- Read results straight from Code_Aster's result file, without writing IFC: `Ifc2CA.read_results` and `results --format csv|json`, one row per member, case and node, and per case and support point for reactions. CSV is written one file per field, each with its own columns, into the model's `_ifc2ca` folder and named as the run's files are, `<mesh>_<LC|COMB|LC_COMB>_<field>.csv`, so that the files of several models of one IFC file keep apart; `-o` names them otherwise, and `-o -` prints one field to standard output. JSON is one document per run beside them, `<mesh>_<LC|COMB|LC_COMB>_results.json`, nested by field, case and item keyed by its GlobalId, each column's values listed once in node order. Behaviour change: `results` writes CSV by default; `--format ifc` writes the results into the IFC file
- Support reactions: Code_Aster computes the nodal forces and reactions (`FORC_NODA`, `REAC_NODA`) and writes them to the result file; ifc2ca reads them per support point, ground springs and the rigid links of eccentric members at a support included, and writes them to IFC as `IfcStructuralPointReaction` and `IfcStructuralCurveReaction` in a result group typed `SUPPORT_REACTION`
- Report two checks of each case after every run, with a warning above a millionth of the load: the load conversion (the IFC model's own load totals against the loads Code_Aster received) and the solution equilibrium (the support reactions against those loads). The command line prints them on standard error; `read_results` and `results --fields` give them as rows, `LoadConversion` and `SolutionEquilibrium`
- Fix line loads given per projected length, which were scaled by one less the cosine of the angle between the load and the member in place of its sine: at 45 degrees 0.29 of the load in place of 0.71. A load along its member is zero
- Results are no longer rounded to four decimals, which cut displacements to 0.1 mm, and neither are the projection coefficients of loads given by projected length or the factors of load combinations, which changed the loads by up to 1e-4
- The axes of members and connections are no longer rounded to six decimals, nor a Poisson's ratio derived from the shear modulus to three
- Results are written to IFC, CSV and JSON with nine significant digits, which makes them 7 to 21 % shorter on the test models and changes each value by 5e-10 of itself at most; `Ifc2CA.read_results` returns every digit
- The origins of members and connections and the points of eccentric connections are no longer rounded to six significant digits, which in a model at large coordinates moved them by up to 5e-6 of the coordinate: 0.12 at 500000.12
- Combined loads are no longer rounded to six significant digits, which moved a combination by up to 5e-6 of the load: each is the float nearest to its exact decimal sum
- Refuse a point load on a member, which was written as a load per length of the member, and a load with geometry of its own, which was applied over its whole item, naming the action and the item. `parse` and `mesh` stop with the message, as `run` does
- Fix the results of surface members meshed with quadrangles only, which failed to be read
- Run Code_Aster by default in `simvia/code_aster:17.4.22` with its `run_aster` launcher, in place of `aethereng/ifc2ca` and `as_run`. In the container, `/opt/activate.sh` is sourced before the launcher where the image has it, as images built with Code_Aster's spack recipe need
- Run with IfcOpenShell releases that lack `ifcopenshell.util.placement.get_placement`, such as 0.9.0.post1: ifc2ca reads placements through `ifc2ca.placement.get_placement`, which calls IfcOpenShell's function where it exists and reads the placement itself otherwise

## 19/11/26

- Fix a model with a single load case or a single load combination, which Code_Aster refused: its single instant is listed by value and its loads are constants. Models with several instants are written as before
- Fix connections that meet at a point, such as three joints at a corner of a box or two supports and a joint at its base, which Code_Aster refused as redundant relations: where connections end, a tie or a restraint is written only when it adds a relation, as a spanning tree over the nodes there and the ground
- Refuse a model whose connections leave directions of their nodes that no relation, restraint or spring reaches, such as a pinned joint between shells with both relationships released or a point connection hinged to all its members, a zero pivot to Code_Aster: ifc2ca names each connection and the directions; make one relationship rigid in those directions or give them a spring. `run --skip-connection-check` (`run_code_aster(check_connections=False)`) writes and runs such a model as it is, with a warning
- Write the springs of curve connections to members, which were computed and left out: the Salome script joins each connection node to the member node at the same place with a zero-length segment, a discrete element in the axes of the relationship
- Fix the springs of curve connections, to the ground or to members, which took the stiffness by length as the stiffness of each node: each node takes it times its tributary length, read from the mesh
- Fix the results of a single load case or combination, which could not be written to IFC: a result field of one instant is read by its name alone, as meshlane gives it
- Fix a model lying at one z, such as a slab, which Code_Aster refused when ifc2ca selected nodes around a point: the points of such a model are written in the plane
- Add tests that mesh models with Salome and analyse them with Code_Aster, marked `codeaster`: a box of shells with pinned, fixed and sprung joints and supports, a simply supported plate, two panels at a right angle, walls on springs and a frame with one load case
- `CommandFileConstructor.create_comm` takes the mesh file (`mesh_path`), and `CommandFileConstructor.prepare` plans the relations without writing. Behaviour change: for a model whose curve connections carry springs, `create_comm` without `mesh_path` now raises `ValueError`, where it wrote the stiffness by length at every node; a curve connection meshed with quadratic segments is refused by name

## 08/11/26

- Breaking: elements are members in the API and the JSON (`get_members`, `parse_member`, `data["members"]`, `relating_member`, `related_members`), items where members and connections are handled together (`parse_item_loads`), and `model_id` is `structural_model_id`
- Package in `src/ifc2ca/ifc2ca` with a `pyproject.toml`; templates renamed to `.jinja`
- Add a command line interface: `python -m ifc2ca`
- Accept an open IFC file (`Ifc2CA(ifc_file=...)`), `get_model` by GlobalId and `set_salome_path`
- Export each entity's full attributes, all pset properties, a material set table and the products assigned to members
- Read structural results from IFC (`parse_model_results`, `get_mesh_results`) and write them per load case and combination, in result groups typed as internal force or displacement
- Run Code_Aster without Docker or in a given Docker image; one export file per run
- Fix point loads, which failed on unset projection coefficients
- Read topology outside a `GRAPH_VIEW` subcontext, as older exports write it
- Read mapped `Vertex` and `Edge` topology, with the mapping applied
- Skip, with a warning, actions that are in no load group
- Solve the static analysis with `MULT_FRONT`
- Log warnings, and raise `Ifc2CAError` for unsupported representations

## 18/01/24

- The pipeline from an IFC structural analysis model to Code_Aster and back: the model read into JSON, a Salome script that builds the geometry and the mesh, the Code_Aster command and export files written from templates, and the internal forces and displacements written back into the IFC model as structural results
- The scripts of the first version, the bonded case included, move to `_deprecated`

## 01/03/21

- Add salome and code_aster script files for a "bonded" case, meaning all connections between elements are considered fixed. This allows to consider exported ifc files from commercial software that do not include connections between surface elements (see building_02 example)

## 14/10/20

- Add curve connections between elements and as supports according to the defined orientation - stiffness is not yet considered

## 17/08/20

- Add rigid links for point connection to elements

## 14/07/20

- Add internal springs for point connection to elements according to the defined orientation
- Add external springs for point connections according to the defined orientation

## 27/05/20

- Add orientation for point, curve and surface geometries
- Calculate final geometry and orientation based on object placement transformation
- Add warnings in the json file to show any corrections considered while parsing the ifc file from ETABS with a model with rigid links
- Reduce file size by adding material and profile db in the json file and referencing them in the element objects
- Implement internal releases for curve-to-point connections with any arbitrary orientation

## 22/03/20

- Calculation of section properties for I symmetric profile if not provided (assuming fillet radius is zero)
- Added geometry of planar structural surface members
- Refactored the ifc2ca.py script
- Added support for rigid links
- Added advanced meshing script to correctly simulate connections and independent meshing of structural elements (no common nodes)

##### 26/02/20

- Changed section to profile and added I profile
- Modified material and profile schema with mechanical and common properties
- Added geometry identification for point connection from representation
- Added connections along with supports based on the number of elements a connection is applied to

##### 09/02/20

- First implementation for straight structural curve elements and point connections
