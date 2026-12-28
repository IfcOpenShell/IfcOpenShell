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

import bpy
import pytest

import bonsai.tool.web
from bonsai.tool.web import Web as subject
from test.bim.bootstrap import NewFile


class TestDisconnectWithoutAThread(NewFile):
    """Disconnecting when the connection has already gone.

    The websocket server outlives the Blender that started it, so a second
    Blender reuses it and inherits a connection that can disappear underneath it.
    What is left is a scene that says "connected" and no thread to disconnect.

    Both buttons in the Web UI panel are then dead: this one raised
    AttributeError, and Connect returns early because it reads the same flag. The
    panel could only be recovered from the Python console or by restarting
    Blender, which is not something to ask of someone whose server merely
    restarted.
    """

    def test_it_does_not_raise_when_the_thread_has_gone(self):
        bonsai.tool.web.ws_thread = None
        bonsai.tool.web.sio = None
        subject.set_is_connected(True)

        subject.disconnect_websocket_server()

        assert subject.get_web_props().is_connected is False

    def test_it_clears_the_client_as_well(self):
        # Left set, the next connect would build a second client beside it.
        bonsai.tool.web.ws_thread = None
        bonsai.tool.web.sio = object()
        subject.set_is_connected(True)

        subject.disconnect_websocket_server()

        assert bonsai.tool.web.sio is None
        assert bonsai.tool.web.ws_thread is None

    def test_a_live_thread_is_still_stopped(self):
        # The ordinary path has to keep working: a real connection is asked to
        # disconnect and its thread stopped, not just forgotten.
        calls = []

        class FakeThread:
            def run_coro(self, coro):
                calls.append("run_coro")
                coro.close()  # never awaited, and an unawaited coroutine warns

            def stop(self):
                calls.append("stop")

        bonsai.tool.web.ws_thread = FakeThread()
        bonsai.tool.web.sio = object()
        subject.set_is_connected(True)

        subject.disconnect_websocket_server()

        assert calls == ["run_coro", "stop"]
        assert bonsai.tool.web.ws_thread is None
        assert bonsai.tool.web.sio is None
        assert subject.get_web_props().is_connected is False

    @pytest.fixture(autouse=True)
    def _leave_the_module_as_it_was(self):
        # These are module globals, so a test that set them would otherwise leak
        # into whatever runs next in the same Blender.
        yield
        bonsai.tool.web.ws_thread = None
        bonsai.tool.web.sio = None


class TestRestoreConnectionState(NewFile):
    """WebProperties mirrors the client; it is not state of its own.

    `is_connected` is saved in the .blend, so a file saved while connected
    reopens claiming a connection that is not there - and then Connect returns
    early on the flag and Disconnect has nothing to disconnect. Loading a project
    is the same fault the other way up: it replaces the scene, so the flag reads
    False while the client is still connected, and the next connect would build a
    second client beside the first.

    Both directions are written from the client, which is what these cover.
    Reported upstream as IfcOpenShell/IfcOpenShell#10675.
    """

    class FakeClient:
        def __init__(self, connected):
            self.connected = connected

    def test_a_file_that_says_connected_without_a_client_is_corrected(self):
        bonsai.tool.web.sio = None
        subject.set_is_connected(True)

        subject.restore_connection_state()

        assert subject.get_web_props().is_connected is False

    def test_a_client_that_gave_up_reconnecting_is_not_a_connection(self):
        # `sio is not None` is not the question: the client outlives its server.
        bonsai.tool.web.sio = self.FakeClient(connected=False)
        subject.set_is_connected(True)

        subject.restore_connection_state()

        assert subject.get_web_props().is_connected is False

    def test_a_live_client_outlives_the_scene_that_replaced_its_props(self):
        bonsai.tool.web.sio = self.FakeClient(connected=True)
        bonsai.tool.web.connected_port = 8080
        subject.set_is_connected(False)

        subject.restore_connection_state()

        props = subject.get_web_props()
        assert props.is_connected is True
        assert props.webserver_port == 8080

    def test_a_server_this_blender_never_started_is_not_running(self):
        # `is_running` is this Blender's own process handle, which a loaded file
        # cannot know either.
        bonsai.tool.web.sio = None
        bonsai.tool.web.ws_process = None
        subject.get_web_props().is_running = True

        subject.restore_connection_state()

        assert subject.get_web_props().is_running is False

    @pytest.fixture(autouse=True)
    def _leave_the_module_as_it_was(self):
        yield
        bonsai.tool.web.sio = None
        bonsai.tool.web.ws_thread = None
        bonsai.tool.web.connected_port = None
        # The connected case registers the queue timer, which is persistent and
        # would otherwise keep running after the suite.
        timer = bonsai.tool.web.queue_timer
        if timer is not None and bpy.app.timers.is_registered(timer):
            bpy.app.timers.unregister(timer)


class TestSendWebuiDataWithoutAServer(NewFile):
    """Every IFC operator pushes UI data when it ends, so a client whose server
    has gone must not make the operator fail with BadNamespaceError."""

    class FakeThread:
        def __init__(self):
            self.calls = 0

        def run_coro(self, coro):
            self.calls += 1
            coro.close()

    class FakeClient:
        def __init__(self, namespaces):
            self.namespaces = namespaces

    def test_it_does_not_send_when_the_namespace_is_not_connected(self):
        bonsai.tool.web.ws_thread = thread = self.FakeThread()
        bonsai.tool.web.sio = self.FakeClient({})

        subject.send_webui_data(use_web_data=False)

        assert thread.calls == 0

    def test_it_sends_when_connected(self):
        bonsai.tool.web.ws_thread = thread = self.FakeThread()
        bonsai.tool.web.sio = self.FakeClient({"/blender": "sid"})

        subject.send_webui_data(use_web_data=False)

        assert thread.calls == 1

    @pytest.fixture(autouse=True)
    def _leave_the_module_as_it_was(self):
        yield
        bonsai.tool.web.ws_thread = None
        bonsai.tool.web.sio = None
