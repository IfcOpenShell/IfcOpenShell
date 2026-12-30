#!/usr/bin/python
# /// script
# dependencies = [
#     "typing_extensions",
# ]
# [tool.ty.environment]
# root = ["."]
# # `common` and the `nix` package live outside this script's directory but are
# # put on `sys.path` at runtime below.
# extra-paths = ["../win", ".."]
# ///
###############################################################################
#                                                                             #
# This file is part of IfcOpenShell.                                          #
#                                                                             #
# IfcOpenShell is free software: you can redistribute it and/or modify        #
# it under the terms of the Lesser GNU General Public License as published by #
# the Free Software Foundation, either version 3.0 of the License, or         #
# (at your option) any later version.                                         #
#                                                                             #
# IfcOpenShell is distributed in the hope that it will be useful,             #
# but WITHOUT ANY WARRANTY; without even the implied warranty of              #
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the                #
# Lesser GNU General Public License for more details.                         #
#                                                                             #
# You should have received a copy of the Lesser GNU General Public License    #
# along with this program. If not, see <http://www.gnu.org/licenses/>.        #
#                                                                             #
###############################################################################

"""
Example usage:
    # Build all targets by default.
    python build-all.py

    # Build just the provided targets.
    python build-all.py IfcParse IfcOpenShell-Python


Run with --help to see available arguments.


Used environment variables:
    Boolean-like env variables accept the following values (case-insensitive):
    `opt-in` - `1`, `on`, `true`, `yes`; ``opt-out`` - `0`, `off`, `false`, `no`.

    - ``CXXFLAGS``, ``CPPFLAGS``, ``CFLAGS``, ``LDFLAGS``
    - ``BUILD_DIR`` - build directory. By default will use "build" folder in IfcOpenShell repository.
    - ``DEPS_DIR`` - dependencies directory. By default will create automatic folder in build directory.
    - ``NO_CLEAN`` - do not clean `ifcopenshell` build directories but continue working on current build
    (installed dependencies are never cleared).
    By default option is disabled, to enable pass any value from `1`, `on`, `true`.
    - ``WASM_NATIVE_TOOLCHAIN`` - path to an already installed emsdk, used by ``--native-wasm``
    instead of bootstrapping the pinned one. Example value: '/opt/emsdk'
    - ``IFCOS_BUILD_PYTHON_WRAPPER`` - enable building the Python wrapper, `on` by default.
    - ``QT_DIR`` - optional path to a pre-installed Qt6 (e.g. `brew --prefix qt` on Mac`).
    Skips fetching Qt6 via aqtinstall if the install is found there.
    - ``QT6_VERSION`` - Qt6 version to fetch via aqtinstall when building the viewer,
    defaults to the version hardcoded in this script.

# This script builds IfcOpenShell and its dependencies                        #
#                                                                             #
# Prerequisites for this script to function correctly:                        #
#     * cmake * git * bzip2 * tar * c(++) compilers * autoconf                #
#                                                                             #
#   if building with OCCT additionally:                                       #
#     * glx.h                                                                 #
#                                                                             #
#   if building with OCCT 7.4.0 additionally:                                 #
#     * libfontconfig1-dev                                                    #
#                                                                             #
#   if building with -shared                                                  #
#     * libgl1-mesa-dev libxext-dev libxmu-dev libxmu-headers libxi-dev       #
#                                                                             #
#   for python37 to install correctly additionally:                           #
#     * libffi(-dev[el])                                                      #
#   for Python build we also needs ssl and zlib                               #
#   (since we do `pip install numpy` at the end)                              #
#     * libssl-dev                                                            #
#                                                                             #
#     on debian 7.8 these can be obtained with:                               #
#          $ apt-get install git gcc g++ autoconf bison bzip2 cmake           #
#            mesa-common-dev libffi-dev libfontconfig1-dev                    #
#            libssl-dev xz zlib1g-dev                                         #
#                                                                             #
#     on ubuntu 14.04:                                                        #
#          $ apt-get install git gcc g++ autoconf bison make cmake            #
#            mesa-common-dev libffi-dev libfontconfig1-dev                    #
#            libssl-dev xz-utils zlib1g-dev                                   #
#                                                                             #
#     on OS X El Capitan with homebrew:                                       #
#          $ brew install git bison autoconf automake libffi cmake            #
#          $ # `bison` shipped with Mac is too old for swig build,            #
#          $ # so we use `brew`.                                              #
#          $ export PATH=$(brew --prefix bison)/bin:$PATH                     #
#                                                                             #
#     on RHEL-related distros:                                                #
#          $ dnf install git gcc gcc-c++ autoconf bison make cmake            #
#            mesa-libGL-devel libffi-devel fontconfig-devel bzip2             #
#            automake patch byacc xz zlib-devel openssl-devel                 #

"""

from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import logging
import multiprocessing
import os
import platform
import shutil
import site
import subprocess as sp
import sys
import sysconfig
import tarfile
import textwrap
import threading
import time
from collections.abc import Generator, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import IO, Literal, NamedTuple, TypeAlias, assert_never
from urllib.request import urlretrieve

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "win"))
# The `nix` package lives next to the repository root, not next to this script.
sys.path.append(str(Path(__file__).resolve().parent.parent))

from common import (
    ADD_COMMIT_SHA_DEFAULT,
    BUILD_CFG_DEFAULT,
    BUILD_CFGS,
    OFF_ON,
    PROJECT_NAME,
    BuildCfg,
    ColorFormatter,
    HelpStrings,
    is_on_off,
    resolve_cli_or_env,
)

from nix import core

# `common` configures the root logger on import, so reuse it here.
logger = logging.getLogger()


IFCOS_BUILD_PYTHON_WRAPPER = is_on_off(os.getenv("IFCOS_BUILD_PYTHON_WRAPPER"), default=True)

PYTHON_VERSIONS = ["3.11.8", "3.12.1", "3.13.6", "3.14.0", "3.15.0"]
JSON_VERSION = "3.11.3"
OCCT_VERSION = "7.8.1"
BOOST_VERSION = "1.86.0"
EIGEN_VERSION = "3.4.0"
PCRE_VERSION = "8.41"
LIBXML2_VERSION = "2.13.8"
SWIG_VERSION = "4.2.1"
OPENCOLLADA_VERSION = "v1.6.68"

GMP_VERSION = "6.3.0"
MPFR_VERSION = "3.1.6"  # latest is 4.1.0
CGAL_VERSION = "v5.6.3"
USD_VERSION = "23.05"
TBB_VERSION = "2021.9.0"
ROCKSDB_VERSION = "10.4.2"
ZSTD_VERSION = "1.5.7"
MANIFOLD_VERSION = "3.2.1"
PROJ_VERSION = "9.4.1"
QT6_VERSION = os.getenv("QT6_VERSION", "6.8.3")

# binaries
bash = "bash"
git = "git"
bunzip2 = "bunzip2"
tar = "tar"
cc = "cc"
cplusplus = "c++"
make = "make"
strip = "strip"
xz = "xz"  # Used implicitly for `tar -xf *.tar.xz`.


class ArgFormatter(argparse.RawDescriptionHelpFormatter, argparse.ArgumentDefaultsHelpFormatter):
    """
    `RawDescriptionHelpFormatter`needed to keep epilog's manual formatting.
    Default formatter collapses whitespaces.
    """


class Args(NamedTuple):
    explicit_targets: list[str]
    build_examples: bool
    diskcleanup: bool
    lto: bool
    verbose: bool
    shared: bool
    split_instance_builds: bool
    occt_shared: bool
    mac_cross_compile_intel: bool
    wasm: bool
    native_wasm: bool
    num_build_procs: int
    schemas: str | None
    build_cfg: BuildCfg
    add_commit_sha: bool
    use_ninja: bool
    use_current_python_version: bool
    python_user_site: bool


class DynamicArgs(NamedTuple):
    without: set[str]
    py_versions: set[str]
    occt_version: str | None

    @classmethod
    def from_unknown_flags(cls, unknown_flags: list[str], arg_parser: argparse.ArgumentParser) -> DynamicArgs:
        flags = set(s.lstrip("-") for s in unknown_flags if s.startswith("-"))

        without: set[str] = set()
        py_versions: set[str] = set()
        occt_versions: set[str] = set()
        leftover: set[str] = set()

        for f in flags:
            if f.startswith("without-"):
                without.add(f.removeprefix("without-").lower())
            elif f.startswith("py-"):
                py_versions.add(f.removeprefix("py-"))
            elif f.startswith("occt-"):
                occt_versions.add(f.removeprefix("occt-"))
            else:
                leftover.add(f)

        if leftover:
            arg_parser.error(f"unrecognized arguments: {', '.join('-' + f for f in sorted(leftover))}")
        if len(occt_versions) > 1:
            arg_parser.error(f"more than one OCCT version provided: {', '.join(sorted(occt_versions))}")

        occt_version = next(iter(occt_versions), None)
        return cls(without=without, py_versions=py_versions, occt_version=occt_version)


