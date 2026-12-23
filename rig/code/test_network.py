"""Tests of stm32_network.py, with recorded outputs of the system commands.

    python -m unittest test_network        (from this folder)

Nothing on the PC is changed: PowerShell, nmcli and ip are replaced by fakes.
"""

import base64
import contextlib
import io
import ipaddress
import json
import os
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import stm32_network as net

WINDOWS_ADAPTERS = json.dumps([
    {"name": "Ethernet", "description": "Intel(R) Ethernet Connection", "status": "Up",
     "media": "802.3", "dhcp": "Enabled", "addresses": ["10.0.0.12/24"],
     "gateways": ["10.0.0.1", "10.0.0.1"], "dns": ["10.0.0.53"]},
    {"name": "Wi-Fi", "description": "Intel(R) Wi-Fi 6E AX211", "status": "Up",
     "media": "Native 802.11", "dhcp": "Enabled", "addresses": ["192.168.0.20/24"],
     "gateways": ["192.168.0.1"], "dns": ["192.168.0.1"]},
])


class FakeRunner:
    """Records the commands; answers PowerShell scripts or commands by content."""

    def __init__(self, answers):
        self.answers = answers  # list of (text found in the command or script, output)
        self.calls = []

    def __call__(self, command, input_text=None):
        text = " ".join(command) + "\n" + (input_text or "")
        if "-EncodedCommand" in command:
            encoded = command[command.index("-EncodedCommand") + 1]
            text += base64.b64decode(encoded).decode("utf-16-le")
        self.calls.append(text)
        for key, output in self.answers:
            if key in text:
                return output
        return ""


def config():
    return net.read_config(Path(__file__).with_name("network_config.txt"))


