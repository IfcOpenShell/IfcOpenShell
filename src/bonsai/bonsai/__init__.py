# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2020, 2021 Dion Moult <dion@thinkmoult.com>
#
# This file is part of Bonsai.
#
# Bonsai is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Bonsai is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Bonsai.  If not, see <http://www.gnu.org/licenses/>.

import sys

# Ensure we don't try to import bpy or bonsai.bim
# to support running core tests.
# We assume if bpy was never loaded in current python session
# then we're not in Blender. It's still possible to use
# bpy in core and core tests for annotations using TYPE_CHECKING.
IN_BLENDER = sys.modules.get("bpy", None)
if IN_BLENDER:
    import bpy

# This file is executed twice - first as a bonsai-extension
# and then as a bonsai-package.
IN_PACKAGE = __package__ == "bonsai"

import platform
import re
import traceback
import webbrowser
from collections import deque
from pathlib import Path
from typing import TYPE_CHECKING, Any, Union

last_commit_hash = "8888888"
last_commit_date = "9999999"
last_git_branch = "7777777"


def get_last_commit_hash() -> Union[str, None]:
    # Using this weird way to write 8888888,
    # so makefile won't accidentally replace it here
    # we'll be able to distinguish commit hash from placeholder value.
    if last_commit_hash == str(8_888888):
        return None
    return last_commit_hash[:7]


def get_last_commit_date() -> Union[str, None]:
    if last_commit_date == str(9_999999):
        return None
    return last_commit_date


def get_git_branch() -> Union[str, None]:
    # Using this weird way to write 7777777,
    # so makefile won't accidentally replace it here
    # we'll be able to distinguish branch from placeholder value.
    if last_git_branch == str(7_777777):
        return None
    return last_git_branch


# Accessed from bonsai extension:
bbim_semver: dict[str, Any] = {}

# Accessed from bonsai dependency:
last_error = None
last_actions: deque = deque(maxlen=20)
FIRST_INSTALLED_BBIM_VERSION: Union[str, None] = None
REINSTALLED_BBIM_VERSION: Union[str, None] = None
REGISTERED_BBIM_PACKAGE: str


def is_registering() -> bool:
    """
    During addon registration ``bpy.context`` and ``bpy.data`` are restricted
    and you can't access their properties.
    """
    import bpy

    if TYPE_CHECKING or bpy.app.version >= (5, 0, 0):
        import _bpy_restrict_state as bpy_restrict_state
    else:
        import bpy_restrict_state

    return isinstance(bpy.context, bpy_restrict_state._RestrictContext)


def initialize_bbim_semver():
    """Initialize `bbim_semver` dictionary.

    Blender doesn't seem to store a full extension version (only major-minor-patch)
    in `addon_utils.modules()->bl_info['version']`,
    therefore we just parse it from .toml.
    """
    import tomllib

    toml_path = Path(__file__).parent / "blender_manifest.toml"
    with open(toml_path, "rb") as f:
        manifest = tomllib.load(f)
    semver_pattern = r"^(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)(?:-(?P<prerelease>(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?(?:\+(?P<buildmetadata>[0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
    version_str = manifest["version"]
    re_version = re.match(semver_pattern, version_str)
    assert re_version
    global bbim_semver
    bbim_semver = re_version.groupdict()
    bbim_semver["version"] = version_str


def get_site_packages_path() -> Path:
    """Folder Blender installs extension wheels into."""
    import bpy

    py_version = sys.version_info
    return (
        Path(bpy.utils.user_resource("EXTENSIONS"))
        / ".local"
        / "lib"
        / f"python{py_version.major}.{py_version.minor}"
        / "site-packages"
    )


# Same names as the symlinks made by scripts/dev_environment.py, excluding Bonsai itself.
DEV_LINKED_PACKAGES = (
    "ifcopenshell",
    "ifccsv.py",
    "ifcdiff.py",
    "bsdd.py",
    "bcf",
    "ifc4d",
    "ifc5d",
    "ifccityjson",
    "ifcclash",
    "ifcpatch",
    "ifctester",
    "ifcfm",
)