def parse_args() -> tuple[Args, DynamicArgs]:
    arg_parser = argparse.ArgumentParser(
        formatter_class=ArgFormatter,
        epilog=textwrap.dedent("""\
            Additional dynamic -flags (not declared above):
                -py-313               build for specific Python version
                                      (building for all supported Python versions by default)
                -occt-xxx             use a specific OCCT version (e.g. -occt-7.8.1) instead of the default
                -without-xxx          do not build dependency `xxx` (e.g. --without-swig)"""),
    )
    arg_parser.add_argument("explicit_targets", nargs="*", default=[], help="Targets provided by CLI.")
    arg_parser.add_argument(
        "--build-examples",
        action="store_true",
        default=False,
        help="Build IfcOpenShell examples.",
    )
    arg_parser.add_argument(
        "-diskcleanup",
        "--diskcleanup",
        action="store_true",
        default=False,
        help="Clean up build directories after finishing building dependencies.",
    )
    arg_parser.add_argument(
        "-lto",
        "--lto",
        action="store_true",
        default=False,
        help="Enable link-time optimization (adds -flto to compiler flags).",
    )
    arg_parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        default=False,
        help="Enable verbose logs.",
    )
    arg_parser.add_argument(
        "-shared",
        "--shared",
        action="store_true",
        default=False,
        help="Build dependencies as shared libraries too. By default they are static. "
        "IfcOpenShell's own libraries are always shared.",
    )
    arg_parser.add_argument(
        "-ifcopenshell-shared",
        "--ifcopenshell-shared",
        action="store_true",
        default=False,
        help="No effect, IfcOpenShell's own libraries are always shared. Kept for existing scripts.",
    )
    arg_parser.add_argument(
        "--split-instance-builds",
        action="store_true",
        help="Build native tools with raw instance handles and Python with safe handles in separate trees.",
    )
    arg_parser.add_argument(
        "--occt-shared",
        action=argparse.BooleanOptionalAction,
        # None (rather than True) so the -wasm fallback below can tell "unset" apart from
        # an explicit --occt-shared and default to static only when the user said nothing.
        default=None,
        help=(
            "Build OCCT as shared libraries. Default unless -wasm, which has no shared libraries. "
            "--no-occt-shared is not recommended: a static OCCT is linked privately into every "
            "plug-in, so shapes handed between plug-ins (kernel -> tree, kernel -> SVG serializer) "
            "are misread."
        ),
    )
    arg_parser.add_argument(
        "-mac-cross-compile-intel",
        "--mac-cross-compile-intel",
        action="store_true",
        default=False,
        help="Cross compile for Intel Mac on Apple Silicon host.",
    )
    arg_parser.add_argument("-wasm", "--wasm", action="store_true", default=False, help="Compile for wasm.")
    arg_parser.add_argument(
        "--native-wasm",
        action="store_true",
        default=False,
        help="Build the standalone WASM targets with the generated C API, using the pinned emsdk "
        "instead of a pyodide build environment. Implies -wasm.",
    )
    arg_parser.add_argument(
        "--num-build-procs",
        dest="num_build_procs",
        type=int,
        default=argparse.SUPPRESS,
        help=HelpStrings.NUM_BUILD_PROCS,
    )
    arg_parser.add_argument(
        "--schemas",
        dest="schemas",
        default=argparse.SUPPRESS,
        help="IFC schemas to be built, e.g. '2x3;4;4x3_add2'. Also can be specified by using IFCOS_SCHEMAS "
        "env variable. (default: common schemas, 2x3;4;4x3_add2)",
    )
    arg_parser.add_argument(
        "--build-cfg",
        dest="build_cfg",
        choices=BUILD_CFGS,
        default=argparse.SUPPRESS,
        help=HelpStrings.BUILD_CFG + " Also can be specified by using BUILD_CFG env variable.",
    )
    arg_parser.add_argument(
        "--add-commit-sha",
        dest="add_commit_sha",
        action=argparse.BooleanOptionalAction,
        default=argparse.SUPPRESS,
        help=HelpStrings.ADD_COMMIT_SHA,
    )
    # TODO: can start to mean "require ninja" in the future
    # and just use ninja by default if it's available from PATH.
    arg_parser.add_argument(
        "--use-ninja",
        dest="use_ninja",
        action="store_true",
        default=False,
        help="Use Ninja instead of Make to configure and build CMake-based targets.",
    )
    arg_parser.add_argument(
        "--use-current-python-version",
        dest="use_current_python_version",
        action=argparse.BooleanOptionalAction,
        default=argparse.SUPPRESS,
        help="Build the Python wrapper for the current Python instead of installing Pythons with uv. "
        "Also can be specified by using USE_CURRENT_PYTHON_VERSION env variable. (default: False)",
    )
    arg_parser.add_argument(
        "--python-user-site",
        dest="python_user_site",
        action=argparse.BooleanOptionalAction,
        default=argparse.SUPPRESS,
        help="Install the Python wrapper into the user's site-packages directory "
        "instead of the interpreter's prefix. Requires --use-current-python-version. "
        "Also can be specified by using PYTHON_USER_SITE env variable. (default: False)",
    )
    namespace, unknown_flags = arg_parser.parse_known_args()
    num_build_procs = resolve_cli_or_env(
        getattr(namespace, "num_build_procs", None),
        "IFCOS_NUM_BUILD_PROCS",
        multiprocessing.cpu_count() + 1,
        arg_type="int",
    )
    schemas = resolve_cli_or_env(getattr(namespace, "schemas", None), "IFCOS_SCHEMAS", None, arg_type="str")
    build_cfg = resolve_cli_or_env(
        getattr(namespace, "build_cfg", None), "BUILD_CFG", BUILD_CFG_DEFAULT, arg_type="str"
    )
    add_commit_sha = resolve_cli_or_env(
        getattr(namespace, "add_commit_sha", None), "ADD_COMMIT_SHA", ADD_COMMIT_SHA_DEFAULT, arg_type="bool"
    )
    use_current_python_version = resolve_cli_or_env(
        getattr(namespace, "use_current_python_version", None), "USE_CURRENT_PYTHON_VERSION", False, arg_type="bool"
    )
    python_user_site = resolve_cli_or_env(
        getattr(namespace, "python_user_site", None), "PYTHON_USER_SITE", False, arg_type="bool"
    )
    if python_user_site and not use_current_python_version:
        arg_parser.error(
            "--python-user-site (PYTHON_USER_SITE) is only supported with "
            "--use-current-python-version (USE_CURRENT_PYTHON_VERSION)."
        )
    args = Args(
        explicit_targets=namespace.explicit_targets,
        build_examples=namespace.build_examples,
        diskcleanup=namespace.diskcleanup,
        lto=namespace.lto,
        verbose=namespace.verbose,
        shared=namespace.shared,
        split_instance_builds=namespace.split_instance_builds,
        # -shared implies a shared OCCT too, even overriding an explicit --no-occt-shared.
        occt_shared=namespace.shared
        or (
            namespace.occt_shared
            if namespace.occt_shared is not None
            else not (namespace.wasm or namespace.native_wasm)
        ),
        mac_cross_compile_intel=namespace.mac_cross_compile_intel,
        wasm=namespace.wasm or namespace.native_wasm,
        native_wasm=namespace.native_wasm,
        num_build_procs=num_build_procs,
        schemas=schemas,
        build_cfg=build_cfg,
        add_commit_sha=add_commit_sha,
        use_ninja=namespace.use_ninja,
        use_current_python_version=use_current_python_version,
        python_user_site=python_user_site,
    )

    dynamic_args = DynamicArgs.from_unknown_flags(unknown_flags, arg_parser)
    return args, dynamic_args


ARGS, DYNAMIC_ARGS = parse_args()

explicit_targets: set[str] = set(ARGS.explicit_targets)
"""Targets provided by CLI."""
USE_CURRENT_PYTHON_VERSION = ARGS.use_current_python_version
PYTHON_USER_SITE = ARGS.python_user_site

# Helper function for coloured printing

NO_COLOR = (
    "\033[0m"  # <ref>http://stackoverflow.com/questions/5947742/how-to-change-the-output-color-of-echo-in-linux</ref>
)
BLACK_ON_WHITE = "\033[0;30;107m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
MAGENTA = "\033[35m"


def cecho(message: str, color: str = NO_COLOR) -> None:
    """Logs message `message` in color `color`."""
    logger.info(f"{color}{message}\033[0m")


APPLE = platform.system() == "Darwin"
LIBRARY_PATH_ENV_VAR = "DYLD_LIBRARY_PATH" if APPLE else "LD_LIBRARY_PATH"
MAC_CROSS_COMPILE_INTEL = ARGS.mac_cross_compile_intel
assert APPLE or not MAC_CROSS_COMPILE_INTEL

WASM = ARGS.wasm
"""Compile for wasm."""
NATIVE_WASM = ARGS.native_wasm
"""Build the standalone WASM targets with the generated C API instead of the pyodide-hosted Python wrapper."""
WASM_CMAKE_IS_USING_INIT_VARS = False
if WASM and not NATIVE_WASM:

    def get_pyodide_config_var(var_name: str) -> str:
        output = sp.check_output(["pyodide", "config", "get", var_name], encoding="utf-8").strip()
        return output

    if "PYODIDE_ROOT" not in os.environ:
        cecho("WARNING. Couldn't find 'PYODIDE_ROOT' in environment variables.", YELLOW)
        cecho("Assuming building wasm outside pyodide build environment and resetting necessary variables.", YELLOW)
        os.environ["SIDE_MODULE_CFLAGS"] = get_pyodide_config_var("cflags")
        os.environ["SIDE_MODULE_CXXFLAGS"] = get_pyodide_config_var("cxxflags")
        os.environ["SIDE_MODULE_LDFLAGS"] = get_pyodide_config_var("ldflags")
        # Override cmake toolchain for all `emcmake` calls,
        # needed for shared libraries (resulting .so wrapper)
        # and to ensure compilation is pyodide compatible (e.g. `-fwasm-exceptions` is used in compilation flags).
        os.environ["CMAKE_TOOLCHAIN_FILE"] = get_pyodide_config_var("cmake_toolchain_file")
    required_vars = (
        "SIDE_MODULE_CFLAGS",
        "SIDE_MODULE_CXXFLAGS",
        "SIDE_MODULE_LDFLAGS",
        "CMAKE_TOOLCHAIN_FILE",
    )
    missing_vars = [v for v in required_vars if v not in os.environ]
    assert not missing_vars, f"Some variables required for WASM compilation are missing: {', '.join(missing_vars)}"

    def get_pyodide_build_version() -> tuple[int, ...]:
        pyodide_build_suffix = "pyodide-build version:"
        output = sp.check_output(["pyodide", "--version"], encoding="utf-8").strip()
        assert pyodide_build_suffix in output, output
        version_line = next(l for l in output.splitlines() if l.startswith(pyodide_build_suffix))
        version = version_line.partition(":")[2].strip()
        return tuple(map(int, version.split(".")))

    # Pyodide still in transition from `FLAGS` to `FLAGS_INIT`.
    # `FLAGS_INIT` allow us to provide flags using environment variables
    # and providing `FLAGS` directly would break pyodide toolchain.
    # NOTE: changes in pyodide-build currently got postponed:
    # https://github.com/pyodide/pyodide-build/pull/249
    WASM_CMAKE_IS_USING_INIT_VARS = get_pyodide_build_version() >= (99, 0, 0)

    # 0.31 is required for SIDE_MODULE_CXXFLAGS to be provided.
    assert get_pyodide_build_version() >= (0, 31)

TOOLSET = None
if APPLE:
    # /Users/runner/work/IfcOpenShell/IfcOpenShell/src/ifcparse/IfcFile.cpp:539:14: error: 'exists' is unavailable: introduced in macOS 10.15
    TOOLSET = "10.15"

IFCOS_NUM_BUILD_PROCS = ARGS.num_build_procs

SCRIPT_PATH = Path(__file__).parent
REPO_PATH = SCRIPT_PATH.parent
CMAKE_DIR = (REPO_PATH / "cmake").resolve().__str__()

BUILD_DIR = os.environ.get("BUILD_DIR", (REPO_PATH / "build").__str__())


if WASM:
    arch = "wasm"
elif MAC_CROSS_COMPILE_INTEL:
    arch = "x86_64"
else:
    arch = platform.machine()
DEFAULT_DEPS_DIR = Path(BUILD_DIR) / platform.system() / arch

if TOOLSET:
    DEFAULT_DEPS_DIR = DEFAULT_DEPS_DIR / TOOLSET
DEFAULT_DEPS_DIR = os.path.realpath(DEFAULT_DEPS_DIR)

DEPS_DIR = os.getenv("DEPS_DIR", DEFAULT_DEPS_DIR)

if NATIVE_WASM:
    # The pinned emsdk replaces the pyodide build environment. It has to be activated
    # before the dependency builds so that `emconfigure`/`emcmake` resolve to it.
    EMSDK_DIR = Path(os.environ.get("WASM_NATIVE_TOOLCHAIN", Path(DEPS_DIR) / "emsdk"))
    core.bootstrap_emsdk(core.load_lockfile(), EMSDK_DIR)
    os.environ.update(core.emsdk_env(EMSDK_DIR))
    for flag in ("CFLAGS", "CXXFLAGS", "LDFLAGS"):
        os.environ[flag] = f"{os.environ.get(flag, '')} -fwasm-exceptions -sSUPPORT_LONGJMP=wasm"
    # Unlike pyodide, emsdk does not inject flags through `SIDE_MODULE_*`. The emscripten
    # toolchain reads them from the environment, so they must not become cache variables.
    WASM_CMAKE_IS_USING_INIT_VARS = True

if not os.path.exists(DEPS_DIR):
    os.makedirs(DEPS_DIR)

INSTALL_DIR = Path(DEPS_DIR) / "install"
BUILD_CFG = ARGS.build_cfg
ADD_COMMIT_SHA = ARGS.add_commit_sha


# Print build configuration information

cecho(
    f"""This script fetches and builds {PROJECT_NAME} and its dependencies
""",
    BLACK_ON_WHITE,
)
cecho(
    """Script configuration:

""",
    GREEN,
)
cecho(f"* Build Directory   = {BUILD_DIR}", MAGENTA)
cecho(f"* Dependency Directory   = {DEPS_DIR}", MAGENTA)
cecho(f" - The directory where {PROJECT_NAME} dependencies are installed.")
cecho(f"* Build Config Type      = {BUILD_CFG}", MAGENTA)
cecho(""" - The used build configuration type for the dependencies.
   Defaults to RelWithDebInfo if not specified.""")

if BUILD_CFG == "MinSizeRel":
    cecho("     WARNING: MinSizeRel build can suffer from a significant performance loss.", RED)