class TestConfig(unittest.TestCase):
    def test_reads_network_config(self):
        c = config()
        self.assertEqual((c["client"], c["prefix"], c["server"], c["port"]),
                         ("192.168.1.100", 24, "192.168.1.113", 1977))

    def test_rejects_a_server_outside_the_network(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "network_config.txt"
            path.write_text("IP address of client: 192.168.1.100\nSubnet mask: 255.255.255.224\n"
                            "The address of the TCP/IP server is: 192.168.1.200\n")
            with self.assertRaises(ValueError):
                net.read_config(path)


class TestWindows(unittest.TestCase):
    def backend(self, extra=()):
        runner = FakeRunner([("Get-NetAdapter", WINDOWS_ADAPTERS), *extra])
        return net.WindowsBackend(runner), runner

    def test_adapters(self):
        backend, _ = self.backend()
        ethernet, wifi = backend.adapters()
        self.assertFalse(ethernet.wireless)
        self.assertTrue(wifi.wireless)
        self.assertTrue(ethernet.dhcp)
        self.assertEqual(ethernet.gateways, ["10.0.0.1"])  # duplicates removed

    def test_route(self):
        backend, _ = self.backend([("Find-NetRoute", json.dumps(
            {"alias": "Ethernet", "source": "192.168.1.100", "nexthop": "0.0.0.0"}))])
        self.assertEqual(backend.route("192.168.1.113"), ("Ethernet", "192.168.1.100", None))

    def test_apply_sets_the_address_without_gateway_or_dns(self):
        backend, runner = self.backend()
        ethernet = backend.adapters()[0]
        backend.apply(ethernet, config())
        script = runner.calls[-1]
        self.assertIn("Set-NetIPInterface -InterfaceAlias 'Ethernet' -AddressFamily IPv4 -Dhcp Disabled", script)
        self.assertIn("-IPAddress '192.168.1.100' -PrefixLength 24", script)
        self.assertNotIn("-DefaultGateway", script)
        self.assertIn("-ResetServerAddresses", script)
        self.assertIn("Remove-NetRoute", script)

    def test_restore(self):
        backend, runner = self.backend()
        backend.restore("Ethernet", {"dhcp": True, "addresses": [], "gateways": [], "dns": []})
        self.assertIn("-Dhcp Enabled", runner.calls[-1])
        backend.restore("Ethernet", {"dhcp": False, "addresses": ["10.0.0.12/24"],
                                     "gateways": ["10.0.0.1"], "dns": ["10.0.0.53", "10.0.0.54"]})
        script = runner.calls[-1]
        self.assertIn("-IPAddress '10.0.0.12' -PrefixLength 24 -DefaultGateway '10.0.0.1'", script)
        self.assertIn("-ServerAddresses @('10.0.0.53','10.0.0.54')", script)

    def test_scripts_are_encoded(self):
        backend, runner = self.backend()
        backend.adapters()
        self.assertIn("-EncodedCommand", runner.calls[-1].split("\n")[0])
        self.assertIn("Get-NetAdapter", runner.calls[-1])

    def test_clixml_errors_are_cleaned(self):
        message = ('powershell failed: #< CLIXML <Objs><S S="Error">Access is denied._x000D__x000A_</S>'
                   '<S S="Error">At line:3 char:1_x000D__x000A_</S></Objs>')
        self.assertEqual(net.clean_powershell_error(message),
                         "powershell failed: Access is denied. At line:3 char:1")

    def test_names_are_quoted(self):
        backend, runner = self.backend()
        backend.set_dhcp("Lab's cable")
        self.assertIn("-InterfaceAlias 'Lab''s cable'", runner.calls[-1])


NMCLI_DEVICES = ("eth0:ethernet:connected:Wired connection 1\nwlan0:wifi:connected:Home\\: 5G\n"
                 "lo:loopback:connected (externally):lo\n"
                 "eth1:ethernet:connecting (getting IP configuration):Wired connection 2\n"
                 "eth2:ethernet:unavailable:--\n")
IP_ADDR = ("1: lo    inet 127.0.0.1/8 scope host lo\n"
           "2: eth0    inet 10.0.0.12/24 brd 10.0.0.255 scope global eth0\n"
           "3: wlan0    inet 192.168.0.20/24 brd 192.168.0.255 scope global wlan0\n")
IP_DEFAULT = "default via 10.0.0.1 dev eth0 proto dhcp\ndefault via 192.168.0.1 dev wlan0 proto dhcp\n"


class TestLinux(unittest.TestCase):
    def backend(self, profiles="Wired connection 1\nHome\\: 5G\n"):
        runner = FakeRunner([("device status", NMCLI_DEVICES), ("ipv4.method", "auto\n"),
                             ("addr show", IP_ADDR),
                             ("route show default", IP_DEFAULT),
                             ("route get", "192.168.1.113 dev eth0 src 192.168.1.100 uid 1000\n"),
                             ("NAME connection show", profiles)])
        return net.LinuxBackend(runner), runner

    def test_adapters_and_route(self):
        backend, _ = self.backend()
        eth0, wlan0, eth1, eth2 = backend.adapters()
        self.assertEqual((eth0.name, eth0.wireless, eth0.connection), ("eth0", False, "Wired connection 1"))
        self.assertTrue(eth0.dhcp)
        # a cable to a device without DHCP: NetworkManager keeps "connecting", the link is up
        self.assertTrue(eth1.up)
        self.assertFalse(eth2.up)  # no carrier
        self.assertIsNone(eth2.dhcp)
        self.assertIn("no cable", eth2.describe())
        self.assertEqual(eth0.addresses, ["10.0.0.12/24"])
        self.assertEqual(eth0.gateways, ["10.0.0.1"])
        self.assertEqual((wlan0.wireless, wlan0.connection), (True, "Home: 5G"))
        self.assertEqual(backend.route("192.168.1.113"), ("eth0", "192.168.1.100", None))

    def test_apply_creates_then_modifies_the_profile(self):
        backend, runner = self.backend()
        eth0 = backend.adapters()[0]
        backend.apply(eth0, config())
        add = next(c for c in runner.calls if "connection add" in c)
        self.assertIn("ipv4.addresses 192.168.1.100/24", add)
        self.assertIn("ipv4.never-default yes", add)
        self.assertIn("connection.interface-name eth0", add)
        self.assertIn("connection up stm32-rig ifname eth0", runner.calls[-1])
        backend, runner = self.backend(profiles="Wired connection 1\nstm32-rig\n")
        backend.apply(eth0, config())
        self.assertTrue(any("connection modify stm32-rig" in c for c in runner.calls))

    def test_restore_brings_the_previous_connection_back(self):
        backend, runner = self.backend()
        backend.restore("eth0", {"connection": "Wired connection 1"})
        self.assertIn("connection down stm32-rig", runner.calls[0])
        self.assertIn("connection up Wired connection 1 ifname eth0", runner.calls[-1])
        backend.restore("eth0", {"connection": None})
        self.assertIn("device connect eth0", runner.calls[-1])


class FakeBackend:
    def __init__(self, adapters, route=None):
        self._adapters = adapters
        self._route = route
        self.applied, self.restored = [], []

    def adapters(self):
        return self._adapters

    def route(self, server):
        return self._route

    def save(self, adapter):
        return {"dhcp": adapter.dhcp, "addresses": adapter.addresses}

    def apply(self, adapter, cfg):
        self.applied.append(adapter.name)
        adapter.addresses = [f"{cfg['client']}/{cfg['prefix']}"]
        adapter.dhcp = False

    def restore(self, name, saved):
        self.restored.append((name, saved))


def adapters():
    return [net.Adapter("Ethernet", False, True, True, ["10.0.0.12/24"], ["10.0.0.1"]),
            net.Adapter("Wi-Fi", True, True, True, ["192.168.0.20/24"], ["192.168.0.1"])]


class TestCommands(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        patcher = mock.patch.object(net, "state_dir", lambda: Path(self.folder.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.folder.cleanup)

    def quiet(self, function, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = function(*args)
        return code, out.getvalue()

    def test_choose_adapter(self):
        a = adapters()
        self.assertEqual(net.choose_adapter(a).name, "Ethernet")
        with self.assertRaisesRegex(net.NetworkError, "wireless"):
            net.choose_adapter(a, "Wi-Fi")
        with self.assertRaisesRegex(net.NetworkError, "several wired"):
            net.choose_adapter(a + [net.Adapter("Ethernet 2", False, False, True, [])])
        with self.assertRaisesRegex(net.NetworkError, "no adapter named"):
            net.choose_adapter(a, "eth9")

    def test_apply_warns_only_without_link(self):
        a = adapters()
        _, out = self.quiet(net.command_apply, FakeBackend(a), config())
        self.assertNotIn("No link", out)
        net.state_file("Ethernet").unlink()
        a[0].up = False
        _, out = self.quiet(net.command_apply, FakeBackend(a), config())
        self.assertIn("No link", out)

    def test_apply_saves_once_and_restore_puts_it_back(self):
        backend = FakeBackend(adapters())
        self.quiet(net.command_apply, backend, config())
        saved_path = net.state_file("Ethernet")
        first = json.loads(saved_path.read_text())["settings"]
        self.assertEqual(first, {"dhcp": True, "addresses": ["10.0.0.12/24"]})
        # A second apply keeps the first saved settings, not the STM32 ones
        _, out = self.quiet(net.command_apply, backend, config())
        self.assertIn("already saved", out)
        self.assertEqual(json.loads(saved_path.read_text())["settings"], first)
        self.quiet(net.command_restore, backend, config())
        self.assertEqual(backend.restored, [("Ethernet", first)])
        self.assertFalse(saved_path.exists())
        with self.assertRaisesRegex(net.NetworkError, "no saved settings"):
            net.command_restore(backend, config())

    def check(self, route, listening=True, on_network=True):
        server = socket.socket()
        server.bind(("127.0.0.1", 0))
        if listening:
            server.listen()
            threading.Thread(target=lambda: server.accept()[0].close(), daemon=True).start()
        port = server.getsockname()[1]
        a = adapters()
        if on_network:
            a[0].addresses = ["127.0.0.2/8"]
        cfg = {"client": "127.0.0.2", "prefix": 8, "network": ipaddress.IPv4Network("127.0.0.0/8"),
               "server": "127.0.0.1", "port": port}
        try:
            return self.quiet(net.command_check, FakeBackend(a, route), cfg)
        finally:
            server.close()

    def test_check_ok(self):
        code, out = self.check(("Ethernet", "127.0.0.2", None))
        self.assertEqual(code, 0)
        self.assertIn("The PC can reach the STM32.", out)
        self.assertNotIn("PROBLEM", out)

    def test_check_reports_the_problems(self):
        code, out = self.check(("Wi-Fi", "192.168.0.20", "192.168.0.1"), listening=False,
                               on_network=False)
        self.assertEqual(code, 1)
        self.assertIn("no adapter has an address", out)
        self.assertIn("goes through a gateway", out)
        self.assertIn("wireless adapter Wi-Fi", out)
        self.assertIn("refused", out)


if __name__ == "__main__":
    unittest.main()