def get_dev_environment_info() -> str:
    """Report whether the symlinks made by scripts/dev_environment.py are all in place.

    Blender's wheel manager reinstalls every extension wheel whenever the set of enabled
    extensions changes, replacing those symlinks with packaged copies. The extension's
    `__init__.py` survives, so Bonsai keeps loading - but runs release code, not the repo.
    """
    package_name = __name__.rsplit(".", 1)[-1]
    extension = next(
        (m for name, m in sys.modules.items() if name.startswith("bl_ext.") and name.endswith(f".{package_name}")),
        None,
    )
    site_packages = get_site_packages_path()
    paths = [site_packages / package_name] + [site_packages / name for name in DEV_LINKED_PACKAGES]
    if extension and extension.__file__:
        paths.insert(0, Path(extension.__file__))

    repos: dict[str, Path] = {}
    not_linked: list[str] = []
    broken: list[str] = []
    for path in paths:
        label = path.name if path.name != "__init__.py" else f"{path.parent.name} extension"
        if not path.is_symlink():
            not_linked.append(label)
            continue
        if not path.exists():
            broken.append(label)
            continue
        target = path.resolve()
        # Repo root is the folder holding `src`, e.g. C:/IfcOpenShell/src/bcf/bcf -> C:/IfcOpenShell.
        repo = next((p.parent for p in target.parents if p.name == "src"), target.parent)
        repos.setdefault(str(repo).lower(), repo)

    linked = len(paths) - len(not_linked) - len(broken)
    if linked == 0 and not broken:
        return "not linked (packaged install)"
    if linked == len(paths) and len(repos) == 1:
        return f"linked to {next(iter(repos.values()))} ({linked}/{len(paths)})"

    problems = [f"PARTIALLY LINKED ({linked}/{len(paths)}), re-run scripts/dev_environment.py with Blender closed"]
    if not_linked:
        problems.append(f"not linked: {', '.join(not_linked)}")
    if broken:
        problems.append(f"broken: {', '.join(broken)}")
    if len(repos) > 1:
        problems.append(f"linked to several repos: {', '.join(map(str, repos.values()))}")
    return "; ".join(problems)


