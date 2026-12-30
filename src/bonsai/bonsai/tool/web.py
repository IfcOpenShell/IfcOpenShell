# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2021 Dion Moult <dion@thinkmoult.com>, 2022 Yassine Oualid <yassine@sigmadimensions.com>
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

from __future__ import annotations

import asyncio
import errno
import json
import os
import queue
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from typing import TYPE_CHECKING, Any, Optional, Union

import bpy
import ifcopenshell.api.classification
import ifcopenshell.api.cost
import ifcopenshell.api.sequence
import ifcopenshell.util.cost
import socketio
from ifc5d.ifc2json import ifc5D2json
from ifcopenshell.util.classification import get_classification_data, get_references
from ifcopenshell.util.element import get_psets, get_type, has_property
from ifcopenshell.util.selector import filter_elements
from mathutils import Color

import bonsai.core.cost
import bonsai.core.sequence
import bonsai.core.tool
import bonsai.tool as tool
from bonsai.bim.ifc import IfcStore
from bonsai.bim.module.web.data import WebData

if TYPE_CHECKING:
    from bonsai.bim.module.web.prop import WebProperties

sio = None
ws_process = None
ws_thread = None
# The connection belongs to this Blender process, but WebProperties live on the
# scene, and loading a project (wm.read_homefile) replaces the scene. The port is
# kept here so the props can be restored afterwards - see restore_connection_state.
connected_port = None
# The exact callable registered as the queue timer. `cls.check_operator_queue`
# makes a new bound method each time, and bpy.app.timers matches by identity.
queue_timer = None
# Likewise for the "Keep Web Connection" preference's timer.
keep_connection_timer = None
KEEP_CONNECTION_SECONDS = 10.0
web_operator_queue = queue.Queue()

RECONNECTION_ATTEMPTS = 3
RECONNECTION_DELAY = 2
IFC_TASK_ATTRIBUTE_MAP = {
    "pStart": "ScheduleStart",
    "pEnd": "ScheduleFinish",
    "pName": "Name",
}


