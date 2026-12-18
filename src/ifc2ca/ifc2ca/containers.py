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

"""The containers that Salome and Code_Aster run in: their default images, the engine that runs them, and the
command that runs a program in one with a model's folder mounted."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

# The container image run_code_aster uses by default. Images built with Code_Aster's spack recipe, as this one, put
# the launcher on the PATH only once /opt/activate.sh is sourced and have no entrypoint that sources it, so the
# command in the container sources it where it exists. The names are given in full, with their registry, as podman
# refuses a short name it cannot resolve without asking.
DEFAULT_IMAGE = "docker.io/simvia/code_aster:17.4.22"
# The container image create_mesh runs the Salome script in, when it is asked to run Salome in a container.
DEFAULT_SALOME_IMAGE = "docker.io/simvia/salome:9.16.0"
CONTAINER_ENGINES = ("docker", "podman")
_ACTIVATE = 'if [ -f /opt/activate.sh ]; then . /opt/activate.sh; fi; exec "$@"'
# Where the folder of a model's files is mounted in a container.
CONTAINER_FOLDER = "/home/aster/shared"


def find_container_engine() -> str:
    """The container engine on the PATH: docker where it is installed, podman where only it is, as on Fedora, and
    docker where neither is found, for its error to name it."""
    for engine in CONTAINER_ENGINES:
        if shutil.which(engine):
            return engine
    return "docker"


def container_command(engine: str | None, folder: os.PathLike | str, image: str, command: list[str]) -> list[str]:
    """The command that runs a command in a container of the image, with the folder mounted and as its working
    directory at /home/aster/shared. Under podman the folder is relabelled for SELinux and the container runs as
    its root, which rootless podman maps to the user, who then owns the files it writes. The images' own user would
    be mapped to none who can write the folder, and --userns=keep-id first copies the image for its mapping, which
    takes long for these. The engine is found with find_container_engine where not given."""
    engine = engine or find_container_engine()
    if engine not in CONTAINER_ENGINES:
        raise ValueError(f"Unknown container engine {engine!r}. Expected one of {', '.join(CONTAINER_ENGINES)}.")
    volume = f"{Path(folder).resolve()}:{CONTAINER_FOLDER}"
    options = ["--rm"]
    if engine == "podman":
        volume += ":Z"
        options += ["--user", "0:0"]
    options += ["-v", volume, "-w", CONTAINER_FOLDER]
    return [engine, "run", *options, image, "bash", "-c", _ACTIVATE, "ifc2ca", *command]