def get_debug_info(*, bonsai_failed_to_load: bool = False) -> dict[str, Any]:
    import bpy

    bbim_version = bbim_semver["version"]

    try:
        dev_environment = get_dev_environment_info()
    except Exception as e:
        # Debug info is also shown when Bonsai fails to load, so it must never raise.
        dev_environment = f"unavailable ({e})"

    # All data here should be gettable even in case of `bpy.context` and `bpy.data` being inaccessible
    # and Bonsai completely failed to load.
    debug_info = {
        "os": platform.system(),
        "os_version": platform.version(),
        "python_version": platform.python_version(),
        "architecture": platform.architecture(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "blender_version": bpy.app.version_string,
        "bonsai_version": bbim_version,
        "bonsai_commit_hash": get_last_commit_hash(),
        "bonsai_commit_date": get_last_commit_date(),
        "bonsai_git_branch": get_git_branch(),
        "dev_environment": dev_environment,
        "last_actions": last_actions,
        "last_error": last_error,
    }

    # Can't access blend data or context during registration.
    # If Bonsai failed to load we cannot safely access any of its properties or its tools
    # as they may not be registered yet and acessing them will break Bonsai Fatal Error UI.
    if is_registering() or bonsai_failed_to_load:
        return debug_info

    import bonsai.tool as tool

    # Add .blend file save information
    if bpy.data.is_saved:
        debug_info["blend_file_path"] = bpy.data.filepath
        debug_info["blend_file_dirty"] = bpy.data.is_dirty
    else:
        debug_info["blend_file_path"] = "Not saved"
        debug_info["blend_file_dirty"] = "N/A"

    # Add IFC file information
    bim_props = tool.Blender.get_bim_props()
    if bim_props.ifc_file:
        debug_info["ifc_file_path"] = bim_props.ifc_file
        debug_info["ifc_is_dirty"] = bim_props.is_dirty
    else:
        debug_info["ifc_file_path"] = "No IFC loaded"
        debug_info["ifc_is_dirty"] = "N/A"

    return debug_info


def format_debug_info(info: dict[str, Any]) -> str:
    last_actions = ""
    for action in info["last_actions"]:
        last_actions += f"\n# {action['type']}: {action['name']}"
        if settings := action.get("settings"):
            last_actions += f"\n>>> {settings}"
    info["last_actions"] = last_actions
    text = "\n".join(f"{k}: {v}" for k, v in info.items())
    return text.strip()


if IN_BLENDER:
    import bpy

    initialize_bbim_semver()

    def get_binary_info() -> dict[str, Any]:
        info = {}
        lib = get_site_packages_path() / "ifcopenshell"
        binary = next((i for i in lib.glob("_ifcopenshell_wrapper.*")), None)
        if binary is None:
            info["binary_error"] = "Couldn't find ifcopenshell wrapper binary."
            return info

        # Examples:
        # _ifcopenshell_wrapper.cp311-win_amd64.pyd
        # _ifcopenshell_wrapper.cpython-311-darwin.so
        # _ifcopenshell_wrapper.cpython-311-x86_64-linux-gnu.so
        binary = binary.name
        info["binary_file_name"] = binary
        pattern = re.compile(r"cp(\d+)|cpython-(\d+)")
        match = pattern.search(binary)
        if not match:
            info["binary_error"] = f"Couldn't parse binary version from '{binary}'."
            return info

        version = match.group(1) or match.group(2)
        version = f"{version[0]}.{version[1:]}"
        info["binary_python_version"] = version
        return info

    def update_commit_data() -> None:
        try:
            import git

            global last_commit_hash
            global last_commit_date
            global last_git_branch
            path = Path(__file__).resolve().parent
            repo = git.Repo(str(path), search_parent_directories=True)
            last_commit_hash = repo.head.object.hexsha
            last_commit_date = repo.head.object.committed_datetime.isoformat()
            last_git_branch = repo.active_branch.name
        except:
            pass

    if IN_PACKAGE:
        update_commit_data()

    try:
        import ifcopenshell.api

        def log_api(usecase_path, ifc_file, settings):
            last_actions.append(
                {
                    "type": "ifcopenshell.api",
                    "name": usecase_path,
                    "settings": ifcopenshell.api.serialise_settings(settings),
                }
            )

        ifcopenshell.api.add_pre_listener("*", "action_logger", log_api)

        def purge_cache():
            """Purge cache left from previous session (e.g. after reload or update)."""
            import bonsai.tool as tool

            tool.Blender.get_bonsai_version.cache_clear()

        def register():
            import bonsai

            bonsai.REGISTERED_BBIM_PACKAGE = __package__

            import bonsai.bim

            current_version = bbim_semver["version"]
            if bonsai.FIRST_INSTALLED_BBIM_VERSION is None:
                bonsai.FIRST_INSTALLED_BBIM_VERSION = current_version
            elif not bonsai.REINSTALLED_BBIM_VERSION and bonsai.FIRST_INSTALLED_BBIM_VERSION != current_version:
                bonsai.REINSTALLED_BBIM_VERSION = current_version

            bonsai.bim.register()
            purge_cache()

        def unregister():
            import bonsai.bim

            bonsai.bim.unregister()

    except:
        # A dependency such as ifcopenshell can be missing for two reasons. Blender
        # re-enables an updated extension before it reinstalls the extension's wheels,
        # so the first load after an install or update fails, and a restart fixes it.
        # Or a wheel sync did not complete; Blender only re-syncs the wheels, which every
        # extension shares, when an extension is enabled or disabled, so restarts don't.
        load_error = sys.exc_info()[1]
        missing_module = load_error.name if isinstance(load_error, ModuleNotFoundError) else None

        def show_scene_properties() -> None:
            # By default in Blender object properties are selected.
            # Or user may have some other properties selected in their startup file.
            # Select scene properties to ensure user will see our error handler.
            for area in bpy.context.screen.areas:
                if area.type != "PROPERTIES":
                    continue
                space = area.spaces.active
                assert isinstance(space, bpy.types.SpaceProperties)
                space.context = "SCENE"

        # Use a timer as we're not allowed to make changes to data during register().
        bpy.app.timers.register(show_scene_properties, first_interval=0.1)

        last_error = traceback.format_exc()

        print(last_error)
        print(format_debug_info(get_debug_info()))
        print("\nFATAL ERROR: Unable to load Bonsai")
        if missing_module:
            print(
                f"Python module '{missing_module}' was not found. "
                "If you just installed or updated Bonsai, restart Blender. If that doesn't help, "
                "disable Bonsai in Preferences > Add-ons, then enable it again."
            )

        class BIM_PT_fatal_error(bpy.types.Panel):
            bl_label = "Bonsai Fatal Error"
            bl_idname = "SCENE_PT_error_message"
            bl_space_type = "PROPERTIES"
            bl_region_type = "WINDOW"
            bl_context = "scene"

            def draw(self, context):
                info = get_debug_info(bonsai_failed_to_load=True)

                layout = self.layout
                layout.alert = True
                layout.label(text="Bonsai could not load.", icon="ERROR")
                if info["os"] == "Windows":
                    layout.operator("wm.console_toggle", text="View the console for full logs.", icon="CONSOLE")
                else:
                    layout.label(text="View the console for full logs.", icon="CONSOLE")
                box = layout.box()
                py = ".".join(info["python_version"].split(".")[0:2])
                b3d = ".".join(info["blender_version"].split(".")[0:2])
                box.label(text="System Information:")
                box.label(text=f"Blender {b3d} {info['os']} {info['machine']}", icon="BLENDER")
                bonsai_version = info["bonsai_version"]
                if commit_hash := info.get("bonsai_commit_hash"):
                    bonsai_version += f"-{commit_hash}"
                box.label(text=f"Python {py} BBIM {info['bonsai_version']}", icon="SCRIPTPLUGINS")

                binary_py = get_binary_info().get("binary_python_version")
                if binary_py and py != binary_py:
                    box.separator()
                    # From wrong-platform-build issues we're guarded by Blender extension installation.
                    # But Blender currently doesn't support separate builds for different Python version,
                    # so those issues might still slip in.
                    box.label(text="Bonsai installed for wrong Python version.")
                    box.label(text=f"Expected binary version: {py}. Got: {binary_py}.")
                    # On reinstallation, dependencies versions doesn't change, so Blender will just ignore new dependencies.
                    # So, we need to make user will disable an extension (just uninstallation won't remove dependencies).
                    # Blender restart doesn't seem to be required in that case
                    # as dependencies failed to load due to Python version mismatch.
                    box.label(text="Try reinstalling with the correct Python version.")
                    box.label(text="Before reinstallation make sure to")
                    box.label(text="DISABLE Bonsai (uninstallation won't help).")
                    if py == "3.11":
                        box.label(text="You can download correct version below.")
                    else:
                        box.label(text="Since you're using Python >3.11,")
                        box.label(text="installation from Blender extensions platform")
                        box.label(text="is not supported and you need to download")
                        box.label(text="and install Bonsai from the link below.")
                elif missing_module:
                    box.separator()
                    box.label(text=f"Python module '{missing_module}' is missing.")
                    box.label(text="If you just installed or updated Bonsai,")
                    box.label(text="restart Blender. If that doesn't help,")
                    box.label(text="DISABLE Bonsai in Preferences > Add-ons,")
                    box.label(text="then ENABLE it again.")

                layout.operator("bim.copy_debug_information", text="Copy Error Message To Clipboard")
                op = layout.operator("bim.open_uri", text="How Can I Fix This?")
                op.uri = "https://docs.bonsaibim.org/guides/troubleshooting.html#installation-issues"

                layout.label(text="Try Reinstalling:", icon="IMPORT")
                op = layout.operator("bim.open_uri", text="Re-download Add-on")
                bbim_version = info["bonsai_version"]
                py_tag = py.replace(".", "")
                if "Linux" in info["os"]:
                    os = "linux-x64"
                elif "Darwin" in info["os"]:
                    if "arm64" in info["machine"]:
                        os = "macos-arm64"
                    else:
                        os = "macos-x64"
                else:
                    os = "windows-x64"
                op.uri = f"https://github.com/IfcOpenShell/IfcOpenShell/releases/download/bonsai-{bbim_version}/bonsai_py{py_tag}-{bbim_version}-{os}.zip"

        class OpenUri(bpy.types.Operator):
            bl_idname = "bim.open_uri"
            bl_label = "Open URI"
            uri: bpy.props.StringProperty()

            def execute(self, context):
                webbrowser.open(self.uri)
                return {"FINISHED"}

        class CopyDebugInformation(bpy.types.Operator):
            bl_idname = "bim.copy_debug_information"
            bl_label = "Copy Debug Information"
            bl_description = "Copies debugging information to your clipboard for use in bugreports"

            def execute(self, context):
                info = get_debug_info(bonsai_failed_to_load=True)
                info.update(get_binary_info())
                info = format_debug_info(info)
                context.window_manager.clipboard = info
                return {"FINISHED"}

        class HiddenPanel:
            @classmethod
            def false_poll(cls, context):
                return False

        def register():
            # Only show our error panel and nothing else in the scene tab
            for item_name in dir(bpy.types):
                item = getattr(bpy.types, item_name)
                if not hasattr(item, "bl_rna") or not isinstance(item.bl_rna, bpy.types.Panel):
                    continue
                if getattr(item, "bl_context", None) != "scene":
                    continue

                # Reregister scene panel with a new poll to hide it
                item.poll = HiddenPanel.false_poll
                bpy.utils.unregister_class(item)
                bpy.utils.register_class(item)
            bpy.utils.register_class(BIM_PT_fatal_error)
            bpy.utils.register_class(CopyDebugInformation)
            bpy.utils.register_class(OpenUri)

        def unregister():
            bpy.utils.unregister_class(OpenUri)
            bpy.utils.unregister_class(CopyDebugInformation)
            bpy.utils.unregister_class(BIM_PT_fatal_error)
