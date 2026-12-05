# Ifc2CA

Ifc2CA converts IFC structural analysis models to FEM analytical models for
[Code_Aster](https://code-aster.org), runs the analysis, and reads its results.

It reads an `IfcStructuralAnalysisModel` (members, connections, boundary conditions, loads, load cases
and load combinations, materials and profiles) and writes a JSON description of it, a
[Salome](https://www.salome-platform.org) meshing script, and the Code_Aster
command and export files. After each run it checks the load conversion and the solution equilibrium,
and reads displacements, internal forces and support reactions as CSV tables or a JSON document. The results
can also be written into the IFC model, as result groups per load case and load combination.

```
python -m ifc2ca model.ifc info
python -m ifc2ca model.ifc mesh --mesh-size 0.5 --salome /path/to/salome
python -m ifc2ca model.ifc run --mesh Model_14_v0.5
python -m ifc2ca model.ifc results --mesh Model_14_v0.5 --fields Displacements Reactions
```

The last command writes one table per field beside the run's files, named as they are, for example
`Model_14_v0.5_LC_Displacements.csv` and `Model_14_v0.5_LC_Reactions.csv`.

Installation and usage, as a command line tool and as a library, are described in the
[documentation](https://docs.ifcopenshell.org/ifc2ca.html).

## Analysis Models

Example analysis models with their input and output files are in the
[analysis-models](https://github.com/IfcOpenShell/analysis-models) repository.

## Changes

See the [change log](changelog.md).