cecho(f"* IFCOS_NUM_BUILD_PROCS  = {IFCOS_NUM_BUILD_PROCS}", MAGENTA)
cecho(""" - How many compiler processes may be run in parallel.""")
cecho(f"* IFCOS_SCHEMAS = '{ARGS.schemas}'", MAGENTA)
cecho(""" - IFC Schemas to compile. If not provided, only common schemas are built.
""")

dependency_tree: dict[str, tuple[str, ...]] = {
    "IfcParse": ("boost", "libxml2", "rocksdb"),
    "IfcGeom": ("IfcParse", "occ", "manifold", "json", "cgal", "eigen", "OpenCOLLADA"),
    "IfcConvert": ("IfcGeom",),
    "OpenCOLLADA": ("libxml2", "pcre"),
    "IfcGeomServer": ("IfcGeom",),
    "IfcOpenShell-Python": ("python", "swig", "IfcGeom"),
    "BonsaiViewer": ("IfcGeom", "qt6"),
    "swig": (),
    "boost": (),
    "libxml2": (),
    "python": (),
    "occ": (),
    "pcre": (),
    "json": (),
    "cgal": ("boost",),
    "eigen": (),
    "rocksdb": ("zstd",),
    "zstd": (),
    "manifold": (),
    "qt6": (),
    "proj": (),
    # 'usd': ('boost', 'oneTBB')
}


def gather_dependencies(dep: str) -> Generator[str]:
    yield dep
    for d in dependency_tree[dep]:
        if d.lower() not in DYNAMIC_ARGS.without:
            for x in gather_dependencies(d):
                yield x


if ARGS.verbose:
    logger.setLevel(logging.DEBUG)
    formatter = ColorFormatter("%(asctime)s - %(levelname)s - %(message)s")
    logger.handlers[0].setFormatter(formatter)
else:
    logger.setLevel(logging.INFO)

if MAC_CROSS_COMPILE_INTEL:
    MAC_CROSS_COMPILE_INTEL_ARGS = ["-DCMAKE_OSX_ARCHITECTURES=x86_64"]
    MAC_CROSS_COMPILE_INTEL_BJAM_ARGS = ["architecture=x86"]
    MAC_CROSS_COMPILE_INTEL_CXX = "clang++ -arch x86_64"
    MAC_CROSS_COMPILE_INTEL_CC = "clang -arch x86_64"
    MAC_CROSS_COMPILE_INTEL_AUTOCONF_HOST_ARGS = ["--host=x86_64-apple-darwin"]
else:
    MAC_CROSS_COMPILE_INTEL_ARGS = []
    MAC_CROSS_COMPILE_INTEL_BJAM_ARGS = []
    MAC_CROSS_COMPILE_INTEL_CXX = ""
    MAC_CROSS_COMPILE_INTEL_CC = ""
    MAC_CROSS_COMPILE_INTEL_AUTOCONF_HOST_ARGS = []

BUILD_STATIC = not ARGS.shared
"""Whether dependencies are built static."""
BUILD_SHARED = not BUILD_STATIC
"""Whether dependencies are built shared."""
ENABLE_FLAG = "--enable-static" if BUILD_STATIC else "--enable-shared"
DISABLE_FLAG = "--disable-shared" if BUILD_STATIC else "--disable-static"
LIBRARY_EXT = "a" if BUILD_STATIC else ("dylib" if APPLE else "so")
PIC = "-fPIC" if BUILD_STATIC else ""

if DYNAMIC_ARGS.py_versions:
    PYTHON_VERSIONS = [pyv for pyv in PYTHON_VERSIONS if "".join(pyv.split(".")[:2]) in DYNAMIC_ARGS.py_versions]

if DYNAMIC_ARGS.occt_version is not None:
    OCCT_VERSION = DYNAMIC_ARGS.occt_version

if explicit_targets:
    targets = {dep for target in explicit_targets for dep in gather_dependencies(target)}
else:
    targets = set(dependency_tree.keys())

targets = set(t for t in targets if t.lower() not in DYNAMIC_ARGS.without)

# Allow `-without-bonsaiviewer` to be a shortcut for `-without-bonsaiviewer -without-qt6`.
if "bonsaiviewer" in DYNAMIC_ARGS.without:
    targets.discard("qt6")

# Opt-out for the Python wrapper. Currently used by the bonsai CI workflow
# on macOS, where the post-plug-in-refactor wrapper hard-links
# ifcopenshell.document.rdb.dylib but the CREATE_BUNDLE install rule does
# not actually drop the dylib next to the wrapper in site-packages — see
# the commit message that introduced this gate.
if not IFCOS_BUILD_PYTHON_WRAPPER:
    targets.discard("IfcOpenShell-Python")
if WASM:
    SKIP_TARGETS_FOR_WASM = {
        "rocksdb",
        "opencollada",
        "pcre",
        "IfcConvert",
        "IfcGeomServer",
        "BonsaiViewer",
        "qt6",
        # Skipping `proj`, otherwise we would also need to build/install sqlite3 for wasm.
        "proj",
    }
    if NATIVE_WASM:
        # The standalone WASM targets ship the geometry stack and the generated C API.
        # SWIG, Python and the Python wrapper are only needed by the pyodide-hosted flow.
        SKIP_TARGETS_FOR_WASM.update(("swig", "python", "IfcOpenShell-Python"))
    SKIP_TARGETS_FOR_WASM = {t.lower() for t in SKIP_TARGETS_FOR_WASM}
    skip_targets = {t for t in targets if t.lower() in SKIP_TARGETS_FOR_WASM}
    if skip_targets:
        cecho(f"Skipping targets for wasm build: {', '.join(sorted(skip_targets))}", YELLOW)
    targets.difference_update(skip_targets)

logger.info("Building: " + " ".join(sorted(targets, key=lambda t: len(list(gather_dependencies(t))))))

# Check that required tools are in PATH
yacc = "yacc"  # Used during swig building process, installed with `bison` on Debian / `byacc` on Red Hat.
bison = "bison"

missing_commands: list[str] = []
# autoconf and automake also might be required in case one of autoconf builds
# will actually get to ./autogen.sh.
# But currently we always use tar-balls with `./configure` prebuilt.
# And it's annoying to install autotools and automake on Mac Intel CI,
# because there are no more prebuilt binaries and downloading/building takes too long.
required_commands = [git, bunzip2, tar, cc, cplusplus, make, "patch", "cmake", yacc, xz, bison]
if WASM:
    required_commands.append("emcmake" if NATIVE_WASM else "pyodide")
else:
    required_commands.append("uv")
if platform.system() == "Linux" and "BonsaiViewer" in targets:
    required_commands.append("patchelf")
if "proj" in targets:
    required_commands.append("sqlite3")
if ARGS.use_ninja:
    required_commands.append("ninja")

for cmd in required_commands:
    if shutil.which(cmd) is None:
        missing_commands.append(cmd)

if missing_commands:
    raise ValueError(f"Required tools not installed or not added to PATH: {', '.join(missing_commands)}")

# identifiers for the download tool (could be less memory consuming as ints, but are more verbose as strings)
download_tool_default = download_tool_py = "py"
download_tool_git = "git"

# Create log directory and file

log_dir = Path(DEPS_DIR) / "logs"
log_dir.mkdir(parents=True, exist_ok=True)
LOG_FILE = log_dir / f"{date.today().strftime('%Y%m%d')}.log"
LOG_FILE.touch(exist_ok=True)
# Stable name to follow with `tail -F`.
latest_log = log_dir / "latest.log"
latest_log.unlink(missing_ok=True)
latest_log.symlink_to(LOG_FILE.name)
logger.info(f"using command log file '{LOG_FILE}'")

# Causing havoc in python 3.11 build
try:
    del os.environ["__PYVENV_LAUNCHER__"]
except:
    pass


def restore_env(var_name: str, old_value: str | None) -> None:
    if old_value is None:
        del os.environ[var_name]
    else:
        os.environ[var_name] = old_value


def run(cmds: Sequence[str], cwd: str | None = None, can_fail: bool = False, env: dict[str, str] | None = None) -> str:
    """
    Wraps `subprocess.Popen.communicate()` and logs the command being executed,
    sets up logging `stderr` to `LOG_FILE` (in append mode) and returns stdout
    with leading and trailing whitespace removed.
    """

    def timestamp() -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S,%f")[:-3]  # same format as logging

    def stream_reader(pipe: IO[str], collector: list[str], log_file: IO[str]) -> None:
        for line in iter(pipe.readline, ""):
            log_file.write(f"{timestamp()} {line}")
            log_file.flush()
            collector.append(line)
        pipe.close()

    logger.debug(f"running command `{' '.join(cmds)}` in directory '{cwd}'")
    stdout: list[str] = []
    stderr: list[str] = []

    # Ensure both live logs available in the log file
    # and the putput.
    with open(LOG_FILE, "a", encoding="utf-8") as log_file_handle:
        proc = sp.Popen(cmds, cwd=cwd, stdout=sp.PIPE, stderr=sp.PIPE, encoding="utf-8", env=env)
        assert proc.stdout and proc.stderr

        t_out = threading.Thread(target=stream_reader, args=(proc.stdout, stdout, log_file_handle))
        t_err = threading.Thread(target=stream_reader, args=(proc.stderr, stderr, log_file_handle))
        t_out.start()
        t_err.start()
        t_out.join()
        t_err.join()
        proc.wait()

    logger.debug(f"command returned {proc.returncode}")

    if proc.returncode != 0 and not can_fail:
        logger.error("-" * 70)
        logger.error("".join(stderr))
        logger.error("-" * 70)
        raise RuntimeError(f"Command `{' '.join(cmds)}` returned exit code {proc.returncode}")

    return "".join(stdout).strip()


# Helper functions
def fix_libtool_mac_install_names(install_dir: str) -> None:
    """Switch macOS dylibs in `install_dir/lib` from absolute to `@rpath/` install names.

    Unlike cmake or b2, autoconf/libtool always hardcodes install names
    as absolute `$prefix/lib/libX.dylib` and has no option to use relocatable
    `@rpath/libX.dylib` instead.

    This later becomes a problem, since those paths are propagated to the plugins
    and other binaries linked against them.

    To fix this, we patch install names right after dependency installation.
    Otherwise, we would need to patch every consumer (plugins, executables, other libs), which may be very tricky,
    because you first need to identify all targets to patch and then identify
    which paths are patchable and which are legit system dependencies.
    """

    class Dylib(NamedTuple):
        path: Path
        install_name: str

    def get_install_name(dylib: Path) -> str:
        # `-D` output: dylib's path, followed by its install name.
        return run(["otool", "-D", str(dylib)]).splitlines()[1].strip()

    dylibs = [Dylib(p, get_install_name(p)) for p in Path(install_dir, "lib").glob("*.dylib") if not p.is_symlink()]
    for dylib in dylibs:
        args = ["-id", f"@rpath/{dylib.path.name}"]
        # dylib may link other libs of the same package
        # (e.g. `libpcrecpp.0.dylib` -> `libpcre.1.dylib`).
        for other in dylibs:
            # `-change` is a no-op if old path is not found, so we just apply it for all libs,
            # instead of parsing `otool -L` first and doing it more precisely.
            args += ["-change", other.install_name, f"@rpath/{other.path.name}"]
        run(["install_name_tool", *args, str(dylib.path)])
        # Need to re-sign after editing Mach-O.
        run(["codesign", "--force", "--sign", "-", str(dylib.path)])


def run_autoconf(dependency_name: str, configure_args: list[str], cwd: str) -> None:
    configure_path = os.path.realpath(os.path.join(cwd, "..", "configure"))
    if not os.path.exists(configure_path):
        run(
            [bash, "./autogen.sh"], cwd=os.path.realpath(os.path.join(cwd, ".."))
        )  # only run autogen.sh in the directory it is located and use cwd to achieve that in order to not mess up things
    # Using `sh` over `bash` fixes issues with building swig
    prefix = os.path.realpath(f"{DEPS_DIR}/install/{dependency_name}")

    wasm = []
    if WASM:
        wasm.append("emconfigure")

    run(
        [
            *wasm,
            "/bin/sh",
            "../configure",
            *(["--host=wasm32"] if WASM and not any(s.startswith("--host") for s in configure_args) else []),
            *configure_args,
            f"--prefix={prefix}",
        ],
        cwd=cwd,
    )