class Web(bonsai.core.tool.Web):
    @classmethod
    def get_web_props(cls) -> WebProperties:
        assert (scene := bpy.context.scene)
        return scene.WebProperties  # pyright: ignore[reportAttributeAccessIssue]

    @classmethod
    def generate_port_number(cls) -> int:
        """
        Generate a free port number.

        This method creates a temporary socket to bind to a free port.
        It then retrieves the port number, and returns it.

        :return: The port number that was generated.
        """
        print("Generating port number")
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("localhost", 0))  # Bind to a free port
            port = s.getsockname()[1]  # get the bound port
            print(f"Port number: {port}")
            return port

    @classmethod
    def is_port_available(cls, port: int) -> bool:
        """
        Attempts to connect to the specified port on localhost.

        If the connection is refused, the port is available for use; otherwise, it is in use.

        :param port: The port number to check.

        :return: bool: True if the port is available, False if it is in use.
        """
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            # connect_ex returns errno.SUCCESS (0) if the connection succeeds
            # otherwise returns errno.ECONNREFUSED (111 or 10061) if no server is listening
            return s.connect_ex(("localhost", port)) == errno.ECONNREFUSED

    @classmethod
    def start_websocket_server(cls, port: int) -> None:
        """
        Starts a WebSocket server on the specified port.

        This method sets up the environment, locates paths, and starts
        the WebSocket server process.

        :param port: The port number on which to start the WebSocket server.
        """

        global ws_process

        webui_path = tool.Blender.get_data_dir_path("webui")
        ws_path = (webui_path / "sioserver.py").__str__()

        py_version = sys.version_info

        bonsai_lib_path = (
            Path(bpy.utils.user_resource("EXTENSIONS"))
            / ".local"
            / "lib"
            / f"python{py_version.major}.{py_version.minor}"
            / "site-packages"
        )

        env = os.environ.copy()
        env["BONSAI_LIB_PATH"] = str(bonsai_lib_path)
        env["BONSAI_VERSION"] = tool.Blender.get_bonsai_version()

        ws_process = subprocess.Popen(
            [sys.executable, ws_path, "--p", str(port), "--host", "127.0.0.1"],
            cwd=webui_path.__str__(),
            env=env,
        )

        cls.set_is_running(True)

    @classmethod
    def connect_websocket_server(cls, port: int) -> None:
        """
        Connect to a WebSocket server on the specified port.

        This method sets up an asynchronous Socket.IO client with
        reconnection attempts, starts an asyncio thread, connects to the WebSocket server, and sets the connection status.

        :param port: The port number to connect to the WebSocket server.
        """
        global ws_thread, sio, connected_port

        # Checked on the process, not the scene: after a project load the scene's
        # flag reads False while the client is still connected, and a second
        # client would be created alongside it.
        if cls.is_connected():
            print(f"Already connected to websocket server on port: {connected_port}")
            cls.restore_connection_state()
            return
        if sio is not None:
            # A client whose server has gone - it gave up reconnecting. Start over.
            cls.disconnect_websocket_server()

        sio = socketio.AsyncClient(
            reconnection=True,
            reconnection_attempts=RECONNECTION_ATTEMPTS,
            reconnection_delay=RECONNECTION_DELAY,
            logger=True,
        )

        ws_thread = AsyncioThread()
        ws_thread.daemon = True
        ws_thread.start()

        ws_url = f"ws://localhost:{port}/blender"
        ws_thread.run_coro(cls.sio_connect(ws_url))
        connected_port = port
        cls.set_is_connected(True)
        cls.ensure_queue_timer()

    @classmethod
    def ensure_queue_timer(cls) -> None:
        """
        Process web requests on a timer that survives loading a file.

        A non-persistent timer is removed when a project is loaded, after which
        requests from the web queue forever unanswered.
        """
        global queue_timer
        if queue_timer is None:
            queue_timer = cls.check_operator_queue
        if not bpy.app.timers.is_registered(queue_timer):
            bpy.app.timers.register(queue_timer, persistent=True)

    @classmethod
    def keep_connection(cls) -> None | float:
        """
        Timer behind the "Keep Web Connection" preference: connect, without
        opening a browser, whenever there is no connection.

        For tools that read from Bonsai live, which should not depend on someone
        having opened a web page first. Stops itself when the preference is off;
        turning it on starts it again.

        :return: None to stop, otherwise seconds until the next check.
        """
        if not tool.Blender.get_addon_preferences().keep_web_connection:
            return None
        if not cls.is_connected():
            try:
                bpy.ops.bim.connect_websocket_server(open_browser=False)
            except Exception as error:
                print(f"Could not connect to the web server: {error}")
        return KEEP_CONNECTION_SECONDS

    @classmethod
    def ensure_keep_connection_timer(cls, first_interval: float = 0.0) -> None:
        """Run `keep_connection` on a timer that survives loading a file."""
        global keep_connection_timer
        if keep_connection_timer is None:
            keep_connection_timer = cls.keep_connection
        if not bpy.app.timers.is_registered(keep_connection_timer):
            bpy.app.timers.register(keep_connection_timer, first_interval=first_interval, persistent=True)

    @classmethod
    def is_connected(cls) -> bool:
        """Whether this Blender has a live web connection, whatever the current scene's props say."""
        return sio is not None and sio.connected

    @classmethod
    def restore_connection_state(cls) -> None:
        """
        Mirror the live connection onto the current scene's WebProperties.

        Loading a project replaces the scene, resetting its props to "not
        connected" while the client stays connected - so the UI misreports it, and
        the next connect would start a second client. Called on load_post.

        Both directions matter, and only one of them used to be handled. A file
        saved while connected restores props that say *connected* into a Blender
        whose client is gone, so the Web UI panel reports a connection that does
        not exist - and anything that trusts the flag rather than asking the
        client waits for answers that will never come. These props are a mirror
        of the client, so they are written from it either way rather than left at
        whatever the file happened to hold.

        `is_running` is this Blender's own server process, which a loaded file
        cannot know either, and is restored on the same terms.
        """
        props = cls.get_web_props()
        props.is_running = ws_process is not None and ws_process.poll() is None
        if not cls.is_connected():
            props.is_connected = False
            return
        if connected_port is not None:
            props.webserver_port = connected_port
        props.is_connected = True
        cls.ensure_queue_timer()

    @classmethod
    def disconnect_websocket_server(cls) -> None:
        """
        Disconnects the WebSocket server and stops the associated thread.

        This method is responsible for disconnecting the WebSocket server, stopping the asyncio thread,
        and resetting the global variables related to the WebSocket connection.
        """
        global ws_thread, sio, connected_port
        # The server can go away without Blender being told: killed, crashed, or
        # - the common one - it belonged to another Blender that has since
        # closed, because the server outlives the Blender that started it and the
        # next one reuses it. What is left is a scene that says connected and no
        # thread to disconnect.
        #
        # This matters more here than it did before: `connect_websocket_server`
        # now calls this when it finds a client whose server has gone, so without
        # the guard that recovery path raises instead of recovering, and both
        # buttons in the Web UI panel are dead ends. The panel then cannot be
        # fixed from the UI at all - only from the Python console, or by
        # restarting Blender.
        if ws_thread is not None:
            ws_thread.run_coro(cls.sio_disconnect())
            ws_thread.stop()
        ws_thread = None
        sio = None
        connected_port = None
        cls.set_is_connected(False)

    @classmethod
    def kill_websocket_server(cls) -> None:
        """
        Terminate the currently running WebSocket server.

        This method checks if there is an active WebSocket server process. If so, it disconnects it (if connected),
        removes its PID from the PID file, terminates the process, and updates the server's running status.
        """
        global ws_process

        if ws_process is None:
            print("No Websocket server running")
            return

        if tool.Web.get_web_props().is_connected:
            cls.disconnect_websocket_server()

        # sleep(0.5)
        pid_file = tool.Blender.get_data_dir_path("webui") / "running_pid.json"
        with open(pid_file, "r") as f:
            pids = json.load(f)

        if str(ws_process.pid) in pids:
            del pids[str(ws_process.pid)]

        # Write the updated PIDs back to the file
        with open(pid_file, "w") as f:
            json.dump(pids, f, indent=4)

        ws_process.kill()
        ws_process = None

        cls.set_is_running(False)
        print("Websocket server killed successfully")

    @classmethod
    def has_started(cls, port: int) -> bool:
        """
        Check if the WebSocket server has started on the specified port.

        this method continuously checks for the existence of the WebSocket server's process ID (PID) in the running_pid JSON file.
        It waits for a maximum of 5 seconds before returning False.

        :param port: The port number on which the WebSocket server is expected to be running.

        :return: bool: True if the WebSocket server has started on the specified port within the maximum time limit, False otherwise.
        """
        pid = ws_process.pid
        max_time = 5
        start = time.time()
        while True:
            if time.time() - start > max_time:
                return False
            pid_file = tool.Blender.get_data_dir_path("webui") / "running_pid.json"
            try:
                with open(pid_file, "r") as f:
                    data = json.load(f)
                    if data.get(str(pid)) == port:
                        return True
            except:
                pass
            time.sleep(0.1)

    @classmethod
    def send_webui_data(
        cls,
        data: Optional[Any] = None,
        data_key: str = "data",
        event: str = "data",
        namespace: str = "/blender",
        use_web_data: bool = True,
    ) -> None:
        """
        Sends data to the Web UI via Websocket connection.

        :param data: The data to send. If None, just sends data from WebData.
        :param data_key: The key under which to store the data in the payload. Defaults to "data".
        :param event: The WebSocket event to emit. Defaults to "data".
        :param namespace: The namespace for the WebSocket event. Defaults to "/blender".
        :param use_web_data: Whether to use data from WebData. Defaults to True.
        """

        global ws_thread
        payload = {}

        if use_web_data:
            if not WebData.is_loaded:
                WebData.load()
            payload = WebData.data.copy()

        if data is not None:
            payload[data_key] = data

        # The client, not the scene's flag, says whether there is a connection -
        # the flag reads False after a project load (see restore_connection_state).
        # A client can outlive its server, so check the namespace is still connected:
        # pushing UI data must never fail the operator that triggered it.
        if ws_thread is not None and sio is not None and namespace in sio.namespaces:
            try:
                ws_thread.run_coro(cls.sio_send(payload, event, namespace))
            except socketio.exceptions.BadNamespaceError:
                pass  # Dropped between the check and the emit.

    @classmethod
    def check_operator_queue(cls) -> None | float:
        """
        this method checks the operator queue and processes the operators based on the source page.
        If there is no connection, it clears the queue and returns None to unregister the timer.
        If the queue is not empty, it processes each operator by calling the corresponding handling function.

        Connection is judged by the client itself rather than WebProperties.is_connected, which lives
        on the scene and reads False after a project load even while the client is connected.

        :return: Returns None if not connected, otherwise returns 1.0 to continue the timer.
        """
        if sio is None:
            with web_operator_queue.mutex:
                web_operator_queue.queue.clear()
            return None  # unregister timer if not connected

        while not web_operator_queue.empty():
            operator = web_operator_queue.get_nowait()
            if not operator:
                continue
            # A timer that raises is unregistered by Blender, which would silently
            # stop every later request - so one failure must not end the loop.
            try:
                if operator["sourcePage"] == "csv":
                    cls.handle_csv_operator(operator["operator"])
                elif operator["sourcePage"] == "gantt":
                    cls.handle_gantt_operator(operator["operator"])
                elif operator["sourcePage"] == "drawings":
                    cls.handle_drawings_operator(operator["operator"])
                elif operator["sourcePage"] == "sheets":
                    cls.handle_sheets_operator(operator["operator"])
                elif operator["sourcePage"] == "demo":
                    message = operator["operator"]["message"]
                    print(f"Message from demo page: {message}")
                elif operator["sourcePage"] == "cost":
                    cls.handle_cost_operator(operator["operator"])
            except Exception:
                import traceback

                print(f"Web operator from {operator.get('sourcePage')!r} failed:")
                traceback.print_exc()
        return 1.0

    @classmethod
    def handle_sheets_operator(cls, operator_data: dict) -> None:
        """
        Sheet data for tools that display sheets without building them.

        `getTemplateValues` answers with what every sheet's view-titles and
        titleblock are filled with (`SheetBuilder.get_template_values`), from the
        model in memory - so unsaved edits are included, and a tool can show
        sheets as a build would.

        `getEditableFields`, `setTemplateValue` and `removeFromSheet` are the
        other direction: a tool showing a sheet lets its values be edited and a
        drawing be taken off it, and that is applied here rather than written
        into the IFC. Blender holds the model in memory, so a
        write to the file would be invisible to it and lost on its next save -
        and renaming a sheet or a drawing moves files and relinks layouts, which
        only Bonsai does.

        `setRedlines` is a third kind: markup the tool holds, pushed in to be drawn
        over the drawing it is about. It touches neither the IFC nor the sheet - it
        only reaches `RedlineDecorator` - and so it leaves no undo step. A picture
        in it arrives as a path rather than as bytes, which this server's binding
        to 127.0.0.1 makes sound: the tool that pushed it is on this machine, and
        a photo would be megabytes on a queue meant for small payloads.

        All of them answer with `sheet_edit_result`, carrying the request's id. A failure
        is reported rather than raised: the caller is a remote tool and has no
        other way to learn why nothing happened.

        :param operator_data: A dictionary containing the operator data.
        """
        import bonsai.bim.module.drawing.sheeter as sheeter

        request_type = operator_data.get("type")

        if request_type == "getTemplateValues":
            values = sheeter.SheetBuilder().get_template_values()
            values["requestId"] = operator_data.get("requestId")
            cls.send_webui_data(
                data=values,
                data_key="template_values",
                event="sheet_template_values",
                use_web_data=False,
            )
            return

        if request_type == "setRedlines":
            # Markup from a reviewing tool, to be drawn over the drawing it is about.
            # Deliberately not an IFC write and not an undo step: a redline is a remark
            # about the model rather than part of it, and this only puts it on screen.
            # It is also not a delta - a push is the whole truth, replacing whatever was
            # showing - so a tool that goes quiet leaves nothing stale behind it.
            from bonsai.bim.module.drawing.decoration import RedlineOverlays

            ifc = tool.Ifc.get()
            by_drawing: dict[str, list[dict]] = {}
            for redline in operator_data.get("redlines") or []:
                global_id = redline.get("drawing") if isinstance(redline, dict) else None
                if not ifc or not global_id:
                    continue
                try:
                    ifc.by_guid(global_id)
                except RuntimeError:
                    # A drawing this model hasn't got: another file's redline, or one
                    # left over from a deleted drawing. There is nothing to draw it on.
                    continue
                by_drawing.setdefault(global_id, []).append(redline)
            RedlineOverlays.replace(by_drawing)
            cls.send_webui_data(
                data={
                    "requestId": operator_data.get("requestId"),
                    "ok": True,
                    "drawn": sum(len(group) for group in by_drawing.values()),
                },
                data_key="edit_result",
                event="sheet_edit_result",
                use_web_data=False,
            )
            return

        if request_type not in (
            "getEditableFields",
            "setTemplateValue",
            "removeFromSheet",
            "addToSheet",
            "listDrawings",
        ):
            return

        result = {"requestId": operator_data.get("requestId"), "ok": True}
        try:
            builder = sheeter.SheetBuilder()
            if request_type == "listDrawings":
                result.update(builder.list_drawings(operator_data["layout"]))
            elif request_type == "getEditableFields":
                result.update(
                    builder.get_editable_fields(
                        operator_data["layout"],
                        operator_data.get("target") or {},
                        operator_data.get("fields") or [],
                    )
                )
            elif request_type == "addToSheet":
                # The undo of removeFromSheet, and an operator for the same
                # reason - undoing an undo is Ctrl+Z again, not a special case.
                import bonsai.bim.module.drawing.operator as drawing_operator

                layout = operator_data["layout"]
                target = operator_data.get("target") or {}
                builder.check_addable(layout, target)
                try:
                    bpy.ops.bim.add_sheet_view(
                        layout=layout,
                        target=json.dumps(target),
                        position=json.dumps(operator_data["position"]) if operator_data.get("position") else "",
                        identification=str(operator_data.get("identification") or ""),
                    )
                except RuntimeError as e:
                    raise RuntimeError(str(e).strip().splitlines()[-1]) from e
                result.update(drawing_operator.AddSheetView.result)
            elif request_type == "removeFromSheet":
                # Also an operator, and more obviously deserving of an undo step
                # than an edit: this takes a drawing off a sheet.
                import bonsai.bim.module.drawing.operator as drawing_operator

                layout = operator_data["layout"]
                target = operator_data.get("target") or {}
                builder.check_removable(layout, target)
                try:
                    bpy.ops.bim.remove_sheet_view(layout=layout, target=json.dumps(target))
                except RuntimeError as e:
                    raise RuntimeError(str(e).strip().splitlines()[-1]) from e
                result.update(drawing_operator.RemoveSheetView.result)
            else:
                # Checked here, applied as an operator: a refusal comes back as
                # its reason and leaves no undo step, and an edit that is made
                # is one - Ctrl+Z in Blender undoes it like any other.
                layout = operator_data["layout"]
                target = operator_data.get("target") or {}
                values = builder.check_template_values(layout, target, operator_data.get("values") or {})
                if values:
                    import bonsai.bim.module.drawing.operator as drawing_operator

                    try:
                        bpy.ops.bim.edit_sheet_template_values(
                            layout=layout, target=json.dumps(target), values=json.dumps(values)
                        )
                    except RuntimeError as e:
                        # The operator's error arrives as its whole traceback; the
                        # caller shows a message, which is the last line.
                        raise RuntimeError(str(e).strip().splitlines()[-1]) from e
                    result.update(drawing_operator.EditSheetTemplateValues.result)
                else:
                    result["changed"] = []
        except Exception as e:
            import traceback

            traceback.print_exc()
            result = {"requestId": operator_data.get("requestId"), "ok": False, "error": str(e)}

        cls.send_webui_data(
            data=result,
            data_key="edit_result",
            event="sheet_edit_result",
            use_web_data=False,
        )

        # An applied edit changes what every sheet shows - a renamed drawing
        # appears on each sheet placing it - so the new values follow at once
        # rather than at the caller's next poll. Blender is told to repaint for
        # the same reason: this ran on a timer, not on an event, so its own
        # panels would otherwise keep showing the names they last drew. (Their
        # cached data is already fresh: the edit ran as an IFC operator.)
        if request_type in ("setTemplateValue", "removeFromSheet", "addToSheet") and result["ok"]:
            tool.Blender.redraw_all_areas()
            values = sheeter.SheetBuilder().get_template_values()
            values["requestId"] = operator_data.get("requestId")
            cls.send_webui_data(
                data=values,
                data_key="template_values",
                event="sheet_template_values",
                use_web_data=False,
            )

    @classmethod
    def handle_csv_operator(cls, operator_data: dict) -> None:
        """
        this method handles the Schedules page operators.

        :param operator_data: A dictionary containing the operator data.
        """
        if operator_data["type"] == "selection":
            bpy.ops.object.select_all(action="DESELECT")
            guid = operator_data["globalId"]
            ele = tool.Ifc.get().by_guid(guid)
            obj = tool.Ifc.get_object(ele)
            bpy.context.view_layer.objects.active = obj
            obj.select_set(True)

    @classmethod
    def handle_cost_operator(cls, operator_data: dict) -> None:
        """
        this method handles the Cost page operators.

        :param operator_data: A dictionary containing the operator data.
        """

        ifc_file = tool.Ifc.get()
        if operator_data["type"] == "getPredefinedTypes":
            cls.send_webui_data(
                data=ifcopenshell.util.cost.get_cost_schedule_types(ifc_file),
                data_key="predefined_types",
                event="predefined_types",
            )
        if operator_data["type"] == "addCostSchedule":
            bonsai.core.cost.add_cost_schedule(
                tool.Ifc, name=operator_data["name"], predefined_type=operator_data["predefinedType"]
            )
            cost_schedules_json = [cs.get_info(recursive=True) for cs in ifc_file.by_type("IfcCostSchedule")]
            currency = tool.Cost.currency()
            cls.send_webui_data(
                data={"cost_schedules": cost_schedules_json, "currency": currency},
                data_key="cost_schedules",
                event="cost_schedules",
            )
        if operator_data["type"] == "getCostSchedules":
            cost_schedules_json = [cs.get_info(recursive=True) for cs in ifc_file.by_type("IfcCostSchedule")]
            currency = tool.Cost.currency()
            cls.send_webui_data(
                data={"cost_schedules": cost_schedules_json, "currency": currency},
                data_key="cost_schedules",
                event="cost_schedules",
            )
        if operator_data["type"] == "loadCostSchedule":
            cost_schedule = ifc_file.by_id(operator_data["costScheduleId"])
            cls.load_cost_schedule_web_ui(cost_schedule)
        if operator_data["type"] == "selectAssignedElements":
            cost_item = tool.Ifc.get().by_id(operator_data["costItemId"])
            products = tool.Cost.get_cost_item_products(cost_item, is_deep=True)
            tool.Spatial.select_products(products, unhide=True)
        if operator_data["type"] == "addSummaryCostItem":
            cost_schedule = ifc_file.by_id(operator_data["costScheduleId"])
            ifcopenshell.api.cost.add_cost_item(ifc_file, cost_schedule=cost_schedule)
            cls.load_cost_schedule_web_ui(cost_schedule)
        if operator_data["type"] == "addCostItem":
            if not operator_data["costItemId"]:
                return
            cost_item = tool.Ifc.get().by_id(operator_data["costItemId"])
            ifcopenshell.api.cost.add_cost_item(ifc_file, cost_item=cost_item)
            cost_schedule = tool.Cost.get_cost_schedule(cost_item=cost_item)
            cls.load_cost_schedule_web_ui(cost_schedule)
        if operator_data["type"] == "deleteCostItem":
            cost_item = tool.Ifc.get().by_id(operator_data["costItemId"])
            cost_schedule = tool.Cost.get_cost_schedule(cost_item=cost_item)
            ifcopenshell.api.cost.remove_cost_item(ifc_file, cost_item=cost_item)
            cls.load_cost_schedule_web_ui(cost_schedule)
        if operator_data["type"] == "duplicateCostItem":
            cost_item = tool.Ifc.get().by_id(operator_data["costItemId"])
            cost_schedule = tool.Cost.get_cost_schedule(cost_item=cost_item)
            ifcopenshell.api.cost.copy_cost_item(ifc_file, cost_item=cost_item)
            cls.load_cost_schedule_web_ui(cost_schedule)
        if operator_data["type"] == "editCostItemName":
            cost_item = tool.Ifc.get().by_id(operator_data["costItemId"])
            ifcopenshell.api.cost.edit_cost_item(
                ifc_file, cost_item=cost_item, attributes={"Name": operator_data["name"]}
            )
        if operator_data["type"] == "enableEditingCostValues":
            cost_item = tool.Ifc.get().by_id(operator_data["costItemId"])
            cost_values = ifcopenshell.util.cost.get_cost_values(cost_item)
            cls.send_webui_data(
                data={"cost_values": cost_values, "cost_item_id": operator_data["costItemId"]},
                data_key="cost_values",
                event="cost_values",
            )
        if operator_data["type"] == "addCostValue":
            value = ifcopenshell.api.cost.add_cost_value(
                ifc_file,
                parent=ifc_file.by_id(operator_data["costItemId"]),
            )
            cls.send_webui_data(
                data={"cost_value_id": value.id(), "cost_item_id": operator_data["costItemId"]},
                data_key="cost_value",
                event="cost_value",
            )
        if operator_data["type"] == "addSumCostValue":
            cost_item = ifc_file.by_id(operator_data["costItemId"])
            value = ifcopenshell.api.cost.add_cost_value(ifc_file, parent=cost_item)
            ifcopenshell.api.cost.edit_cost_value(ifc_file, cost_value=value, attributes={"Category": "*"})
            cost_schedule = tool.Cost.get_cost_schedule(cost_item=cost_item)
            cls.load_cost_schedule_web_ui(cost_schedule)

        if operator_data["type"] == "deleteCostValue":
            cost_item = ifc_file.by_id(operator_data["costItemId"])
            cost_value = ifc_file.by_id(operator_data["costValueId"])
            ifcopenshell.api.cost.remove_cost_value(ifc_file, parent=cost_item, cost_value=cost_value)
            cost_schedule = tool.Cost.get_cost_schedule(cost_item=cost_item)
            cls.load_cost_schedule_web_ui(cost_schedule)
        if operator_data["type"] == "editCostValues":
            cost_item_id = operator_data["costItemId"]
            cost_item = ifc_file.by_id(cost_item_id)
            cost_schedule = tool.Cost.get_cost_schedule(cost_item=cost_item)
            for value_data in operator_data["costValues"] or []:
                value = ifc_file.by_id(value_data["id"])
                attributes = {}
                if value_data["costType"] == "FIXED":
                    attributes = {"AppliedValue": value_data["appliedValue"], "Category": None}
                elif value_data["costType"] == "CATEGORY":
                    attributes = {
                        "AppliedValue": value_data["appliedValue"],
                        "Category": value_data["costCategory"],
                    }
                elif value_data["costType"] == "SUM":
                    attributes = {"Category": "*"}
                if value_data["unitBasisValue"]:
                    attributes["UnitBasis"] = {
                        "ValueComponent": value_data["unitBasisValue"],
                        "UnitComponent": ifc_file.by_id(value_data["unitComponent"]),
                    }
                ifcopenshell.api.cost.edit_cost_value(file=ifc_file, cost_value=value, attributes=attributes)
            cls.load_cost_schedule_web_ui(cost_schedule)
        if operator_data["type"] == "addProductAssignments":
            prop_name = operator_data["propName"]
            if prop_name == "count":
                prop_name = ""
            bonsai.core.cost.assign_cost_item_quantity(
                tool.Ifc,
                tool.Cost,
                cost_item=ifc_file.by_id(operator_data["costItemId"]),
                related_object_type="PRODUCT",
                prop_name=prop_name,
            )
            cost_schedule = tool.Cost.get_cost_schedule(cost_item=tool.Ifc.get().by_id(operator_data["costItemId"]))
            cls.load_cost_schedule_web_ui(cost_schedule)
        if operator_data["type"] == "enableEditingQuantities":
            cost_item_id = operator_data["costItemId"]
            cost_item = ifc_file.by_id(cost_item_id)
            cls.load_cost_item_quantities_ui(cost_item)
        if operator_data["type"] == "AddCostItemQuantity":
            cost_item_id = operator_data["costItemId"]
            cost_item = ifc_file.by_id(cost_item_id)
            cost_schedule = tool.Cost.get_cost_schedule(cost_item)
            ifcopenshell.api.cost.add_cost_item_quantity(
                ifc_file, cost_item=cost_item, ifc_class=operator_data["ifcClass"]
            )
            cls.load_cost_schedule_web_ui(cost_schedule)
            cls.load_cost_item_quantities_ui(cost_item)
        if operator_data["type"] == "editCostItemQuantity":
            cost_item_id = operator_data["costItemId"]
            cost_item = ifc_file.by_id(cost_item_id)
            cost_schedule = tool.Cost.get_cost_schedule(cost_item)
            physical_quantity = tool.Ifc.get().by_id(operator_data["quantityId"])
            ifcopenshell.api.cost.edit_cost_item_quantity(
                ifc_file,
                physical_quantity=physical_quantity,
                attributes=operator_data["attributes"],
            )
            cls.load_cost_schedule_web_ui(cost_schedule)
            cls.load_cost_item_quantities_ui(cost_item)
        if operator_data["type"] == "deleteCostItemQuantity":
            cost_item = ifc_file.by_id(operator_data["costItemId"])
            physical_quantity = ifc_file.by_id(operator_data["quantityId"])
            ifcopenshell.api.cost.remove_cost_item_quantity(
                ifc_file, cost_item=cost_item, physical_quantity=physical_quantity
            )
            cost_schedule = tool.Cost.get_cost_schedule(cost_item)
            cls.load_cost_schedule_web_ui(cost_schedule)
            cls.load_cost_item_quantities_ui(cost_item)
        if operator_data["type"] == "enableEditingClassification":
            cost_item = ifc_file.by_id(operator_data["costItemId"])
            cost_classifications = []
            for reference in get_references(cost_item):
                cost_classification_data = reference.get_info()
                del cost_classification_data["ReferencedSource"]
                cost_classifications.append(cost_classification_data)
            classification_data, classification_name = get_classification_data(IfcStore.classification_file)
            data = {
                "classification_data": classification_data,
                "classification_name": classification_name,
                "cost_item_id": cost_item.id(),
                "cost_classifications": cost_classifications,
            }
            cls.send_webui_data(
                data=data,
                data_key="classification",
                event="classification",
            )
        if operator_data["type"] == "removeClassificationReference":
            cost_item = ifc_file.by_id(operator_data["costItemId"])
            cost_schedule = tool.Cost.get_cost_schedule(cost_item)
            reference = ifc_file.by_id(operator_data["classificationId"])
            ifcopenshell.api.classification.remove_reference(ifc_file, products=[cost_item], reference=reference)
            cls.load_cost_schedule_web_ui(cost_schedule)
        if operator_data["type"] == "addClassificationReference":
            cost_item = ifc_file.by_id(operator_data["costItemId"])
            cost_schedule = tool.Cost.get_cost_schedule(cost_item)
            classification = None
            classification_name = operator_data["classificationName"]
            for element in tool.Ifc.get().by_type("IfcClassification"):
                if element.Name == classification_name:
                    classification = element
                    break
            reference = IfcStore.classification_file.by_id(operator_data["classificationId"])
            ifcopenshell.api.classification.add_reference(
                ifc_file, products=[cost_item], reference=reference, classification=classification
            )
            cls.load_cost_schedule_web_ui(cost_schedule)
        if operator_data["type"] == "assignFromQuery":
            prop_name = operator_data["propName"]
            cost_item = ifc_file.by_id(operator_data["costItemId"])
            results = []
            try:
                results = filter_elements(ifc_file, operator_data["query"])
            except Exception as e:
                cls.send_webui_data(
                    data={
                        "error": "Your query is invalid. Please check the syntax and try again.",
                        "container": "query-quantities-section-" + str(operator_data["costItemId"]),
                    },
                    data_key="message",
                    event="message",
                )
                return
            if not results:
                cls.send_webui_data(
                    data={
                        "error": "No elements found with the specified query. Are you sure the query is correct?",
                        "container": "query-quantities-section-" + str(operator_data["costItemId"]),
                    },
                    data_key="message",
                    event="message",
                )
                return
            products_with_quantity = [r for r in results if has_property(r, prop_name)]
            if products_with_quantity:
                ifcopenshell.api.cost.assign_cost_item_quantity(
                    ifc_file,
                    cost_item=cost_item,
                    products=results,
                    prop_name=prop_name,
                )
                cost_schedule = tool.Cost.get_cost_schedule(cost_item)
                cls.load_cost_schedule_web_ui(cost_schedule)
                cls.send_webui_data(
                    data={
                        "success": f"Successfully assigned quantity from {len(products_with_quantity)} products.",
                        "container": "query-quantities-section-" + str(operator_data["costItemId"]),
                    },
                    data_key="message",
                    event="message",
                )
            else:
                cls.send_webui_data(
                    data={
                        "error": f"Found {len(results)} products, but none with the specified property '{prop_name}'.",
                        "container": "query-quantities-section-" + str(operator_data["costItemId"]),
                    },
                    data_key="message",
                    event="message",
                )
        if operator_data["type"] == "assignCostValues":
            cost_rate = ifc_file.by_id(operator_data["costRateId"])
            cost_schedule = tool.Cost.get_cost_schedule(ifc_file.by_id(operator_data["costItemIds"][0]))
            for cost_item_id in operator_data["costItemIds"]:
                cost_item = ifc_file.by_id(cost_item_id)
                ifcopenshell.api.cost.assign_cost_value(ifc_file, cost_item=cost_item, cost_rate=cost_rate)
            cls.load_cost_schedule_web_ui(cost_schedule)

    @classmethod
    def load_cost_item_quantities_ui(cls, cost_item: ifcopenshell.entity_instance) -> None:
        if not cost_item:
            return
        selected_products = list(tool.Spatial.get_selected_products())
        selected_products_data = cls.selection_data(cost_item, selected_products)

        assigned_products = tool.Cost.get_cost_item_products(cost_item, is_deep=False)
        assigned_products_data = cls.selection_data(cost_item, assigned_products)

        names = ifcopenshell.util.cost.get_product_quantity_names(selected_products)
        cls.send_webui_data(
            data={
                "selected_products": selected_products_data,
                "assigned_products": assigned_products_data,
                "product_quantity_names": names,
                "cost_item_id": cost_item.id(),
                "cost_quantities": tool.Cost.get_cost_quantities(cost_item),
            },
            data_key="quantities",
            event="quantities",
        )

    @classmethod
    def selection_data(cls, cost_item: ifcopenshell.entity_instance, elements: list) -> list:
        if not elements:
            return []
        if not cost_item:
            return [
                {
                    "info": {
                        "id": element.id(),
                        "name": element.Name,
                        "class": element.is_a(),
                        "type": get_type(element).Name if get_type(element) else None,
                    },
                    "qtos": get_psets(element, qtos_only=True),
                }
                for element in elements or []
            ]
        data = []
        for element in elements or []:
            psets = get_psets(element, qtos_only=True)
            element_type = get_type(element)
            quantities, unit = tool.Cost.get_assigned_quantities(cost_item, element)
            data.append(
                {
                    "info": {
                        "id": element.id(),
                        "name": element.Name,
                        "class": element.is_a(),
                        "type": element_type.Name if element_type else None,
                    },
                    "qtos": psets,
                    "assigned_quantities": [
                        {
                            "cost_item_id": cost_item.id(),
                            "product_id": element.id(),
                            "name": q.Name,
                            "value": q[3],
                            "type": q.Unit,
                        }
                        for q in quantities or []
                    ],
                    "unit": unit,
                }
            )
        return data

    @classmethod
    def load_cost_schedule_web_ui(cls, cost_schedule: ifcopenshell.entity_instance) -> None:
        ifc2json = ifc5D2json()
        ifc2json.file_path = tool.Ifc.get()
        ifc2json.cost_schedule = cost_schedule
        schedule_data = ifc2json.convert_ifc_to_json()
        cls.send_webui_data(
            data={
                "currency": tool.Cost.currency(),
                "schedule_data": schedule_data,
            },
            data_key="cost_items",
            event="cost_items",
        )

    @classmethod
    def handle_gantt_operator(cls, operator_data: dict) -> None:
        """
        this method handles the Sequencing page operators.

        :param operator_data: A dictionary containing the operator data.
        """
        ifc_file = tool.Ifc.get()
        if operator_data["type"] == "getWorkSchedules":
            work_schedules = ifc_file.by_type("IfcWorkSchedule")
            work_schedules_json = [ws.get_info(recursive=True) for ws in work_schedules]
            cls.send_webui_data(data=work_schedules_json, data_key="work_schedule_info", event="work_schedule_info")
        if operator_data["type"] == "loadWorkSchedule":
            work_schedule = ifc_file.by_id(operator_data["workScheduleId"])
            print("Generating Gantt chart")
            bonsai.core.sequence.enable_editing_work_schedule_tasks(tool.Sequence, work_schedule=work_schedule)
            bonsai.core.sequence.generate_gantt_chart(tool.Sequence, work_schedule=work_schedule)
        if operator_data["type"] == "editTask":
            task_id = int(operator_data["taskId"])
            task = ifc_file.by_id(task_id)
            task_time = task.TaskTime
            column = operator_data["column"]
            new_value = operator_data["value"]
            if task_time is None:
                ifcopenshell.api.sequence.add_task_time(ifc_file, task)
                task_time = task.TaskTime
            ifcopenshell.api.sequence.edit_task_time(
                ifc_file, task_time=task_time, attributes={IFC_TASK_ATTRIBUTE_MAP[column]: str(new_value)}
            )

            bpy.ops.bim.load_task_properties()
            # after updating, send new gantt data to handle the case where
            # changing a task cascades and changes other tasks. as this wouldn't
            # be reflected in the web ui
            work_schedule = ifc_file.by_id(operator_data["workScheduleId"])
            task_json = tool.Sequence.create_tasks_json(work_schedule)
            gantt_data = {"tasks": task_json, "work_schedule": work_schedule.get_info(recursive=True)}
            cls.send_webui_data(data=gantt_data, data_key="gantt_data", event="gantt_data")

    @classmethod
    def handle_drawings_operator(cls, operator_data: dict) -> None:
        """
        this method handles the Documentation page operators.

        :param operator_data: A dictionary containing the operator data.
        """
        if operator_data["type"] == "getDrawings":
            drawings_data = []
            sheets_data = []
            props = tool.Blender.get_bim_props()
            ifc_file_dir = os.path.dirname(props.ifc_file)

            sheets = [d for d in tool.Ifc.get().by_type("IfcDocumentInformation") if d.Scope == "SHEET"]
            for sheet in sorted(sheets, key=lambda s: tool.Drawing.get_sheet_identification(s)):
                for reference in tool.Drawing.get_document_references(sheet):
                    reference_description = tool.Drawing.get_reference_description(reference)
                    if reference_description != "SHEET":
                        continue
                    reference_name = os.path.basename(reference.Location)
                    reference_path = os.path.join(ifc_file_dir, reference.Location)
                    reference_path = os.path.normpath(reference_path)
                    sheets_data.append({"name": reference_name, "path": reference_path})

            drawings = [e for e in tool.Ifc.get().by_type("IfcAnnotation") if e.ObjectType == "DRAWING"]
            for drawing in drawings:
                document = tool.Drawing.get_drawing_document(drawing)
                reference_name = os.path.basename(document.Location)
                reference_path = os.path.join(ifc_file_dir, document.Location)
                reference_path = os.path.normpath(reference_path)
                drawings_data.append({"name": reference_name, "path": reference_path})

            cls.send_webui_data(
                data={"drawings": drawings_data, "sheets": sheets_data}, data_key="drawings_data", event="drawings_data"
            )

    @classmethod
    def open_web_browser(cls, port: int, page: str = "") -> None:
        """
        Opens a web browser and navigates to the specified URL.

        :param port: The port number to be used in the URL.
        :param page: The page name to be appended to the URL. Default is an empty string which points to the index page.
        """
        webbrowser.open(f"http://127.0.0.1:{port}/{page}")

    @classmethod
    def send_theme_data(cls) -> None:
        """
        this method retrieves the theme colors from Blender preferences,
        calculates the mixed colors, and sends the theme data to the Web UI.
        """

        def to_tuple(theme: Union[Color, bpy.types.bpy_prop_array[float]]) -> tuple[float, ...]:
            return tuple(theme[:])

        def mix_colors(color1, color2):
            alpha1 = color1[3] * 255 if len(color1) > 3 else 255
            alpha2 = color2[3] * 255 if len(color2) > 3 else 255

            alpha = 255 - ((255 - alpha1) * (255 - alpha2) / 255)
            red = (color1[0] * (255 - alpha2) + color2[0] * alpha2) / 255
            green = (color1[1] * (255 - alpha2) + color2[1] * alpha2) / 255
            blue = (color1[2] * (255 - alpha2) + color2[2] * alpha2) / 255
            return red, green, blue, alpha / 255

        assert (blender_preferences := bpy.context.preferences)
        blender_theme = blender_preferences.themes[0]
        prefs = blender_theme.preferences.space

        if tool.Blender.BLENDER_5 or TYPE_CHECKING:
            theme_ui = blender_theme.user_interface
            theme_regions = blender_theme.regions
            panel_header, panel_back, panel_sub_back = (
                theme_ui.panel_header,
                theme_ui.panel_back,
                theme_ui.panel_sub_back,
            )
            tab_back, tab_outline = theme_regions.sidebars.tab_back, theme_ui.wcol_tab.outline
        else:
            # Removed in Blender 5.0.
            panel = prefs.panelcolors
            tab_back, tab_outline = prefs.tab_back, prefs.tab_outline
            panel_header, panel_back, panel_sub_back = panel.header, panel.back, panel.sub_back

        view_3d = blender_theme.view_3d
        top_bar = blender_theme.topbar.space
        info = blender_theme.info
        outliner = blender_theme.outliner
        ui = blender_theme.user_interface
        # Since Blender 5.3 `header_text` was removed and Blender relies on just `text`.
        top_bar_header_text = top_bar.text if bpy.app.version >= (5, 3) else top_bar.header_text

        theme = {
            "window_background": prefs.back[:],
            "text": to_tuple(prefs.text),
            "tab_background": to_tuple(tab_back),
            "tab_outline": to_tuple(tab_outline),
            "panel_header": to_tuple(panel_header),
            "panel_background": mix_colors(to_tuple(panel_back), to_tuple(panel_sub_back)),
            "top_bar_header": to_tuple(top_bar.header),
            "top_bar_header_text": to_tuple(top_bar_header_text),
            "active_object": to_tuple(view_3d.object_active),
            "selected_object": to_tuple(view_3d.object_selected),
            "info_warning": to_tuple(info.info_warning_text),
            "odd_row": to_tuple(outliner.space.back),
            "even_row": mix_colors(to_tuple(outliner.space.back), to_tuple(outliner.row_alternate)),
            "active_highlight": to_tuple(outliner.active),
            "active_text_highlight": to_tuple(outliner.active_object),
            "button_background": to_tuple(ui.wcol_tool.inner),
            "button_test": to_tuple(ui.wcol_tool.text),
            "button_border": to_tuple(ui.wcol_tool.outline),
        }
        cls.send_webui_data(theme, "theme", "theme_data", use_web_data=False)

    @classmethod
    async def sio_connect(cls, url: str) -> None:
        """
        Asynchronously establishes a WebSocket connection and sets up event listeners.

        This method connects to the specified URL using WebSocket transport and registers
        an event listener for the `web_operator` event within the `/blender` namespace.

        :param url: The URL of the WebSocket server to connect to.
        """
        await sio.connect(url, transports=["websocket"], namespaces="/blender")
        sio.on("web_operator", cls.sio_listen_web_operator, namespace="/blender")

    @classmethod
    async def sio_disconnect(cls) -> None:
        """
        Asynchronously disconnects the WebSocket connection.

        This method terminates the active WebSocket connection established by the `sio_connect` method.
        """
        await sio.disconnect()

    @classmethod
    async def sio_send(cls, data: Any, event: str = "data", namespace: str = "/blender") -> None:
        """
        Asynchronously sends data to the WebSocket server.

        This method emits an event with the provided data to the WebSocket server within the specified namespace.

        :param data: The data to send to the WebSocket server.
        :param event: The WebSocket event to emit. Defaults to "data".
        :param namespace: The namespace for the WebSocket event. Defaults to "/blender".
        """
        await sio.emit(event, data, namespace=namespace)

    @classmethod
    async def sio_listen_web_operator(cls, data: dict) -> None:
        """
        Asynchronously handles incoming `web_operator` events from the WebSocket server.

        This method receives data from the WebSocket server and attempts to place it into the
        `web_operator_queue`. If the queue is full, the data is discarded.

        :param data: The data received from the `web_operator` event.
        """
        try:
            web_operator_queue.put_nowait(data)
        except queue.Full:
            pass

    @classmethod
    def set_is_running(cls, is_running: bool) -> None:
        props = tool.Web.get_web_props()
        props.is_running = is_running

    @classmethod
    def set_is_connected(cls, is_connected: bool) -> None:
        props = tool.Web.get_web_props()
        props.is_connected = is_connected


class AsyncioThread(threading.Thread):
    def __init__(self, *args, loop=None, **kwargs):
        """
        Initialize an instance of AsyncioThread.

        This class represents a thread that runs an asyncio event loop. It is used to handle asynchronous tasks
        in a separate thread from the main thread.

        :param args: Variable length argument list. These arguments are passed to the superclass constructor.
        :param loop: An existing asyncio event loop. If None, a new event loop is created.
        :param kwargs: Arbitrary keyword arguments. These arguments are passed to the superclass constructor.
        """
        super().__init__(*args, **kwargs)
        self.loop = loop or asyncio.new_event_loop()
        self.running = False

    def run(self):
        """
        Start the asyncio event loop and mark the thread as running.
        """
        self.running = True
        self.loop.run_forever()

    def run_coro(self, coro) -> Any:
        """
        Run a coroutine in the asyncio event loop from a separate thread.

        :param coro: The coroutine to be run.

        :return: The result of the coroutine.
        """
        return asyncio.run_coroutine_threadsafe(coro, loop=self.loop).result()

    def stop(self) -> None:
        """
        Stop the asyncio event loop and join the thread.
        """
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.join()
        self.running = False
