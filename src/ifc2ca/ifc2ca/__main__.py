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
import json
import os
import sys

from .ifc2ca import DEFAULT_IMAGE, Ifc2CA, Ifc2CAError, IFC2JSONEncoder

TARGETS = ["Any", "LoadCase", "LoadCombination"]


class _Encoder(IFC2JSONEncoder):
    def default(self, obj):
        if isinstance(obj, os.PathLike):
            return os.fspath(obj)
        return super().default(obj)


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ifc2ca", description="Convert IFC structural analysis models to Code_Aster and read results back"
    )
    parser.add_argument("ifc", help="The IFC file")
    parser.add_argument("-m", "--model", help="GlobalId of the structural analysis model, if the file has several")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("info", help="Summarise the structural analysis models")

    parse = commands.add_parser("parse", help="Write the model as JSON")
    parse.add_argument("-o", "--output", help="The JSON file to write. Defaults to standard output")

    mesh = commands.add_parser("mesh", help="Write the Salome meshing script, and run it if Salome is given")
    mesh.add_argument("--mesh-size", type=float, required=True, help="Target element size, in model length units")
    mesh.add_argument("--salome", help="Path to the Salome launcher")

    run = commands.add_parser("run", help="Write the Code_Aster command and export files and run Code_Aster")
    run.add_argument("--mesh", required=True, help="Name of a mesh created by the mesh command")
    run.add_argument("--target", choices=TARGETS, default="Any", help="Load cases, combinations, or both")
    run.add_argument("--no-docker", action="store_true", help="Run the launcher directly instead of in Docker")
    run.add_argument(
        "--image", default=DEFAULT_IMAGE, help=f"Docker image with Code_Aster. Defaults to {DEFAULT_IMAGE}"
    )
    run.add_argument(
        "--launcher", default="run_aster", help="Code_Aster launcher to call: run_aster (the default) or as_run"
    )
    run.add_argument(
        "--skip-connection-check",
        action="store_true",
        help="Run a model whose connections leave directions free, which Code_Aster then reports as singular",
    )

    results = commands.add_parser("results", help="Write Code_Aster results back into the IFC file")
    results.add_argument("--mesh", required=True, help="Name of the mesh the results were computed on")
    results.add_argument("--target", choices=TARGETS, default="Any", help="Load cases, combinations, or both")
    results.add_argument(
        "--fields",
        nargs="+",
        choices=["InternalForces", "Displacements"],
        default=["InternalForces"],
        help="Result types to write. Defaults to InternalForces",
    )
    results.add_argument("-o", "--output", help="The IFC file to write. Defaults to overwriting the input")

    args = parser.parse_args(argv)
    project = Ifc2CA(args.ifc)

    if args.command == "info":
        _write(project.get_info(), None)
        return 0

    model = _model(project, args.model)
    if args.command == "parse":
        _write(project.parse_model(model), args.output)
    elif args.command == "mesh":
        if args.salome:
            project.set_salome_path(args.salome)
        _write(project.create_mesh(model, {"mesh_size": args.mesh_size}), None)
    elif args.command == "run":
        mesh = _mesh(project, model, args.mesh)
        try:
            paths = project.run_code_aster(
                mesh,
                args.target,
                with_docker=not args.no_docker,
                docker_image=args.image,
                launcher=args.launcher,
                check_connections=not args.skip_connection_check,
            )
        except Ifc2CAError as error:
            raise SystemExit(str(error)) from error
        _write(paths, None)
    elif args.command == "results":
        mesh = _mesh(project, model, args.mesh)
        rows = project.write_results_to_ifc(mesh, args.target, args.fields)
        if args.output:
            project.save_as(args.output)
        else:
            project.save()
        print(f"{len(rows)} result rows written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