def run_cmake(
    name: str,
    cmake_args: list[str],
    cmake_dir: str | None = None,
    cwd: str | None = None,
    native: bool = False,
) -> None:
    if cmake_dir is None:
        P = ".."
    else:
        P = cmake_dir

    wasm = []
    if WASM and not native:
        wasm.append("emcmake")

    cmake_flags: list[str] = []
    if ARGS.use_ninja:
        cmake_flags.extend(["-G", "Ninja"])
    if not native and (not WASM or not WASM_CMAKE_IS_USING_INIT_VARS):
        # For WASM we provide flags using just environment variables.
        # If we provide them using cmake vars, it will override emscripten toolchain flags.
        # Unsure if we need this in general even for non-WASM builds.
        cmake_flags.extend(
            [
                f"-DCMAKE_CXX_FLAGS='{os.environ['CXXFLAGS']}'",
                f"-DCMAKE_C_FLAGS='{os.environ['CFLAGS']}'",
            ]
        )

    if not any("BUILD_SHARED_LIBS" in f for f in cmake_args):
        cmake_flags.append(
            f"-DBUILD_SHARED_LIBS={OFF_ON[not BUILD_STATIC]}",
        )

    if not any("CMAKE_INSTALL_PREFIX" in f for f in cmake_args):
        cmake_flags.append(f"-DCMAKE_INSTALL_PREFIX={Path(DEPS_DIR) / 'install' / name}")

    if WASM and native:
        # Override emscripten cmake toolchain coming from environment variable.
        cmake_flags.append("-DCMAKE_TOOLCHAIN_FILE=")

    run(
        [
            *wasm,
            "cmake",
            P,
            *cmake_flags,
            *cmake_args,
            f"-DCMAKE_BUILD_TYPE={BUILD_CFG}",
            *([] if native else [f"-DCMAKE_SHARED_LINKER_FLAGS={os.environ['LDFLAGS']}"]),
        ],
        cwd=cwd,
    )


def cmake_build(build_dir: str, targets: Sequence[str] = ()) -> None:
    cmd = ["cmake", "--build", build_dir, "-j", str(IFCOS_NUM_BUILD_PROCS), "--verbose"]
    for t in targets:
        cmd.extend(["--target", t])
    run(cmd)


def git_clone_or_pull_repository(clone_url: str, target_dir: str, revision: str | None = None) -> None:
    """Lazily clones the `git` repository denoted by `clone_url` into
    the `target_dir` or pulls latest changes if the `target_dir` exists (naively assumes
    that a working clone exists there) and optionally checks out a revision
    `revision` after cloning or in the existing clone if `revision` is not
    `None`."""
    if not os.path.exists(target_dir):
        logger.info(f"cloning '{clone_url}' into '{target_dir}'")
        run([git, "clone", "--recursive", clone_url, target_dir])
    else:
        logger.info(f"directory '{target_dir}' already cloned. Pulling latest changes.")
        run([git, "-C", target_dir, "fetch", "--all", "--tags", "--force"])

    # detect whether we are on a branch and pull
    if run([git, "rev-parse", "--abbrev-ref", "HEAD"], cwd=target_dir) != "HEAD":
        run([git, "pull", clone_url], cwd=target_dir)

    if revision != None:
        run([git, "reset", "--hard"], cwd=target_dir)
        run([git, "fetch", "--all"], cwd=target_dir)
        run([git, "checkout", revision], cwd=target_dir)


def build_dependency(
    name: str,
    mode: Literal[
        "cmake",
        "autoconf",
        "bjam",
    ],
    build_tool_args: list[str],
    download_url: str,
    download_name: str,
    *,
    download_tool: Literal["py", "git"] = download_tool_default,
    revision: str | None = None,
    patch: list[str] | None = None,
    pre_compile_subs: Sequence[tuple[str, str, str]] = (),
    cmake_dir: str | None = None,
    cmake_native: bool = False,
) -> None:
    """Handles building of dependencies with different tools (which are
    distinguished with the `mode` argument. `build_tool_args` is expected to be
    a list which is necessary in order to not mess up quoting of compiler and
    linker flags.

    :param pre_compile_subs: A sequence of ``(fn, before, after)``
    :param cmake_native: For ``mode="cmake"``, force a native (host) build
        even when building for WASM. Needed for build-time tools like swig.
    """
    check_dir = os.path.join(DEPS_DIR, "install", name)
    if os.path.exists(check_dir):
        logger.info(f"Found existing {name}, skipping")
        return
    build_dir = os.path.join(DEPS_DIR, "build")
    if not os.path.exists(build_dir):
        os.makedirs(build_dir)

    logger.info(f"\rFetching {name}...   ")

    if download_tool == download_tool_py:
        url = os.path.join(download_url, download_name)

        download_path = os.path.join(build_dir, download_name)
        if not os.path.exists(download_path):
            for _ in range(3):
                try:
                    urlretrieve(url, os.path.join(build_dir, download_path))
                    break
                except ConnectionError as e:
                    logger.warning(f"{e} ... retrying...")
                    time.sleep(30.0)
                    continue
        else:
            logger.info(
                f"Download '{download_path}' already exists, assuming it's an undamaged download and that it has been extracted if possible, skipping"
            )
    elif download_tool == download_tool_git:
        logger.info(f"\rChecking {name}...   ")
        git_clone_or_pull_repository(download_url, target_dir=os.path.join(build_dir, download_name), revision=revision)
    else:
        assert_never(download_tool)
    download_dir = os.path.join(build_dir, download_name)

    if os.path.isdir(download_dir):
        extract_dir_name = download_name
        extract_dir = os.path.join(build_dir, extract_dir_name)
    else:
        download_tarfile_path = os.path.join(build_dir, download_name)
        if download_name.endswith(".tar.gz") or download_name.endswith(".tgz"):
            compr = "gz"
        elif download_name.endswith(".tar.bz2"):
            compr = "bz2"
        elif download_name.endswith(".tar.xz"):
            compr = "xz"
        else:
            raise RuntimeError("fix source for new download type")
        # ty: false positive bug upstream.
        download_tarfile = tarfile.open(name=download_tarfile_path, mode=f"r:{compr}")  # ty:ignore[no-matching-overload]
        # tarfile seriously doesn't have a function to retrieve the root directory more easily
        extract_dir_name = os.path.commonprefix([x for x in download_tarfile.getnames() if x != "."])
        # run([tar, "--exclude=\"*/*\"", "-tf", download_name], cwd=build_dir).strip() no longer works
        if extract_dir_name is None:
            extract_dir_name = run(
                [bash, "-c", f"tar -tf {download_name} 2> /dev/null | head -n 1 | cut -f1 -d /"], cwd=build_dir
            )
        extract_dir = os.path.join(build_dir, extract_dir_name)
        if not os.path.exists(extract_dir):
            run([tar, "-xf", download_name], cwd=build_dir)

    if patch is not None:
        for p in patch:
            patch_abs = (SCRIPT_PATH / p).absolute().__str__()
            if os.path.exists(patch_abs):
                try:
                    run(["patch", "-p1", "--batch", "--forward", "-i", patch_abs], cwd=extract_dir)
                except Exception:
                    logger.info(
                        f"Patch '{p}' failed to apply, checking if it was already applied (error above is expected then)."
                    )
                    # Assert that the patch has already been applied
                    run(["patch", "-p1", "--batch", "--reverse", "--dry-run", "-i", patch_abs], cwd=extract_dir)
            else:
                raise FileNotFoundError(patch_abs)

    if mode != "bjam":
        extract_build_dir = os.path.join(extract_dir, *([cmake_dir] if cmake_dir else []), "build")
        if os.path.exists(extract_build_dir):
            shutil.rmtree(extract_build_dir)
        os.makedirs(extract_build_dir)

        logger.info(f"\rConfiguring {name}...")
        if mode == "autoconf":
            run_autoconf(name, build_tool_args, cwd=extract_build_dir)
        elif mode == "cmake":
            run_cmake(name, build_tool_args, cwd=extract_build_dir, native=cmake_native)
        else:
            assert_never(mode)
        for fn, before, after in pre_compile_subs:
            with open(os.path.join(extract_dir, fn), "r") as f:
                s = f.read()
            s = s.replace(before, after)
            with open(os.path.join(extract_dir, fn), "w") as f:
                f.write(s)
        logger.info(f"\rBuilding {name}...   ")
        if mode == "cmake":
            cmake_build(extract_build_dir)
            logger.info(f"\rInstalling {name}... ")
            cmake_build(extract_build_dir, ["install"])
        elif mode == "autoconf":
            run([make, f"-j{IFCOS_NUM_BUILD_PROCS}", "VERBOSE=1"], cwd=extract_build_dir)
            logger.info(f"\rInstalling {name}... ")
            run([make, "install"], cwd=extract_build_dir)
            if APPLE:
                fix_libtool_mac_install_names(check_dir)
        else:
            assert_never(mode)
        logger.info(f"\rInstalled {name}     \n")
    else:  # bjam
        logger.info(f"\rConfiguring {name}...")
        run([bash, "./bootstrap.sh"], cwd=extract_dir)
        logger.info(f"\rBuilding {name}...   ")
        run(["./b2", f"-j{IFCOS_NUM_BUILD_PROCS}"] + build_tool_args, cwd=extract_dir, can_fail=WASM)
        logger.info(f"\rInstalling {name}... ")
        shutil.copytree(os.path.join(extract_dir, "boost"), os.path.join(DEPS_DIR, "install", name, "boost"))
        logger.info(f"\rInstalled {name}     \n")

    if ARGS.diskcleanup:
        shutil.rmtree(build_dir, ignore_errors=True)


def get_qt6_aqt_config() -> tuple[str, str, str]:
    if platform.system() != "Linux":
        raise ValueError("Automatic Qt6 installation with aqtinstall is only configured for Linux builds.")

    machine = platform.machine().lower()
    if machine in {"x86_64", "amd64"}:
        return "linux", "linux_gcc_64", "gcc_64"
    if machine in {"aarch64", "arm64"}:
        return "linux_arm64", "linux_gcc_arm64", "gcc_arm64"

    raise ValueError(f"Automatic Qt6 installation is not configured for architecture '{platform.machine()}'.")


