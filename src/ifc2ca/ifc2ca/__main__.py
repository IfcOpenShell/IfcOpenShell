# Ifc2CA - IFC Code_Aster utility
# Copyright (C) 2026 Ioannis P. Christovasilis <ipc@aethereng.com>
#
# This file is part of Ifc2CA.
#
# Ifc2CA is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Ifc2CA is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with Ifc2CA.  If not, see <http://www.gnu.org/licenses/>.

# This file was generated with the assistance of an AI coding tool.

from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import sys
from pathlib import Path

from .ca2ifc import written
from .containers import CONTAINER_ENGINES, DEFAULT_IMAGE, DEFAULT_SALOME_IMAGE
from .ifc2ca import Ifc2CA, Ifc2CAError, IFC2JSONEncoder
from .results import FIELDS, nested_rows
from .units import Units

TARGETS = ["Any", "LoadCase", "LoadCombination"]


class _Encoder(IFC2JSONEncoder):
    def default(self, o):
        if isinstance(o, os.PathLike):
            return os.fspath(o)
        return super().default(o)


def _model(project: Ifc2CA, global_id: str | None):
    models = project.get_models()
    if global_id is not None:
        matches = [m for m in models if m.GlobalId == global_id]
        if not matches:
            raise SystemExit(f"No structural analysis model with GlobalId {global_id}")
        return matches[0]
    if len(models) != 1:
        ids = ", ".join(m.GlobalId for m in models) or "none"
        raise SystemExit(f"Choose a model with --model; the file has {len(models)}: {ids}")
    return models[0]


def _mesh(project: Ifc2CA, model, name: str):
    mesh = next((m for m in project.get_meshes(model) if m["name"] == name), None)
    if mesh is None:
        names = ", ".join(m["name"] for m in project.get_meshes(model)) or "none"
        raise SystemExit(f"No mesh named {name} in {project.folder_path}; found: {names}")
    return mesh


def _write(data, output: str | None):
    text = json.dumps(data, indent=4, cls=_Encoder)
    if output:
        with open(output, "w") as f:
            f.write(text)
    else:
        print(text)


def _field_files(fields: list[str], output: str) -> dict[str, Path]:
    """One CSV file per field, named after the given one: results.csv gives results_Displacements.csv and so on."""
    base = Path(output)
    return {field: base.with_name(f"{base.stem}_{field}{base.suffix or '.csv'}") for field in dict.fromkeys(fields)}


def _run_label(project: Ifc2CA, mesh, target: str) -> str:
    """The label of the run's files, refusing a target with nothing to read."""
    label = project.get_run_label(mesh, target)
    if not label:
        raise SystemExit(f"The model has no load cases or combinations to read with --target {target}")
    return label


def _run_files(project: Ifc2CA, mesh, target: str, fields: list[str]) -> dict[str, Path]:
    """One CSV file per field in the model's output folder, named as the run's own files are, by the mesh and the
    run label: Model_13_v0.5_LC_Displacements.csv. Each model of a file has its own mesh names, so the files of
    several models in one folder keep apart."""
    label = _run_label(project, mesh, target)
    return {field: project.folder_path / f"{mesh['name']}_{label}_{field}.csv" for field in dict.fromkeys(fields)}


def _write_csv(rows: list[dict], output: str | None, units: Units | None = None):
    """Rows as CSV, with the columns of every row in order of first appearance, to the file or to standard output.
    Given the file's units, a column with a unit has it in its header, as DX [mm]. Numbers are written to
    ca2ifc.WRITTEN_DIGITS significant digits (see ca2ifc.written)."""
    rows = [{key: written(value) for key, value in row.items()} for row in rows]
    stream = open(output, "w", newline="", encoding="utf-8") if output else sys.stdout
    try:
        columns = list(dict.fromkeys(key for row in rows for key in row))
        symbols = units.column_symbols(columns) if units else {}
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writerow(
            {column: f"{column} [{symbols[column]}]" if column in symbols else column for column in columns}
        )
        writer.writerows(rows)
    finally:
        if output:
            stream.close()


