Ifc2CA
======

Ifc2CA converts IFC structural analysis models to FEM structural analytical models to be used in
Code_Aster, and writes the results of the analysis back into the IFC model.

It reads an ``IfcStructuralAnalysisModel``: its curve and surface members, their materials and
profiles, the point, curve and surface connections with their boundary conditions, and the actions
grouped in load groups, load cases and load combinations. From these it writes:

- a JSON description of the analytical model;
- a Salome script that builds the geometry and the mesh;
- the Code_Aster command (``.comm``) and export files.

After Code_Aster has run, internal forces and displacements are written into the IFC model: one
``IfcStructuralResultGroup`` per load case or load combination, holding one group per result type,
holding ``IfcStructuralCurveReaction`` and ``IfcStructuralSurfaceReaction`` entities.

Requirements
------------

- IfcOpenShell-Python, numpy, jinja2, meshlane and h5py (meshlane reads Code_Aster's MED result files).
- `Salome <https://www.salome-platform.org>`_, to run the meshing script.
- `Code_Aster <https://code-aster.org>`_, run directly or in a Docker image, with its ``run_aster`` or ``as_run``
  launcher. The default image is ``simvia/code_aster:17.4.22``, which ``docker`` pulls on its first run.

Each structural item needs a topology representation (``Vertex``, ``Edge`` or ``Face``), preferably
in the ``Reference`` subcontext with the ``GRAPH_VIEW`` target view. Models that keep it in the top
level ``Model`` context are read as well.

Each connection needs every direction of its nodes reached by a member, a restraint or a spring. For
example, at a hinge between a column and a beam, make the column's relationship to the connection rigid
and release the rotations of the beam's only. If every relationship releases a rotation, nothing holds
the connection's own rotation and Code_Aster cannot solve the model. ``run`` then stops before writing
the command file and names each such connection and its free directions.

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

.. code-block:: text

    $ python -m ifc2ca -h
    usage: ifc2ca [-h] [-m MODEL] ifc {info,parse,mesh,run,results} ...

    Convert IFC structural analysis models to Code_Aster and read results back

    positional arguments:
      ifc                   The IFC file
      {info,parse,mesh,run,results}
        info                Summarise the structural analysis models
        parse               Write the model as JSON
        mesh                Write the Salome meshing script, and run it if Salome is given
        run                 Write the Code_Aster command and export files and run Code_Aster
        results             Write Code_Aster results back into the IFC file

    options:
      -h, --help            show this help message and exit
      -m MODEL, --model MODEL
                            GlobalId of the structural analysis model, if the file has several

Each command has its own help, for example ``python -m ifc2ca model.ifc run -h``. A full analysis
runs the commands in order:

.. code-block:: console

    $ python -m ifc2ca model.ifc info
    $ python -m ifc2ca model.ifc mesh --mesh-size 0.5 --salome /path/to/salome
    $ python -m ifc2ca model.ifc run --mesh Model_14_v0.5
    $ python -m ifc2ca model.ifc results --mesh Model_14_v0.5 --fields InternalForces Displacements

The JSON, the scripts, the mesh and the result files are written to a folder next to the IFC file,
named after it with an ``_ifc2ca`` suffix. The mesh command prints the mesh name that the later
commands take. Their options:

``mesh``
    - ``--mesh-size SIZE``: the target element size, in model length units. Required.
    - ``--salome PATH``: the Salome launcher. Without it, the meshing script is written but not run.

``run``
    - ``--mesh NAME``: a mesh created by ``mesh``. Required.
    - ``--target``: ``Any`` (the default), ``LoadCase`` or ``LoadCombination``.
    - ``--image IMAGE``: the Docker image with Code_Aster, ``simvia/code_aster:17.4.22`` by default. Where the
      image has ``/opt/activate.sh``, as Code_Aster's spack-built images do, it is sourced before the launcher.
    - ``--launcher NAME``: the Code_Aster launcher, ``run_aster`` (the default) or ``as_run``.
    - ``--no-docker``: call the launcher from the ``PATH`` in place of Docker.
    - ``--skip-connection-check``: run a model whose connections leave directions free, reporting them as a
      warning. Code_Aster then reports the model as singular.

``results``
    - ``--mesh NAME``: the mesh the results were computed on. Required.
    - ``--target``: as for ``run``.
    - ``--fields``: ``InternalForces`` (the default), ``Displacements``, or both.
    - ``-o FILE``: the IFC file to write. Without it, the input file is overwritten.

Library
-------

.. code-block:: python

    from ifc2ca import Ifc2CA

    ifc2ca = Ifc2CA("/path/to/model.ifc")
    model = ifc2ca.get_models()[0]
    data = ifc2ca.parse_model(model)

    ifc2ca.set_salome_path("/path/to/salome")
    mesh = ifc2ca.create_mesh(model, {"mesh_size": 0.5})
    ifc2ca.run_code_aster(mesh, "Any")
    ifc2ca.write_results_to_ifc(mesh, "Any", ["InternalForces", "Displacements"])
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