def install_qt6() -> str:
    # If the caller pre-set QT_DIR (e.g. macOS CI using Homebrew-installed
    # Qt6), validate it points at a real Qt6 install and skip aqtinstall
    # entirely. The aqt download is only wired for Linux; on macOS/Windows
    # the supported flow is a pre-installed Qt6 advertised via QT_DIR.
    preset_qt_dir = os.environ.get("QT_DIR", "").strip()
    if preset_qt_dir:
        preset_qt_config = Path(preset_qt_dir) / "lib" / "cmake" / "Qt6" / "Qt6Config.cmake"
        if preset_qt_config.exists():
            logger.info(f"Using pre-set QT_DIR={preset_qt_dir}, skipping aqt install")
            return preset_qt_dir
        logger.warning(f"QT_DIR={preset_qt_dir} is set but {preset_qt_config} not found; falling through to aqtinstall")

    host, qt_arch, install_suffix = get_qt6_aqt_config()
    Dependencies.register("qt6", f"{QT6_VERSION}-{install_suffix}", use_shared_suffix=False)
    qt_install_root = Dependencies.get_install_dir("qt6")
    qt_dir = qt_install_root / QT6_VERSION / install_suffix
    os.environ["QT_DIR"] = str(qt_dir)

    qt_config = qt_dir / "lib" / "cmake" / "Qt6" / "Qt6Config.cmake"
    qt_core = qt_dir / "lib" / "libQt6Core.so.6"
    qt_svg = qt_dir / "lib" / "cmake" / "Qt6Svg" / "Qt6SvgConfig.cmake"
    if qt_config.exists() and qt_core.exists() and qt_svg.exists():
        logger.info(f"Found existing Qt6 at {qt_dir}, skipping")
        return str(qt_dir)

    os.makedirs(qt_install_root, exist_ok=True)

    # Prefer uv when available: uvx runs aqtinstall in an ephemeral env, avoiding polluting
    # any Python installation (isolated or global) with aqtinstall and its dependencies.
    # TODO: uv is now required for non-WASM builds, consider dropping the aqtinstall fallback.
    if uv_path := shutil.which("uv"):
        logger.info(f"Using uv ('{uv_path}') to run aqtinstall in an ephemeral env.")
        AQT_CMD = ["uvx", "--from", "aqtinstall", "aqt"]
    elif importlib.util.find_spec("aqt") is not None:
        AQT_CMD = [sys.executable, "-m", "aqt"]
    else:
        logger.error(
            "Could not find an existing Qt6 install, so aqtinstall is needed to fetch it automatically. "
            "Install `uv`, install the `aqtinstall` PyPI package, or set QT_DIR."
        )
        exit(1)

    run(
        AQT_CMD
        + [
            "install-qt",
            host,
            "desktop",
            QT6_VERSION,
            qt_arch,
            "-O",
            str(qt_install_root),
            # Keep the install lean by filtering archives: qtbase provides
            # Core/Gui/Widgets (and the Qt6::CorePrivate target), qtsvg provides
            # Qt6::Svg. Both are base-Qt archives, not add-on modules.
            "--archives",
            "icu",
            "qtbase",
            "qtsvg",
        ],
        # aqtinstall writes its log as `aqtinstall.log` relative to cwd. Run from
        # DEPS_DIR instead of the repo dir so it doesn't leave a stray file there.
        cwd=DEPS_DIR,
    )

    if not (qt_config.exists() and qt_core.exists() and qt_svg.exists()):
        raise RuntimeError(f"Qt6 installation did not produce a usable Qt at {qt_dir}.")

    return str(qt_dir)


cecho("Collecting dependencies:", GREEN)

ADDITIONAL_ARGS = []

if APPLE:
    ADDITIONAL_ARGS = [f"-mmacosx-version-min={TOOLSET}"] + ADDITIONAL_ARGS

# If the linker supports GC sections, set it up to reduce binary file size
# -fPIC is required for the shared libraries to work

compiler_flags = "CFLAGS", "CXXFLAGS", "LDFLAGS"

CXXFLAGS = os.environ.get("CXXFLAGS", "")
CFLAGS = os.environ.get("CFLAGS", "")
LDFLAGS = os.environ.get("LDFLAGS", "")

ADDITIONAL_ARGS_STR = " ".join(ADDITIONAL_ARGS)

CXXFLAGS_MINIMAL = f"{CXXFLAGS} {PIC} {ADDITIONAL_ARGS_STR}"
CFLAGS_MINIMAL = f"{CFLAGS} {PIC} {ADDITIONAL_ARGS_STR}"
CXXFLAGS_SHARED = CXXFLAGS_MINIMAL
CFLAGS_SHARED = CFLAGS_MINIMAL
if WASM:
    # WASM `SIDE_MODULE_` are absorbed by `emcmake` automatically.
    CXXFLAGS = CXXFLAGS_MINIMAL
    CFLAGS = CFLAGS_MINIMAL
elif sp.call([bash, "-c", "ld --gc-sections 2>&1 | grep -- --gc-sections &> /dev/null"]) != 0:
    if BUILD_STATIC:
        CXXFLAGS = f"{CXXFLAGS} {PIC} -fdata-sections -ffunction-sections -fvisibility=hidden -fvisibility-inlines-hidden {ADDITIONAL_ARGS_STR}"
        CFLAGS = f"{CFLAGS}   {PIC} -fdata-sections -ffunction-sections -fvisibility=hidden {ADDITIONAL_ARGS_STR}"
    else:
        CXXFLAGS = CXXFLAGS_SHARED
        CFLAGS = CFLAGS_SHARED
    LDFLAGS = f"{LDFLAGS}  -Wl,--gc-sections {ADDITIONAL_ARGS_STR}"
else:
    if BUILD_STATIC:
        CXXFLAGS = f"{CXXFLAGS} {PIC} -fvisibility=hidden -fvisibility-inlines-hidden {ADDITIONAL_ARGS_STR}"
        CFLAGS = f"{CFLAGS}   {PIC} -fvisibility=hidden -fvisibility-inlines-hidden {ADDITIONAL_ARGS_STR}"
    else:
        CXXFLAGS = CXXFLAGS_SHARED
        CFLAGS = CFLAGS_SHARED
    LDFLAGS = f"{LDFLAGS} {ADDITIONAL_ARGS_STR}"

if ARGS.lto:
    for f in compiler_flags:
        locals()[f] += f" -flto={IFCOS_NUM_BUILD_PROCS}"

os.environ["CXXFLAGS"] = CXXFLAGS
os.environ["CPPFLAGS"] = CXXFLAGS
os.environ["CFLAGS"] = CFLAGS
os.environ["LDFLAGS"] = LDFLAGS

# Use colors in logs to make them more readable locally.
# Output from compiler used by cmake.
os.environ["CMAKE_COLOR_DIAGNOSTICS"] = "ON"
# Output from cmake itself.
os.environ["CLICOLOR_FORCE"] = "1"

Dependency: TypeAlias = Literal[
    "manifold",
    "occt",
    "qt6",
    "pcre",
    "libxml2",
    "OpenCOLLADA",
    "json",
    "eigen",
    "swig",
    "cgal",
    "gmp",
    "mpfr",
    "zstd",
    "rocksdb",
    "boost",
    "tbb",
    "usd",
    "python",
    "proj",
]


class Dependencies:
    names: dict[Dependency, str] = {}
    runtime_dependencies: set[Dependency] = set()

    @classmethod
    def register(
        cls,
        dependency: Dependency,
        version: str,
        *,
        use_shared_suffix: bool = not BUILD_STATIC,
        bundle_as_runtime_dependency: bool = True,
        alternative_name: str | None = None,
    ) -> str:
        """Register a dependency's install directory name.

        :return: The registered install directory name.
        """
        name_prefix = alternative_name or dependency
        name = f"{name_prefix}-shared-{version}" if use_shared_suffix else f"{name_prefix}-{version}"
        cls.names[dependency] = name
        if bundle_as_runtime_dependency:
            cls.runtime_dependencies.add(dependency)
        return name

    @classmethod
    def get_install_dir(cls, dependency: Dependency) -> Path:
        return Path(DEPS_DIR) / "install" / cls.names[dependency]

    @classmethod
    def write_install_dirs_json(cls) -> None:
        install_dirs = {dependency: str(cls.get_install_dir(dependency)) for dependency in cls.runtime_dependencies}
        install_dirs_path = INSTALL_DIR / "install_dirs.json"
        install_dirs_path.write_text(json.dumps(install_dirs, indent=2))
        logger.info(f"Wrote {install_dirs_path}")
        # Development distributions also need header-only dependencies (Eigen,
        # CGAL, JSON), which deliberately do not appear in the runtime manifest.
        development_dirs = {dependency: str(cls.get_install_dir(dependency)) for dependency in cls.names}
        (INSTALL_DIR / "development_install_dirs.json").write_text(json.dumps(development_dirs, indent=2))


if "json" in targets:
    dependency_name = Dependencies.register(
        "json", JSON_VERSION, use_shared_suffix=False, bundle_as_runtime_dependency=False
    )
    build_dependency(
        name=dependency_name,
        mode="cmake",
        build_tool_args=[
            "-DJSON_BuildTests=OFF",
        ],
        download_url=f"https://github.com/nlohmann/json/releases/download/v{JSON_VERSION}",
        download_name="json.tar.xz",
    )

if "eigen" in targets:
    # We add '-install-' in the middle, so it won't be confused with git repo we used previously.
    dependency_name = Dependencies.register(
        "eigen",
        EIGEN_VERSION,
        use_shared_suffix=False,
        bundle_as_runtime_dependency=False,
        alternative_name="eigen-install",
    )
    build_dependency(
        name=dependency_name,
        mode="cmake",
        build_tool_args=[],
        download_url=f"https://gitlab.com/libeigen/eigen/-/archive/{EIGEN_VERSION}/",
        download_name=f"eigen-{EIGEN_VERSION}.tar.gz",
    )

if "pcre" in targets:
    OLD_CC, OLD_CXX = None, None
    if MAC_CROSS_COMPILE_INTEL:
        OLD_CC, OLD_CXX = os.environ.get("CC"), os.environ.get("CXX")
        os.environ["CC"] = MAC_CROSS_COMPILE_INTEL_CC
        os.environ["CXX"] = MAC_CROSS_COMPILE_INTEL_CXX
    # Keep it autoconf as OpenCOLLADA is pretty old and might break
    # if we update it's dependencies for mmore modern cmake.
    pcre_name = Dependencies.register("pcre", PCRE_VERSION)
    build_dependency(
        name=pcre_name,
        mode="autoconf",
        build_tool_args=[DISABLE_FLAG],
        download_url=f"https://downloads.sourceforge.net/project/pcre/pcre/{PCRE_VERSION}/",
        download_name=f"pcre-{PCRE_VERSION}.tar.bz2",
    )
    if MAC_CROSS_COMPILE_INTEL:
        restore_env("CC", OLD_CC)
        restore_env("CXX", OLD_CXX)

if "swig" in targets:
    dependency_name = Dependencies.register(
        "swig", SWIG_VERSION, use_shared_suffix=False, bundle_as_runtime_dependency=False
    )
    build_dependency(
        name=dependency_name,
        mode="cmake",
        build_tool_args=[
            "-DWITH_PCRE=OFF",
        ],
        download_url="https://github.com/swig/swig.git",
        download_name="swig",
        download_tool=download_tool_git,
        revision=f"v{SWIG_VERSION}",
        cmake_native=WASM,
    )