def _write_nested(rows: list[dict], output: Path | None, units: Units | None = None):
    """Rows as one JSON document nested by field, case and item (see results.nested_rows), without indentation, to
    the file or to standard output. Given the file's units, the unit of each column that has one is under "units".
    Numbers are written as by _write_csv."""
    columns = dict.fromkeys(key for row in rows for key in row)
    data = {"units": units.column_symbols(columns)} if units else {}
    data |= nested_rows([{key: written(value) for key, value in row.items()} for row in rows])
    text = json.dumps(data, separators=(",", ":")) + "\n"
    if output is None:
        sys.stdout.write(text)
    else:
        output.write_text(text, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    """Run a command, with ifc2ca's log shown on standard error from INFO up: the two checks after each run are
    reported there, one line per check and case."""
    log = logging.getLogger("ifc2ca")
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    level = log.level
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    try:
        return _main(argv)
    finally:
        log.removeHandler(handler)
        log.setLevel(level)


def _parser() -> argparse.ArgumentParser:
    """The command line: the IFC file, the model, and a command with its options."""
    parser = argparse.ArgumentParser(
        prog="ifc2ca", description="Convert IFC structural analysis models to Code_Aster and read the results"
    )
    parser.add_argument("ifc", help="The IFC file")
    parser.add_argument("-m", "--model", help="GlobalId of the structural analysis model, if the file has several")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("info", help="Summarise the structural analysis models")

    parse = commands.add_parser("parse", help="Write the model as JSON")
    parse.add_argument("-o", "--output", help="The JSON file to write. Defaults to standard output")

    engine = argparse.ArgumentParser(add_help=False)
    engine.add_argument(
        "--engine",
        choices=CONTAINER_ENGINES,
        help="Container engine to run the image with. Defaults to docker, or podman where only it is installed",
    )
    _add_mesh_parser(commands, engine)
    _add_run_parser(commands, engine)
    _add_results_parser(commands)
    return parser


def _add_mesh_parser(commands, engine: argparse.ArgumentParser):
    """The mesh command's options."""
    mesh = commands.add_parser(
        "mesh", parents=[engine], help="Write the Salome meshing script, and run it if Salome is given"
    )
    mesh.add_argument("--mesh-size", type=float, required=True, help="Target element size, in the file's length unit")
    mesh.add_argument(
        "--skip-connection-check",
        action="store_true",
        help="Mesh a model whose relationships join members to connections they do not reach, with a warning",
    )
    salome = mesh.add_mutually_exclusive_group()
    salome.add_argument("--salome", help="Path to the Salome launcher")
    salome.add_argument(
        "--salome-image",
        nargs="?",
        const=DEFAULT_SALOME_IMAGE,
        metavar="IMAGE",
        help=f"Run Salome in a container of this image. Without IMAGE, {DEFAULT_SALOME_IMAGE}",
    )


def _add_run_parser(commands, engine: argparse.ArgumentParser):
    """The run command's options."""
    run = commands.add_parser(
        "run", parents=[engine], help="Write the Code_Aster command and export files and run Code_Aster"
    )
    run.add_argument("--mesh", required=True, help="Name of a mesh created by the mesh command")
    run.add_argument("--target", choices=TARGETS, default="Any", help="Load cases, combinations, or both")
    run.add_argument("--no-docker", action="store_true", help="Run the launcher directly instead of in a container")
    run.add_argument(
        "--image", default=DEFAULT_IMAGE, help=f"Container image with Code_Aster. Defaults to {DEFAULT_IMAGE}"
    )
    run.add_argument(
        "--launcher", default="run_aster", help="Code_Aster launcher to call: run_aster (the default) or as_run"
    )
    run.add_argument(
        "--skip-connection-check",
        action="store_true",
        help="Run a model whose relationships join members to connections they do not reach, with a warning",
    )


def _add_results_parser(commands):
    """The results command's options."""
    results = commands.add_parser(
        "results", help="Write Code_Aster results as CSV tables or a JSON document, or into the IFC file"
    )
    results.add_argument("--mesh", required=True, help="Name of the mesh the results were computed on")
    results.add_argument("--target", choices=TARGETS, default="Any", help="Load cases, combinations, or both")
    results.add_argument(
        "--fields",
        nargs="+",
        choices=list(FIELDS),
        default=["InternalForces"],
        help="Result types to write. Defaults to InternalForces. SurfaceElements, for csv and json, gives the nodes "
        "of each element of the surface members, and the row of InternalForces on the element's side of each node, to "
        "draw results over them",
    )
    results.add_argument(
        "--format",
        choices=["csv", "json", "ifc"],
        default="csv",
        help="csv (the default) writes a table per field, one file each. Displacements and InternalForces have a row "
        "per member, case and node; where a connection may make the internal forces jump, the node has a row for each "
        "side. Reactions have a row per case and support point, SurfaceElements a row per element. json writes one "
        "document, nested by field, case and item, SurfaceElements by item alone. ifc writes into the IFC file",
    )
    results.add_argument(
        "-o",
        "--output",
        help="The file to write. Without it, csv and json go into the folder of the run's files, <ifc name>_ifc2ca, "
        "named as they are: Model_14_v0.5_LC_Displacements.csv and Model_14_v0.5_LC_results.json; ifc overwrites "
        "the input. Several csv fields with -o results.csv give results_Displacements.csv, results_Reactions.csv and "
        "so on. -o - prints one csv field, or the json, to standard output",
    )


def _main(argv: list[str] | None) -> int:
    args = _parser().parse_args(argv)
    project = Ifc2CA(args.ifc)

    if args.command == "info":
        _write(project.get_info(), None)
        return 0

    model = _model(project, args.model)
    project.container_engine = getattr(args, "engine", None)
    if args.command == "results":
        command = {"csv": _results_to_csv, "json": _results_to_json, "ifc": _results_to_ifc}[args.format]
    else:
        command = {"parse": _parse_command, "mesh": _mesh_command, "run": _run_command}[args.command]
    command(project, model, args)
    return 0


def _or_exit(call, *args, **kwargs):
    """What the call gives back; an Ifc2CAError it raises ends the command with its message."""
    try:
        return call(*args, **kwargs)
    except Ifc2CAError as error:
        raise SystemExit(str(error)) from error


def _parse_command(project: Ifc2CA, model, args):
    """Write the model's data as JSON."""
    _write(_or_exit(project.parse_model, model), args.output)


def _mesh_command(project: Ifc2CA, model, args):
    """Write the Salome script, run it where Salome or its image is given, and print the mesh."""
    if args.salome:
        project.set_salome_path(args.salome)
    if args.salome_image:
        project.set_salome_image(args.salome_image)
    mesh = _or_exit(
        project.create_mesh, model, {"mesh_size": args.mesh_size}, check_connections=not args.skip_connection_check
    )
    _write(mesh, None)


def _run_command(project: Ifc2CA, model, args):
    """Run Code_Aster on a mesh and print the paths of its command and export files."""
    mesh = _mesh(project, model, args.mesh)
    paths = _or_exit(
        project.run_code_aster,
        mesh,
        args.target,
        with_docker=not args.no_docker,
        docker_image=args.image,
        launcher=args.launcher,
        check_connections=not args.skip_connection_check,
    )
    _write(paths, None)


def _results_to_csv(project: Ifc2CA, model, args):
    """Write the results as CSV, one file per field (_run_files, _field_files), or one field to standard output."""
    mesh = _mesh(project, model, args.mesh)
    fields = list(dict.fromkeys(args.fields))
    if args.output == "-":
        if len(fields) > 1:
            raise SystemExit("-o - prints one CSV field; drop -o, or give a file name, to write several")
        rows = _or_exit(project.read_results, mesh, args.target, fields)
        _write_csv([row for row in rows if row["result"] == fields[0]], None, project.units)
        return
    if not args.output:
        files = _run_files(project, mesh, args.target, fields)
    elif len(fields) > 1:
        files = _field_files(fields, args.output)
    else:
        files = {fields[0]: Path(args.output)}
    rows = _or_exit(project.read_results, mesh, args.target, fields)
    for field, path in files.items():
        mine = [row for row in rows if row["result"] == field]
        _write_csv(mine, str(path), project.units)
        print(f"{field}: {path} ({len(mine)} rows)")


def _results_to_json(project: Ifc2CA, model, args):
    """Write the results as one JSON document, into the folder of the run's files, the given file, or standard
    output."""
    mesh = _mesh(project, model, args.mesh)
    if args.output == "-":
        path = None
    elif args.output:
        path = Path(args.output)
    else:
        path = project.folder_path / f"{mesh['name']}_{_run_label(project, mesh, args.target)}_results.json"
    rows = _or_exit(project.read_results, mesh, args.target, list(dict.fromkeys(args.fields)))
    _write_nested(rows, path, project.units)
    if path is not None:
        print(f"results: {path} ({len(rows)} rows)")


def _results_to_ifc(project: Ifc2CA, model, args):
    """Write the results into the IFC file, saved over the input or as the given file."""
    if "SurfaceElements" in args.fields:
        raise SystemExit("SurfaceElements are written with --format csv or json, and not into the IFC file")
    mesh = _mesh(project, model, args.mesh)
    rows = _or_exit(project.write_results_to_ifc, mesh, args.target, args.fields)
    if args.output:
        project.save_as(args.output)
    else:
        project.save()
    print(f"{len(rows)} result rows written")


if __name__ == "__main__":
    sys.exit(main())
