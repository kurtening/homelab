import importlib.util
from importlib.machinery import SourceFileLoader
import json
import os
from pathlib import Path
import socket
import tempfile
import time
import unittest
from unittest.mock import patch

from aiohttp.test_utils import AioHTTPTestCase
import panel

loader = SourceFileLoader("display", str(Path(__file__).with_name("sunshine-display")))
d = importlib.util.module_from_spec(importlib.util.spec_from_loader("display", loader))
loader.exec_module(d)


class Panel(AioHTTPTestCase):
    async def get_application(self):
        return panel.application("owner", "https://example.invalid:8443")

    async def test_identity_and_mutations(self):
        for headers in ({}, {"Tailscale-User-Login": "guest"}):
            self.assertEqual((await self.client.get("/", headers=headers)).status, 403)
        headers = {"Tailscale-User-Login": "owner"}
        page = await self.client.get("/", headers=headers)
        token = (await page.text()).split("'X-Display-Token':'")[1].split("'")[0]
        with patch.object(panel, "command", return_value={}) as call:
            async def post(action="remote"):
                return (await self.client.post("/action/" + action, headers=headers)).status
            self.assertEqual(await post(), 403)
            headers["X-Display-Token"] = token
            headers["Origin"] = "https://other.invalid"
            self.assertEqual(await post(), 403)
            headers["Origin"] = "https://example.invalid:8443"
            self.assertEqual(await post("rollback"), 404)
            call.assert_not_called()
            self.assertEqual(await post(), 200)
            call.assert_awaited_once_with("remote")


class Display(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ("ACTIVE", "PENDING", "RESULT", "TILES", "OWNED"):
            self.enterContext(patch.object(d, name, self.root / name))
        for name in ("apply_mode", "ready", "stream", "run", "enabled"):
            setattr(self, name, self.enterContext(patch.object(d, name)))
        self.enabled.return_value = False
        self.ready.return_value = True
        self.enterContext(patch.object(d, "connector", return_value=self.root))
        (self.root / "connector_id").write_text("42")
        self.state = dict(user="test", phase="local", boot_id="accepted")
        self.stream.return_value = True, True, "42"

    def action(self, name):
        return d.control(self.state, name)

    def test_two_manual_trials_then_tile(self):
        for target in ("remote", "local"):
            self.action(target)
            self.action("check")
            self.assertIsNotNone(d.pending())
            self.action("accept")
            self.assertIsNone(d.pending())
        with self.assertRaises(RuntimeError):
            self.action("tile-remote")
        d.TILES.touch()
        self.action("tile-remote")
        self.apply_mode.assert_called_with(self.state, "remote", False)
        self.action("check")
        self.assertEqual(self.state["phase"], "persistent")

    def test_idempotent_and_overlap(self):
        self.action("local")
        self.run.assert_not_called()
        self.action("remote")
        with self.assertRaises(RuntimeError):
            self.action("remote")
        self.action("cancel")
        self.assertEqual(self.state["phase"], "local")

    def test_probe_only_and_wrong_capture(self):
        self.action("remote")
        self.stream.return_value = True, False, None
        with self.assertRaises(RuntimeError):
            self.action("accept")
        self.stream.return_value = True, True, "999"
        self.action("check")
        self.assertIsNone(d.pending())
        self.assertEqual(self.state["phase"], "local")

    def test_timeout_and_fallback(self):
        self.state["phase"] = "persistent"
        self.action("local")
        self.apply_mode.side_effect = [RuntimeError(), None]
        with patch.object(time, "monotonic", return_value=d.pending()["until"] + 1):
            self.action("expire")
        self.assertIsNone(d.pending())
        self.assertEqual(self.state["phase"], "local")

    def test_attach_failure(self):
        self.apply_mode.side_effect = [RuntimeError(), None]
        with self.assertRaises(RuntimeError):
            self.action("remote")
        self.assertIsNone(d.pending())
        self.apply_mode.assert_called_with(self.state, "local", True)

    def test_no_stale_capture(self):
        with patch.object(d, "stream", original_stream):
            for tail, expected in (("", None), ("Found connector ID [42]", "42"),
                                   ("Found connector ID [42] CLIENT DISCONNECTED", None)):
                with patch.object(d, "as_user") as query:
                    query.side_effect = [type("R", (), {"stdout": value}) for value in
                                         ("a"*32, "active", "Found connector ID [9] CLIENT CONNECTED " + tail)]
                    self.assertEqual(d.stream(self.state, 123)[2], expected)
                    self.assertIn("@123.000000", query.call_args.args)

    def test_socket_restricts_panel_commands(self):
        self.enterContext(patch.object(d, "STATE", self.root))
        d.save_state(self.state)
        with patch.object(d.pwd, "getpwnam") as account, patch.object(d, "restart") as restart:
            account.return_value.pw_uid = os.getuid()
            for action in ("restart", "rollback", "tile-local"):
                server, client = socket.socketpair()
                with server, client, patch.object(socket, "fromfd", return_value=server.dup()):
                    client.sendall((action + "\n").encode())
                    if action == "restart":
                        d.dispatch()
                        self.assertEqual(client.recv(256), b"{}\n")
                    else:
                        with self.assertRaises(RuntimeError):
                            d.dispatch()
            restart.assert_called_once_with("test")

    def test_unconfirmed_boot_does_not_change_saved_mode(self):
        self.action("remote")
        with patch.object(d, "boot_id", return_value="other-boot"):
            self.assertIsNone(d.pending())
            self.action("check")
        self.assertEqual(self.state["phase"], "local")

    def test_at_desk_confirmation(self):
        self.state["phase"] = "persistent"
        self.action("local")
        self.stream.return_value = True, False, None
        self.action("accept")
        self.assertEqual(self.state["phase"], "local")

    def test_apps_preserve_original(self):
        directory = self.root / "sunshine"
        directory.mkdir()
        source = directory / "apps.json"
        data = {"apps": [{"name": "Steam Big Picture", "prep-cmd": [
            {"do": "steam"}, {"do": "xrandr --output HDMI-1"}]}]}
        source.write_text(json.dumps(data))
        d.TILES.touch()
        with patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root), XDG_RUNTIME_DIR=str(self.root)):
            apps = json.loads(d.remote_apps().read_text())["apps"]
        self.assertEqual(json.loads(source.read_text()), data)
        self.assertEqual(len(apps), 3)
        self.assertEqual(apps[0]["prep-cmd"], [{"do": "steam"}])


original_stream = d.stream
if __name__ == "__main__":
    unittest.main()