if "occ" in targets:
    occt_args: list[str] = []
    patches: list[str] = []
    occt_link_type = "Shared" if ARGS.occt_shared else "Static"
    occt_name = Dependencies.register("occt", OCCT_VERSION, use_shared_suffix=ARGS.occt_shared)
    OCCT_INSTALL_PATH = Dependencies.get_install_dir("occt")
    if OCCT_VERSION < "7.4":
        patches.append("./patches/occt/enable-exception-handling.patch")

    # Skip ExpToCasExe as we don't need it and it requires additional dependencies.
    # Before 7.7.2 ExpToCasExe is part of DataExchange, DETools doesn't exist yet.
    # Since we do need DataExchange (used for iges_serializer), we use a patch to skip only ExpToCasExe.
    if "7.7.2" > OCCT_VERSION >= "7.7":
        patches.append("./patches/occt/no_ExpToCasExe.patch")
    elif OCCT_VERSION >= "7.7.2":
        occt_args.append("-DBUILD_MODULE_DETools=OFF")

    # BRepFill_Sweep mirrors the shared ring of a swept disk at small tangent
    # discontinuities of the spine (IfcOpenShell #435, #382, #424, #468).
    patches.append("./patches/occt/sweep-ring-pcurve-reversal.patch")

    # Nearly coplanar planar faces produce section lines with metre-scale tangential
    # tolerances that the pave filler commits to vertices (#1948). Verified against 7.8.1.
    if "7.8" <= OCCT_VERSION < "7.9":
        patches.append("./patches/occt/nearly-coplanar-faces-are-tangent.patch")

    # The pave filler takes the length of an edge/face common part as a spherical
    # tolerance when pairing the new vertex with section curves, so a vertex can be
    # paved tens of mm sideways onto a neighbouring curve (#423). Verified against 7.8.1.
    if "7.8" <= OCCT_VERSION < "7.9":
        patches.append("./patches/occt/pave-filler-extended-tolerance-segment.patch")

    # UnifySameDomain never marks the first face of a same-domain group as processed, so a
    # later group can merge that face a second time; ReShape::Merge then drops the other
    # faces of the first group and opens the shell (#455). Verified against 7.8.1.
    if "7.8" <= OCCT_VERSION < "7.9":
        patches.append("./patches/occt/unifysamedomain-starter-face-processed.patch")

    if WASM:
        patches.append("./patches/occt/no_em_js.patch")
    if NATIVE_WASM:
        # Override cached CMake flags as well as flags for a fresh dependency build.
        occt_args.extend([f"-DCMAKE_CXX_FLAGS={CXXFLAGS}", f"-DCMAKE_C_FLAGS={CFLAGS}"])

    if ARGS.occt_shared:
        # Using static flags for shared builds break it
        # (e.g. `-fvisibility=hidden` hides many symbols).
        # So we temporarily override flags.
        OLD_CPP_FLAGS = os.environ["CPPFLAGS"]
        OLD_CXX_FLAGS = os.environ["CXXFLAGS"]
        OLD_C_FLAGS = os.environ["CFLAGS"]
        os.environ["CXXFLAGS"] = CXXFLAGS_SHARED
        os.environ["CPPFLAGS"] = CXXFLAGS_SHARED
        os.environ["CFLAGS"] = CFLAGS_SHARED

    build_dependency(
        name=occt_name,
        mode="cmake",
        build_tool_args=[
            # OCCT completely ignores `BUILD_SHARED_LIBS`
            # and derives it's value from `BUILD_LIBRARY_TYPE` ('Shared' by defeault).
            f"-DBUILD_LIBRARY_TYPE={occt_link_type}",
            f"-DBUILD_MODULE_Draw=0",
            f"-DBUILD_RELEASE_DISABLE_EXCEPTIONS=Off",
            # Disable xlib explicitly, as it tries to use it on Desktop Ubuntu, adding unnecessary dependency.
            f"-DUSE_XLIB=OFF",
            # Avoid building 3D Viewer.
            f"-DUSE_FREETYPE=OFF",
            f"-DUSE_OPENGL=OFF",
            f"-DUSE_GLES2=OFF",
            f"-DCMAKE_POLICY_VERSION_MINIMUM=3.5",
            *MAC_CROSS_COMPILE_INTEL_ARGS,
            *occt_args,
        ],
        download_url="https://github.com/Open-Cascade-SAS/OCCT",
        download_name="occt",
        download_tool=download_tool_git,
        patch=patches,
        revision="V" + OCCT_VERSION.replace(".", "_"),
    )

    if ARGS.occt_shared:
        restore_env("CPPFLAGS", OLD_CPP_FLAGS)
        restore_env("CXXFLAGS", OLD_CXX_FLAGS)
        restore_env("CFLAGS", OLD_C_FLAGS)

if "manifold" in targets:
    dependency_name = Dependencies.register("manifold", MANIFOLD_VERSION)
    patches = []
    if WASM:
        patches.append("./patches/manifold/install-metadata-for-emscripten.patch")
    build_dependency(
        name=dependency_name,
        mode="cmake",
        build_tool_args=[
            "-DMANIFOLD_PAR=OFF",
            "-DMANIFOLD_CROSS_SECTION=OFF",
            "-DMANIFOLD_PYBIND=OFF",
            "-DMANIFOLD_JSBIND=OFF",
            "-DMANIFOLD_CBIND=OFF",
            "-DMANIFOLD_TEST=OFF",
            "-DMANIFOLD_EXPORT=OFF",
            "-DMANIFOLD_DOWNLOADS=OFF",
            *MAC_CROSS_COMPILE_INTEL_ARGS,
        ],
        download_url="https://github.com/elalish/manifold.git",
        download_name="manifold",
        download_tool=download_tool_git,
        revision=f"v{MANIFOLD_VERSION}",
        patch=patches,
    )

if "proj" in targets:
    dependency_name = Dependencies.register("proj", PROJ_VERSION, use_shared_suffix=False)
    build_dependency(
        name=dependency_name,
        mode="cmake",
        build_tool_args=[
            "-DENABLE_TIFF=OFF",
            "-DENABLE_CURL=OFF",
            "-DBUILD_APPS=OFF",
            "-DBUILD_PROJSYNC=OFF",
            "-DBUILD_SHARED_LIBS=OFF",
            "-DBUILD_TESTING=OFF",
        ],
        download_url="https://download.osgeo.org/proj/",
        download_name=f"proj-{PROJ_VERSION}.tar.gz",
    )

if "libxml2" in targets:
    OLD_CC = ""
    if MAC_CROSS_COMPILE_INTEL:
        OLD_CC = os.environ.get("CC")
        os.environ["CC"] = MAC_CROSS_COMPILE_INTEL_CC
    build_tool_args = [
        "--without-python",
        ENABLE_FLAG,
        DISABLE_FLAG,
        "--without-zlib",
        "--without-iconv",
        "--without-lzma",
    ]
    if WASM:
        build_tool_args.append("--without-threads")
    libxml2_name = Dependencies.register("libxml2", LIBXML2_VERSION)
    build_dependency(
        libxml2_name,
        "autoconf",
        build_tool_args=build_tool_args,
        download_url=f"https://download.gnome.org/sources/libxml2/{'.'.join(LIBXML2_VERSION.split('.')[0:2])}/",
        download_name=f"libxml2-{LIBXML2_VERSION}.tar.xz",
    )
    if MAC_CROSS_COMPILE_INTEL:
        if OLD_CC is None:
            del os.environ["CC"]
        else:
            os.environ["CC"] = OLD_CC

if "OpenCOLLADA" in targets:
    patches = ["./patches/opencollada/pr622_and_disable_subdirs.patch"]

    # OpenCOLLADAConfig.cmake.in hardcodes shared-lib targets on Unix regardless of
    # whether shared libs were actually built. We make it follow `USE_SHARED` instead.
    patches.append("./patches/opencollada/config_select_libs_by_use_shared.patch")
    patches.append("./patches/opencollada/remove_tr1.patch")

    opencollada_name = Dependencies.register("OpenCOLLADA", OPENCOLLADA_VERSION)
    build_dependency(
        opencollada_name,
        "cmake",
        build_tool_args=[
            f"-DLIBXML2_INCLUDE_DIR={Dependencies.get_install_dir('libxml2')}/include/libxml2",
            f"-DLIBXML2_LIBRARIES={Dependencies.get_install_dir('libxml2')}/lib/libxml2.{LIBRARY_EXT}",
            f"-DPCRE_INCLUDE_DIR={Dependencies.get_install_dir('pcre')}/include",
            f"-DPCRE_PCREPOSIX_LIBRARY={Dependencies.get_install_dir('pcre')}/lib/libpcreposix.{LIBRARY_EXT}",
            f"-DPCRE_PCRE_LIBRARY={Dependencies.get_install_dir('pcre')}/lib/libpcre.{LIBRARY_EXT}",
            # OpenCOLLADA is ancient at this point and allows cmake 2.6+, which results in error in cmake 4.
            f"-DCMAKE_POLICY_VERSION_MINIMUM=3.5",
            f"-DUSE_STATIC={OFF_ON[BUILD_STATIC]}",
            f"-DUSE_SHARED={OFF_ON[not BUILD_STATIC]}",
            *MAC_CROSS_COMPILE_INTEL_ARGS,
        ],
        download_url="https://github.com/KhronosGroup/OpenCOLLADA.git",
        download_name="OpenCOLLADA",
        download_tool=download_tool_git,
        patch=patches,
        revision=OPENCOLLADA_VERSION,
    )


PYTHON_INSTALL_DIRS: dict[str, Path] = {}
"""Python version -> install dir."""

if "python" in targets and not USE_CURRENT_PYTHON_VERSION and not WASM:
    # Use build dir to avoid pushing Python installations to `build-outputs`.
    # Not using `DEPS_DIR / 'build'`, because it gets cleaned up during `--diskcleanup`.
    UV_PYTHON_INSTALL_DIR = Path(DEPS_DIR) / "uv-python"
    # Provide `UV_PYTHON_INSTALL_DIR` to avoid polluting global uv installation.
    uv_env = os.environ | {"UV_PYTHON_INSTALL_DIR": str(UV_PYTHON_INSTALL_DIR)}

    for PYTHON_VERSION in PYTHON_VERSIONS:
        python_request = f"cpython-{PYTHON_VERSION}-macos-x86_64" if MAC_CROSS_COMPILE_INTEL else PYTHON_VERSION

        logger.info(f"\rInstalling Python {PYTHON_VERSION} with uv...")
        # `--no-bin` - skip installing Python to `~/.local/bin`.
        run(["uv", "python", "install", "--no-bin", python_request], env=uv_env)
        python_executable = Path(run(["uv", "python", "find", "--managed-python", python_request], env=uv_env))
        PYTHON_INSTALL_DIRS[PYTHON_VERSION] = python_executable.parent.parent

if "boost" in targets:
    BOOST_LOCATION = f"https://github.com/boostorg/boost/releases/download/boost-{BOOST_VERSION}/"
    str_concat = lambda prefix: lambda postfix: "" if postfix.strip() == "" else "=".join((prefix, postfix.strip()))
    toolset = []
    if WASM:
        toolset.append("toolset=emscripten")
    # TODO: drop `boost_alternative_name` on next BOOST_VERSION bump, it's only needed to force rebuild cache.
    boost_alternative_name = "boost-disable-icu" if BUILD_SHARED and BOOST_VERSION == "1.86.0" else None
    boost_name = Dependencies.register("boost", BOOST_VERSION, alternative_name=boost_alternative_name)
    build_dependency(
        boost_name,
        mode="bjam",
        build_tool_args=[
            f"--stagedir={Dependencies.get_install_dir('boost')}",
            "--with-program_options",
            "--with-regex",
            "--with-iostreams",
            # By default boost will keep ICU enabled, if it manages to find dev ICU dev package on the system.
            # Which then creates issues when during our executables packaging.
            # E.g. it ends up linking system's `libicudata.so.67`, so then we need to somehow detect and bundle
            # along the `libboost_regex.so`. So since we don't use it, better just skip it.
            "--disable-icu",
            f"link={'static' if BUILD_STATIC else 'shared'}",
            *toolset,
            *map(str_concat("cxxflags"), CXXFLAGS.strip().split(" ")),
            *map(str_concat("linkflags"), LDFLAGS.strip().split(" ")),
            "stage",
            "-s",
            "NO_BZIP2=1",
            *MAC_CROSS_COMPILE_INTEL_BJAM_ARGS,
        ],
        download_url=BOOST_LOCATION,
        # don't remember what this is, but fail on 1.86
        # patch="./patches/boost/boostorg_regex_62.patch",
        download_name=f"boost-{BOOST_VERSION}-b2-nodocs.tar.gz",
    )
    if WASM:
        # only supported on nix for now
        run(
            ("find", ".", "-name", "*.bc", "-exec", "bash", "-c", "emar q ${1%.bc}.a $1", "bash", "{}", ";"),
            cwd=f"{Dependencies.get_install_dir('boost')}/lib",
        )

if "cgal" in targets:
    gmp_args: list[str] = []
    mpfr_args: list[str] = []

    OLD_HOST_CC = None
    if WASM:
        if APPLE:
            # Override `HOST_CC`, otherwise `emcc` will try to use it's own `clang` which can only build
            # wasm executables and build will fail.
            os.environ["HOST_CC"] = "clang"
        # Disable assembly, otherwise `emcc -c conftest.s` will crash due to assembly mismatch.
        gmp_args.extend(("--disable-assembly", "--enable-cxx"))
        mpfr_args.extend(("--host", "none"))
    elif "x86" in arch:
        gmp_args.append("--enable-fat")  # See issues #7458 #7556

    OLD_CC = None
    if MAC_CROSS_COMPILE_INTEL:
        OLD_CC = os.environ.get("CC")
        # Otherwise it's using arm64 `gcc` and fails to build gmp.
        os.environ["CC"] = MAC_CROSS_COMPILE_INTEL_CC
        gmp_args.extend(MAC_CROSS_COMPILE_INTEL_AUTOCONF_HOST_ARGS)

    # Fixes configure failing to find a working compiler under GCC 15's default -std=gnu23.
    # Issue presumably will be resolved in any next gmp version, but currently the last one is 6.3.0.
    # Patch is just applying fix from upstream meantion below:
    # https://gmplib.org/list-archives/gmp-bugs/2025-February/005561.html
    gmp_patches = ["./patches/gmp/001-fix-std23.patch"]
    if GMP_VERSION != "6.3.0":
        raise Exception(f"GMP_VERSION changed to {GMP_VERSION}, check whether {gmp_patches} is still needed.")

    gmp_name = Dependencies.register("gmp", GMP_VERSION)
    build_dependency(
        name=gmp_name,
        mode="autoconf",
        build_tool_args=[ENABLE_FLAG, DISABLE_FLAG, "--with-pic", *gmp_args],
        pre_compile_subs=([("build/config.h", "HAVE_OBSTACK_VPRINTF 1", "HAVE_OBSTACK_VPRINTF 0")] if WASM else []),
        patch=gmp_patches,
        # Alternative mirrors:
        # - ftpmirror.gnu.org
        # - ftp.gnu.org
        download_url="https://mirrors.kernel.org/gnu/gmp/",
        download_name=f"gmp-{GMP_VERSION}.tar.bz2",
    )

    if WASM and APPLE:
        restore_env("HOST_CC", OLD_HOST_CC)

    mpfr_name = Dependencies.register("mpfr", MPFR_VERSION)
    build_dependency(
        name=mpfr_name,
        mode="autoconf",
        build_tool_args=[
            ENABLE_FLAG,
            DISABLE_FLAG,
            *mpfr_args,
            f"--with-gmp={Dependencies.get_install_dir('gmp')}",
        ],
        download_url=f"http://www.mpfr.org/mpfr-{MPFR_VERSION}/",
        download_name=f"mpfr-{MPFR_VERSION}.tar.bz2",
    )

    if MAC_CROSS_COMPILE_INTEL:
        restore_env("CC", OLD_CC)

    # CGAL itself is header-only, but we keep `-shared-`,
    # because it's shared dependencies might sneak in to the cmake configs.
    cgal_name = Dependencies.register("cgal", CGAL_VERSION, bundle_as_runtime_dependency=False)
    build_dependency(
        name=cgal_name,
        mode="cmake",
        build_tool_args=[],
        download_url="https://github.com/CGAL/cgal.git",
        download_name="cgal",
        download_tool=download_tool_git,
        revision=CGAL_VERSION,
    )

if "usd" in targets:
    tbb_name = Dependencies.register("tbb", TBB_VERSION)
    build_dependency(
        name=tbb_name,
        mode="cmake",
        build_tool_args=[
            f"-DTBB_TEST=OFF",
        ],
        download_url="https://github.com/oneapi-src/oneTBB",
        download_name="oneTBB",
        download_tool=download_tool_git,
        revision=f"v{TBB_VERSION}",
    )

    usd_name = Dependencies.register("usd", USD_VERSION)
    build_dependency(
        name=usd_name,
        mode="cmake",
        build_tool_args=[
            f"-DBOOST_ROOT={Dependencies.get_install_dir('boost')}",
            f"-DTBB_ROOT_DIR={Dependencies.get_install_dir('tbb')}",
            f"-DPXR_ENABLE_PYTHON_SUPPORT=FALSE",
            f"-DPXR_ENABLE_GL_SUPPORT=FALSE",
            f"-DPXR_BUILD_IMAGING=FALSE",
            f"-DPXR_BUILD_TUTORIALS=FALSE",
            f"-DPXR_BUILD_EXAMPLES=FALSE",
            f"-DPXR_BUILD_USD_TOOLS=FALSE",
            f"-DPXR_BUILD_TESTS=FALSE",
        ],
        download_url="https://github.com/PixarAnimationStudios/USD",
        download_name="USD",
        download_tool=download_tool_git,
        revision=f"v{USD_VERSION}",
    )

if "zstd" in targets:
    zstd_name = Dependencies.register("zstd", ZSTD_VERSION, use_shared_suffix=False)
    build_dependency(
        name=zstd_name,
        mode="cmake",
        build_tool_args=[
            # `ZSTD_BUILD_STATIC` and `ZSTD_BUILD_SHARED` are used to decide
            # whether to built static variant or shared.
            # `BUILD_SHARED_LIBS` is only used whether `libzstd` exported cmake target
            # will be linking against `libzstd_shared` or `libzstd_static`.
            f"-DZSTD_BUILD_STATIC=ON",
            f"-DZSTD_BUILD_SHARED=OFF",
            f"-DCMAKE_INSTALL_LIBDIR=lib",
            f"-DZSTD_BUILD_PROGRAMS=OFF",
            *MAC_CROSS_COMPILE_INTEL_ARGS,
        ],
        cmake_dir="build/cmake/",
        download_url="https://github.com/facebook/zstd",
        download_name="zstd",
        download_tool=download_tool_git,
        revision=f"v{ZSTD_VERSION}",
    )

if "rocksdb" in targets:
    rocksdb_name = Dependencies.register("rocksdb", ROCKSDB_VERSION, use_shared_suffix=False)
    build_dependency(
        name=rocksdb_name,
        mode="cmake",
        build_tool_args=[
            f"-DFAIL_ON_WARNINGS=Off",
            f"-DWITH_TESTS=OFF",
            f"-DWITH_TOOLS=OFF",
            f"-DWITH_GFLAGS=OFF",
            f"-DWITH_BENCHMARK_TOOLS=OFF",
            f"-DWITH_CORE_TOOLS=OFF",
            f"-DWITH_TRACE_TOOLS=OFF",
            # rocksdb always builds its static lib regardless of this option,
            # it just adds an additional shared build.
            # `BUILD_SHARED_LIBS` is ignored.
            f"-DROCKSDB_BUILD_SHARED=Off",
            f"-DCMAKE_POSITION_INDEPENDENT_CODE=On",
            f"-DUSE_RTTI=On",
            f"-DWITH_ZSTD=On",
            f"-DPORTABLE=1",
            f"-DCMAKE_PREFIX_PATH={Dependencies.get_install_dir('zstd')}",
            *MAC_CROSS_COMPILE_INTEL_ARGS,
        ],
        download_url="https://github.com/facebook/rocksdb",
        download_name="rocksdb",
        download_tool=download_tool_git,
        revision=f"v{ROCKSDB_VERSION}",
    )

if "qt6" in targets:
    install_qt6()

cecho("Building IfcOpenShell:", GREEN)

IFCOS_DIR = os.path.join(DEPS_DIR, "build", "ifcopenshell")
if not is_on_off(os.getenv("NO_CLEAN"), default=False):
    if os.path.exists(IFCOS_DIR):
        shutil.rmtree(IFCOS_DIR)
os.makedirs(IFCOS_DIR, exist_ok=True)
ifcos_build_dir = os.path.join(IFCOS_DIR, "build")
os.makedirs(ifcos_build_dir, exist_ok=True)


cmake_args = [
    "-DUSE_MMAP=OFF",
    f"-DBUILD_EXAMPLES={OFF_ON[ARGS.build_examples]}",
    "-DBUILD_SHARED_LIBS=" + OFF_ON[not WASM],
    "-DGLTF_SUPPORT=ON",
    "-DBoost_NO_BOOST_CMAKE=On",
    "-DCREATE_BUNDLE=On",
    "-DADD_COMMIT_SHA=" + OFF_ON[ADD_COMMIT_SHA],
    "-DVERSION_OVERRIDE=" + OFF_ON[ADD_COMMIT_SHA],
    *MAC_CROSS_COMPILE_INTEL_ARGS,
]
"""Default CMake args to use for all CMake configs."""
cmake_args_prefix_path: list[str] = []
if "boost" in targets:
    cmake_args_prefix_path.append(str(Dependencies.get_install_dir("boost")))
if "eigen" in targets:
    cmake_args_prefix_path.append(str(Dependencies.get_install_dir("eigen")))
if "json" in targets:
    cmake_args_prefix_path.append(str(Dependencies.get_install_dir("json")))


def get_cmake_args_prefix_path(additional_paths: Sequence[str] = ()) -> list[str]:
    args_prefix_path = cmake_args_prefix_path.copy()
    args_prefix_path.extend(additional_paths)
    prefix_path = ";".join(args_prefix_path)
    if WASM:
        # `emcmake` is disabling search in PATH, so we provide root paths instead.
        # Provide '/' to PATH, so it will be combined with provided root paths,
        # otherwise, depending on environment, it might not search the root path itself.
        return [f"-DCMAKE_FIND_ROOT_PATH={prefix_path}", "-DCMAKE_PREFIX_PATH=//"]
    else:
        return [f"-DCMAKE_PREFIX_PATH={prefix_path}"]


if WASM:
    # Boost is built by the build script so should not be found
    # inside of the sysroot set by the emscriptem toolchain
    cmake_args.append("-DWASM_BUILD=On")

extra_cmake_args = os.environ.get("IFCOS_CMAKE_ARGS")
if extra_cmake_args:
    cmake_args.extend(extra_cmake_args.split())

if ARGS.schemas:
    cmake_args.append(f"-DSCHEMA_VERSIONS={ARGS.schemas}")
else:
    cmake_args.append("-DBUILD_ONLY_COMMON_SCHEMAS=ON")

if "cgal" in targets:
    cmake_args.append("-DWITH_CGAL=On")
    cmake_args_prefix_path.append(str(Dependencies.get_install_dir("cgal")))
    cmake_args_prefix_path.append(str(Dependencies.get_install_dir("gmp")))
    cmake_args_prefix_path.append(str(Dependencies.get_install_dir("mpfr")))
    cmake_args.append(f"-DCGAL_WITH_GMPXX=Off")

if "occ" in targets:
    cmake_args_prefix_path.append(str(OCCT_INSTALL_PATH))
    cmake_args.append("-DWITH_OPENCASCADE=On")

if "manifold" in targets:
    cmake_args_prefix_path.append(str(Dependencies.get_install_dir("manifold")))
    cmake_args.append("-DWITH_MANIFOLD=On")

if "proj" in targets:
    cmake_args_prefix_path.append(str(Dependencies.get_install_dir("proj")))
    cmake_args.append("-DWITH_PROJ=ON")

if "OpenCOLLADA" in targets:
    # pcre is a dependency of OpenCOLLADA, but since we `find_package`,
    # we don't need to add it explicitly here as cmake will find it from the config.
    cmake_args_prefix_path.append(str(Dependencies.get_install_dir("OpenCOLLADA")))
else:
    cmake_args.extend(
        [
            f"-DCOLLADA_SUPPORT=Off",
        ]
    )

if "libxml2" in targets:
    cmake_args_prefix_path.append(str(Dependencies.get_install_dir("libxml2")))

if "usd" in targets:
    cmake_args.append("-DUSD_SUPPORT=ON")
    cmake_args_prefix_path.extend(
        [
            str(Dependencies.get_install_dir("tbb")),
            str(Dependencies.get_install_dir("usd")),
        ]
    )

if "rocksdb" in targets:
    cmake_args.extend(
        [
            f"-DWITH_ROCKSDB=On",
            f"-DWITH_ZSTD=On",
        ]
    )
    cmake_args_prefix_path.extend(
        [
            str(Dependencies.get_install_dir("rocksdb")),
            str(Dependencies.get_install_dir("zstd")),
        ]
    )

if "swig" in targets:
    # `cmake_args_prefix_path` won't work on wasm
    # because `find_program` in emscripten toolchain don't use `find_root_path`.
    # As a workaround we provide executable path directly on all platforms.
    cmake_args.append(f"-DSWIG_EXECUTABLE={Dependencies.get_install_dir('swig')}/bin/swig")
    # Dependency caches can be unpacked under a different workspace prefix.
    # SWIG otherwise searches the absolute library path baked into its binary.
    swig_lib = Dependencies.get_install_dir("swig") / "share" / "swig" / SWIG_VERSION
    os.environ["SWIG_LIB"] = str(swig_lib)
    cmake_args.append(f"-DSWIG_DIR={swig_lib}")

if os.environ.get("QT_DIR"):
    cmake_args_prefix_path.append(os.environ["QT_DIR"])

IFCOPENSHELL_INSTALL_PATH = f"{DEPS_DIR}/install/ifcopenshell"
ifcos_build_args = [
    f"-DBUILD_IFCGEOM={OFF_ON['IfcGeom' in targets]}",
    f"-DBUILD_GEOMSERVER={OFF_ON['IfcGeomServer' in targets]}",
    f"-DBUILD_CONVERT={OFF_ON['IfcConvert' in targets]}",
    f"-DBUILD_BONSAIVIEWER={OFF_ON['BonsaiViewer' in targets]}",
    "-DUSE_CCACHE=ON",
    # On macOS macdeployqt embeds Qt into the .app bundle, `package-zip-archives` relies on it.
    # Elsewhere it's disabled since Qt deploy installs everything to `lib`, making it hard to filter out
    # libs not needed for the Python wrapper. Qt is staged by `package-zip-archives` itself instead.
    f"-DIFCOPENSHELL_DEPLOY_QT_RUNTIME={OFF_ON[APPLE]}",
]

ld_library_paths = [
    # E.g. Debian.
    f"{IFCOPENSHELL_INSTALL_PATH}/lib",
    # E.g. Rocky.
    f"{IFCOPENSHELL_INSTALL_PATH}/lib64",
]
if ARGS.occt_shared and "occ" in targets:
    ld_library_paths.append(f"{OCCT_INSTALL_PATH}/lib")
if ARGS.shared and "boost" in targets:
    ld_library_paths.append(f"{Dependencies.get_install_dir('boost')}/lib")

if not WASM and (
    "BonsaiViewer" in targets
    or not explicit_targets
    or {"IfcGeom", "IfcConvert", "IfcGeomServer", "BonsaiViewer"} & set(explicit_targets)
):
    logger.info("\rConfiguring executables...")

    exec_args = [
        *ifcos_build_args,
        f"-DBUILD_IFCPYTHON=OFF",
        "-DIFOPSH_SAFE_INSTANCE=" + OFF_ON[not ARGS.split_instance_builds],
    ]

    run_cmake(
        "ifcopenshell",
        exec_args + cmake_args + get_cmake_args_prefix_path(),
        cmake_dir=CMAKE_DIR,
        cwd=ifcos_build_dir,
    )

    logger.info("\rBuilding executables...   ")

    cmake_build(ifcos_build_dir)
    cmake_build(ifcos_build_dir, ["install/strip" if BUILD_CFG == "Release" else "install"])

    def test_examples() -> None:
        cecho("Running examples...", GREEN)
        examples_bin_dir = Path(DEPS_DIR) / "install" / "ifcopenshell" / "bin"

        examples_env = os.environ.copy()
        examples_env[LIBRARY_PATH_ENV_VAR] = os.pathsep.join(ld_library_paths)

        examples: dict[tuple[str, ...], str | None] = {
            ("./IfcOpenHouse",): "IfcOpenHouse.ifc",
            ("./IfcParseExamples", "IfcOpenHouse.ifc"): None,
            ("./IfcAdvancedHouse",): "IfcAdvancedHouse.ifc",
        }
        # Only for ifc4x3 schema.
        if (examples_bin_dir / "IfcAlignment").is_file():
            examples[("./IfcAlignment",)] = "FHWA_Bridge_Geometry_Alignment_Example.ifc"
            examples[("./IfcSimplifiedAlignment",)] = "FHWA_Bridge_Geometry_Alignment_Example_Simplified.ifc"

        produced_files: set[str] = set()
        try:
            for cmd, expected_file in examples.items():
                run(cmd, cwd=str(examples_bin_dir), env=examples_env)
                if expected_file is None:
                    continue
                if not (examples_bin_dir / expected_file).is_file():
                    raise RuntimeError(f"Example `{' '.join(cmd)}` did not produce expected file '{expected_file}'.")
                produced_files.add(expected_file)
        finally:
            for produced_file in produced_files:
                (examples_bin_dir / produced_file).unlink(missing_ok=True)

    if ARGS.build_examples:
        test_examples()

if "IfcOpenShell-Python" in targets:
    wrapper_ldflags = ""
    if APPLE:
        # On OSX the actual Python library is not linked against.
        wrapper_ldflags = "-Wl,-undefined,dynamic_lookup"

    def compile_python_wrapper(
        python_version: str,
        python_include: str | None = None,
        python_executable: str | None = None,
        python_path: Path | None = None,
        *,
        package_install_dir: Path,
    ) -> Path:
        """
        :param package_install_dir: Directory to install `ifcopenshell` package to (site-packages equivalent).
        :return: Path to module dir.
        """
        assert bool(python_path) ^ bool(python_include)

        logger.info(f"\rConfiguring python {python_version} wrapper...")

        if python_path:
            # We couldn't just prefix PATH and have to provide all variables explicitly,
            # see ifcwrap/cmake for the details.
            python_executable = (Path(python_path) / "bin" / "python3").__str__()
            python_include = run(
                [
                    python_executable,
                    "-c",
                    "import sysconfig; print(sysconfig.get_config_var('INCLUDEPY'))",
                ]
            )

        assert python_include
        wrapper_build_dir = ifcos_build_dir + "-python" if ARGS.split_instance_builds and not WASM else ifcos_build_dir
        os.makedirs(wrapper_build_dir, exist_ok=True)
        wrapper_args = ["-DBUILD_IFCPYTHON=ON", "-DIFOPSH_SAFE_INSTANCE=ON"]
        if ARGS.split_instance_builds and not WASM:
            wrapper_args += [
                "-DBUILD_CONVERT=OFF",
                "-DBUILD_GEOMSERVER=OFF",
                "-DBUILD_BONSAIVIEWER=OFF",
                "-DBUILD_EXAMPLES=OFF",
            ]
        old_ldflags = os.environ["LDFLAGS"]
        if wrapper_ldflags:
            os.environ["LDFLAGS"] = f"{old_ldflags} {wrapper_ldflags}"

        try:
            run_cmake(
                "ifcopenshell",
                ifcos_build_args
                + cmake_args
                + wrapper_args
                + get_cmake_args_prefix_path()
                + [
                    *([f"-DPYTHON_EXECUTABLE={python_executable}"] if python_executable else []),
                    f"-DPYTHON_MODULE_INSTALL_DIR={package_install_dir}",
                    f"-DPYTHON_INCLUDE_DIR={python_include}",
                    f"-DCMAKE_INSTALL_PREFIX={DEPS_DIR}/install/ifcopenshell/tmp",
                ],
                cmake_dir=CMAKE_DIR,
                cwd=wrapper_build_dir,
            )
        finally:
            os.environ["LDFLAGS"] = old_ldflags

        logger.info(f"\rBuilding python {python_version} wrapper...   ")

        cmake_build(wrapper_build_dir, ["ifcopenshell_wrapper"])
        if ARGS.use_ninja:
            cmake_build(wrapper_build_dir, ["ifcwrap/install"])
        else:
            run([make, "install"], cwd=os.path.join(wrapper_build_dir, "ifcwrap"))

        module_dir = package_install_dir / "ifcopenshell"
        if not WASM:
            assert python_executable

            if not APPLE:
                if BUILD_CFG == "Release":
                    for so in glob.glob(os.path.join(module_dir, "*.so")):
                        if WASM:
                            # TODO: dead code, still can be useful?
                            run(["wasm-strip", so, "-k", "dylink.0"])
                        elif os.path.basename(so).startswith("_ifcopenshell_wrapper"):
                            # TODO: This symbol name depends on the Python version?
                            run([strip, "-s", "-K", "PyInit__ifcopenshell_wrapper", so], cwd=str(module_dir))
                        else:
                            run([strip, "--strip-unneeded", so], cwd=str(module_dir))

            # Verify the installed wrapper can be imported,
            # without installing dependencies in the target Python.
            env = os.environ | {
                LIBRARY_PATH_ENV_VAR: os.pathsep.join(
                    ld_library_paths[2:] if ARGS.split_instance_builds else ld_library_paths
                ),
                "PYTHONPATH": str(package_install_dir),
            }
            # fmt: off
            run(
                [
                    "uv", "run", "--no-project", "--python", python_executable,
                    "--with", "numpy",
                    "--with", "typing_extensions",
                    "python", "-c", "import ifcopenshell",
                ],
                env=env,
            )
            # fmt: on

        return module_dir

    if WASM:
        compile_python_wrapper(
            run(["pyodide", "config", "get", "python_version"]),
            run(["pyodide", "config", "get", "python_include_dir"]),
            # Needed because pyodide is expecting setup.py to be in the root.
            package_install_dir=REPO_PATH,
        )
        # Copy setup.py where pyodide build system expects it.
        shutil.copy(REPO_PATH / "pyodide" / "setup.py", REPO_PATH)
        # Empty pyproject so it's contents won't affect the resulting wheel
        # otherwise the wheel will use version and dependencies from toml, not setup.py.
        (REPO_PATH / "pyproject.toml").write_text("")

    elif USE_CURRENT_PYTHON_VERSION:
        python_info = sysconfig.get_paths()
        if PYTHON_USER_SITE:
            assert site.USER_SITE
            package_install_dir = Path(site.USER_SITE)
        else:
            package_install_dir = Path(python_info["platlib"])
        compile_python_wrapper(
            platform.python_version(),
            python_info["include"],
            sys.executable,
            package_install_dir=package_install_dir,
        )
    else:
        for python_version in PYTHON_VERSIONS:
            python_path = PYTHON_INSTALL_DIRS[python_version]
            # Install to a staging dir, so the wrapper won't end up in the Python installation.
            package_install_dir = Path(DEPS_DIR) / "install" / "ifcopenshell" / "tmp" / f"python-{python_version}"
            if package_install_dir.exists():
                shutil.rmtree(package_install_dir)
            module_dir = compile_python_wrapper(
                python_version, python_path=python_path, package_install_dir=package_install_dir
            )
            # Not sure why, but added after reading this in the logs
            # cp: /Users/runner/work/IfcOpenShell/IfcOpenShell/build/Darwin/x86_64/10.15/install/ifcopenshell/python-3.9.11: No such file or directory
            # D'oh this was just due to a missing f-string f but doesn't hurt to keep it in.
            dest = Path(DEPS_DIR) / "install" / "ifcopenshell" / f"python-{python_version}"
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                shutil.rmtree(dest)
            shutil.move(module_dir, dest)

if NATIVE_WASM:
    logger.info("\rConfiguring standalone WASM targets...")
    run_cmake(
        "ifcopenshell",
        ifcos_build_args
        + [
            # The standalone targets are driven by the generated C API, not SWIG.
            "-DBUILD_IFCAPI=ON",
            "-DBUILD_IFCPYTHON=OFF",
            # WASM builds always regenerate the C API, which needs the `clang`
            # bindings, so the discovery has to run in this interpreter.
            f"-DPYTHON_EXECUTABLE={sys.executable}",
            # `WASM_BUILD` defaults these to off; the standalone build enables all kernels.
            "-DWITH_OPENCASCADE=ON",
            "-DWITH_CGAL=ON",
            "-DWITH_MANIFOLD=ON",
        ]
        + cmake_args
        + get_cmake_args_prefix_path(),
        cmake_dir=CMAKE_DIR,
        cwd=ifcos_build_dir,
    )

    logger.info("\rBuilding wasm modules...   ")
    cmake_build(ifcos_build_dir, ["ifcopenshell_wasm", "ifcopenshell_wasm_node"])

Dependencies.write_install_dirs_json()

logger.info("\rBuilt IfcOpenShell...\n\n")
