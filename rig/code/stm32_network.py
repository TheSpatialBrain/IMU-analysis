#!/usr/bin/env python3
"""Network settings of the PC for the STM32 of the two-motor rig.

The STM32 is connected to the PC by a direct Ethernet cable. This script
switches the Ethernet adapter of the PC to the settings of the STM32 network
(network_config.txt), puts back its previous settings, and diagnoses the
connection:

    python stm32_network.py list      # the network adapters
    python stm32_network.py check     # can the PC reach the STM32? (changes nothing)
    python stm32_network.py apply     # save the current settings, set the STM32 ones
    python stm32_network.py restore   # put the saved settings back

`apply` and `restore` change a network adapter, which needs administrator
rights: on Windows, a window asks for them (UAC) and shows the result; on
Linux, run them with sudo if NetworkManager refuses. With several wired
adapters, name the one to use: `apply --adapter "Ethernet 2"`. Wireless
adapters are never changed.

The STM32 settings: the address and mask of the PC from network_config.txt,
with no gateway and no DNS server (a direct cable leads nowhere else, and a
gateway on it could take the internet traffic away from the Wi-Fi).

Windows: PowerShell (NetTCPIP cmdlets). Linux: NetworkManager (nmcli), with a
connection profile "stm32-rig". Python 3.8+, standard library only.
"""

import argparse
import base64
import html
import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

CONFIG_FILE = Path(__file__).resolve().with_name("network_config.txt")
DEFAULTS = {"client": "192.168.1.100", "mask": "255.255.255.0",
            "server": "192.168.1.113", "port": 1977}
LINUX_PROFILE = "stm32-rig"


class NetworkError(Exception):
    """A setting cannot be read or changed; the message says why."""


# Settings ----

def read_config(path=CONFIG_FILE):
    """Address and mask of the PC, address and port of the STM32."""
    config = dict(DEFAULTS)
    patterns = {
        "client": r"IP address of client:\s*([\d.]+)",
        "mask": r"Subnet mask:\s*([\d.]+)",
        "server": r"address of the TCP/IP server is:\s*([\d.]+)",
        "port": r"port for the TCP/IP connection is\s*(\d+)",
    }
    path = Path(path)
    if path.exists():
        text = path.read_text(encoding="utf-8", errors="replace")
        for key, pattern in patterns.items():
            match = re.search(pattern, text)
            if match:
                config[key] = match.group(1)
    config["port"] = int(config["port"])
    for key in ("client", "mask", "server"):
        ipaddress.IPv4Address(config[key])  # raises ValueError if malformed
    network = ipaddress.IPv4Network(f"{config['client']}/{config['mask']}", strict=False)
    config["prefix"] = network.prefixlen
    config["network"] = network
    if ipaddress.IPv4Address(config["server"]) not in network:
        raise ValueError(f"the STM32 ({config['server']}) is not on the network of the PC "
                         f"({network}): check {path.name}")
    return config


def state_dir():
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
    return base / "stm32_rig"


def state_file(adapter):
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", adapter)
    return state_dir() / f"network_{safe}.json"


# Running system commands ----

def run(command, input_text=None):
    """Run a command; return its standard output, or raise NetworkError."""
    try:
        result = subprocess.run(command, input=input_text, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=60)
    except FileNotFoundError:
        raise NetworkError(f"command not found: {command[0]}") from None
    except subprocess.TimeoutExpired:
        raise NetworkError(f"no answer from: {' '.join(command)}") from None
    if result.returncode != 0:
        message = (result.stderr or result.stdout).strip()
        raise NetworkError(f"{command[0]} failed: {message}")
    return result.stdout


class Adapter:
    """A network adapter and its IPv4 settings."""

    def __init__(self, name, wireless, up, dhcp, addresses, gateways=(), dns=(),
                 description="", connection=None):
        self.name = name
        self.wireless = wireless
        self.up = up                        # link: cable connected, or Wi-Fi associated
        self.dhcp = dhcp                    # True, False, or None if unknown
        self.addresses = list(addresses)    # "a.b.c.d/prefix"
        self.gateways = list(dict.fromkeys(gateways))
        self.dns = list(dict.fromkeys(dns))
        self.description = description
        self.connection = connection        # NetworkManager connection (Linux)

    def interfaces(self):
        return [ipaddress.IPv4Interface(a) for a in self.addresses]

    def describe(self):
        kind = "wireless" if self.wireless else "wired"
        if self.wireless:
            state = "connected" if self.up else "not connected"
        else:
            state = "cable connected" if self.up else "no cable (or device off)"
        mode = {True: "automatic (DHCP)", False: "manual", None: "?"}[self.dhcp]
        lines = [f"{self.name} ({kind}, {state}{', ' + self.description if self.description else ''})",
                 f"    addresses: {', '.join(self.addresses) or 'none'}; settings: {mode}"]
        if self.gateways:
            lines.append(f"    gateway: {', '.join(self.gateways)}")
        if self.dns:
            lines.append(f"    DNS: {', '.join(self.dns)}")
        if self.connection:
            lines.append(f"    NetworkManager connection: {self.connection}")
        return "\n".join(lines)


# Windows ----

def ps_quote(text):
    return "'" + str(text).replace("'", "''") + "'"


def clean_powershell_error(message):
    """The text of the errors, if PowerShell wrapped them in CLIXML."""
    if "CLIXML" not in message:
        return message
    parts = re.findall(r'<S S="Error">(.*?)</S>', message, flags=re.S)
    text = "".join(html.unescape(p) for p in parts).replace("_x000D__x000A_", "\n")
    return "powershell failed: " + " ".join(text.split())


class WindowsBackend:
    def __init__(self, runner=run):
        self.run = runner

    def powershell(self, script):
        """Run a PowerShell script (passed encoded, as one block); return its output."""
        script = ("$ProgressPreference = 'SilentlyContinue'\n"
                  "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8\n" + script)
        encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        try:
            return self.run(["powershell", "-NoProfile", "-NonInteractive",
                             "-EncodedCommand", encoded])
        except NetworkError as exc:
            raise NetworkError(clean_powershell_error(str(exc))) from None

    def adapters(self):
        script = r"""
$list = @(Get-NetAdapter | ForEach-Object {
  $a = $_
  $ipif = Get-NetIPInterface -InterfaceIndex $a.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue
  [pscustomobject]@{
    name = $a.Name; description = $a.InterfaceDescription; status = [string]$a.Status
    media = [string]$a.PhysicalMediaType
    dhcp = if ($ipif) { [string]$ipif.Dhcp } else { $null }
    addresses = @(Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue |
                  ForEach-Object { "$($_.IPAddress)/$($_.PrefixLength)" })
    gateways = @(Get-NetRoute -InterfaceIndex $a.ifIndex -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue |
                 ForEach-Object { $_.NextHop })
    dns = @((Get-DnsClientServerAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue).ServerAddresses)
  }
})
ConvertTo-Json -InputObject $list -Depth 4 -Compress
"""
        return [self._adapter(d) for d in json.loads(self.powershell(script) or "[]")]

    @staticmethod
    def _adapter(d):
        media = (d.get("media") or "").lower()
        wireless = "802.11" in media or "wireless" in media or "wi-fi" in (d.get("description") or "").lower()
        dhcp = {"Enabled": True, "Disabled": False}.get(d.get("dhcp"))
        return Adapter(d["name"], wireless, d.get("status") == "Up", dhcp,
                       [a for a in (d.get("addresses") or []) if a],
                       [g for g in (d.get("gateways") or []) if g and g != "0.0.0.0"],
                       [s for s in (d.get("dns") or []) if s], d.get("description") or "")

    def route(self, server):
        """(adapter name, source address, next hop) of the route to the server."""
        script = f"""
$r = @(Find-NetRoute -RemoteIPAddress {ps_quote(server)} -ErrorAction SilentlyContinue)
$ip = $r | Where-Object {{ $_.IPAddress }} | Select-Object -First 1
$rt = $r | Where-Object {{ $_.NextHop }} | Select-Object -First 1
ConvertTo-Json -Compress -InputObject ([pscustomobject]@{{ alias = $rt.InterfaceAlias; source = $ip.IPAddress; nexthop = $rt.NextHop }})
"""
        d = json.loads(self.powershell(script) or "{}")
        if not d.get("alias"):
            return None
        hop = d.get("nexthop")
        return d["alias"], d.get("source"), None if hop in (None, "0.0.0.0") else hop

    def is_admin(self):
        try:
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except (AttributeError, OSError):
            return False

    @staticmethod
    def _clear(alias):
        return (f"Get-NetIPAddress -InterfaceAlias {alias} -AddressFamily IPv4 -ErrorAction SilentlyContinue | "
                f"Remove-NetIPAddress -Confirm:$false\n"
                f"Get-NetRoute -InterfaceAlias {alias} -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0' "
                f"-ErrorAction SilentlyContinue | Remove-NetRoute -Confirm:$false\n")

    def set_static(self, adapter, addresses, gateway=None, dns=()):
        alias = ps_quote(adapter)
        script = "$ErrorActionPreference = 'Stop'\n"
        script += f"Set-NetIPInterface -InterfaceAlias {alias} -AddressFamily IPv4 -Dhcp Disabled\n"
        script += self._clear(alias)
        for n, address in enumerate(addresses):
            interface = ipaddress.IPv4Interface(address)
            script += (f"New-NetIPAddress -InterfaceAlias {alias} -AddressFamily IPv4 "
                       f"-IPAddress {ps_quote(interface.ip)} -PrefixLength {interface.network.prefixlen}")
            if gateway and n == 0:
                script += f" -DefaultGateway {ps_quote(ipaddress.IPv4Address(gateway))}"
            script += " | Out-Null\n"
        if dns:
            servers = ",".join(ps_quote(ipaddress.IPv4Address(s)) for s in dns)
            script += f"Set-DnsClientServerAddress -InterfaceAlias {alias} -ServerAddresses @({servers})\n"
        else:
            script += f"Set-DnsClientServerAddress -InterfaceAlias {alias} -ResetServerAddresses\n"
        self.powershell(script)

    def set_dhcp(self, adapter):
        alias = ps_quote(adapter)
        self.powershell("$ErrorActionPreference = 'Stop'\n" + self._clear(alias)
                        + f"Set-NetIPInterface -InterfaceAlias {alias} -AddressFamily IPv4 -Dhcp Enabled\n"
                        + f"Set-DnsClientServerAddress -InterfaceAlias {alias} -ResetServerAddresses\n")

    def save(self, adapter):
        return {"dhcp": adapter.dhcp is not False, "addresses": adapter.addresses,
                "gateways": adapter.gateways, "dns": adapter.dns}

    def apply(self, adapter, config):
        self.set_static(adapter.name, [f"{config['client']}/{config['prefix']}"])

    def restore(self, adapter_name, saved):
        if saved["dhcp"] or not saved["addresses"]:
            self.set_dhcp(adapter_name)
        else:
            gateway = saved["gateways"][0] if saved["gateways"] else None
            self.set_static(adapter_name, saved["addresses"], gateway, saved["dns"])


# Linux (NetworkManager) ----

def split_terse(line):
    """Fields of a line of `nmcli -t` (":" separated, "\\:" escaped)."""
    fields = re.split(r"(?<!\\):", line)
    return [f.replace("\\:", ":").replace("\\\\", "\\") for f in fields]


class LinuxBackend:
    def __init__(self, runner=run):
        self.run = runner

    def adapters(self):
        devices = self.run(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"])
        addresses, gateways = {}, {}
        for line in self.run(["ip", "-4", "-o", "addr", "show"]).splitlines():
            parts = line.split()
            if len(parts) >= 4 and parts[2] == "inet":
                addresses.setdefault(parts[1], []).append(parts[3])
        for line in self.run(["ip", "-4", "route", "show", "default"]).splitlines():
            match = re.search(r"via (\S+) dev (\S+)", line)
            if match:
                gateways.setdefault(match.group(2), []).append(match.group(1))
        out = []
        for line in devices.splitlines():
            if not line.strip():
                continue
            device, kind, state, connection = (split_terse(line) + ["", "", "", ""])[:4]
            if kind not in ("ethernet", "wifi"):
                continue
            connection = connection if connection not in ("", "--") else None
            if kind == "wifi":
                up = state.startswith("connected")
            else:
                # "unavailable": no carrier (no cable, or the other end is off). A
                # cable to a device without DHCP leaves "connecting (getting IP
                # configuration)": the link is there all the same.
                up = not state.startswith(("unavailable", "unmanaged"))
            out.append(Adapter(device, kind == "wifi", up, self._dhcp(connection),
                               addresses.get(device, []), gateways.get(device, []),
                               connection=connection))
        return out

    def _dhcp(self, connection):
        """True if the connection gets its address by DHCP, False if manual."""
        if connection is None:
            return None
        try:
            method = self.run(["nmcli", "-g", "ipv4.method", "connection", "show", connection]).strip()
        except NetworkError:
            return None
        return {"auto": True, "manual": False}.get(method)

    def route(self, server):
        text = self.run(["ip", "-4", "route", "get", str(server)])
        dev = re.search(r"\bdev (\S+)", text)
        if not dev:
            return None
        src = re.search(r"\bsrc (\S+)", text)
        via = re.search(r"\bvia (\S+)", text)
        return dev.group(1), src.group(1) if src else None, via.group(1) if via else None

    def is_admin(self):
        return True  # NetworkManager decides (polkit); it says so if sudo is needed

    def save(self, adapter):
        return {"connection": adapter.connection}

    def apply(self, adapter, config):
        names = [split_terse(line)[0] for line in
                 self.run(["nmcli", "-t", "-f", "NAME", "connection", "show"]).splitlines()]
        settings = ["connection.interface-name", adapter.name, "connection.autoconnect", "no",
                    "ipv4.method", "manual", "ipv4.addresses", f"{config['client']}/{config['prefix']}",
                    "ipv4.gateway", "", "ipv4.dns", "", "ipv4.never-default", "yes",
                    "ipv6.method", "disabled"]
        if LINUX_PROFILE in names:
            self.run(["nmcli", "connection", "modify", LINUX_PROFILE] + settings)
        else:
            self.run(["nmcli", "connection", "add", "type", "ethernet", "con-name", LINUX_PROFILE]
                     + settings)
        self.run(["nmcli", "connection", "up", LINUX_PROFILE, "ifname", adapter.name])

    def restore(self, adapter_name, saved):
        try:
            self.run(["nmcli", "connection", "down", LINUX_PROFILE])
        except NetworkError:
            pass  # already down
        previous = saved.get("connection")
        if previous and previous != LINUX_PROFILE:
            self.run(["nmcli", "connection", "up", previous, "ifname", adapter_name])
        else:
            self.run(["nmcli", "device", "connect", adapter_name])


def backend():
    if sys.platform == "win32":
        return WindowsBackend()
    if sys.platform.startswith("linux"):
        return LinuxBackend()
    raise NetworkError(f"not supported on this system ({sys.platform}): Windows or Linux only")


# Commands ----

def choose_adapter(adapters, name=None):
    """The wired adapter to change: the one named, or the only wired one."""
    if name is not None:
        for adapter in adapters:
            if adapter.name == name:
                if adapter.wireless:
                    raise NetworkError(f"{name} is a wireless adapter: it is never changed")
                return adapter
        raise NetworkError(f"no adapter named {name!r}; see: python stm32_network.py list")
    wired = [a for a in adapters if not a.wireless]
    if len(wired) == 1:
        return wired[0]
    if not wired:
        raise NetworkError("no wired adapter found; see: python stm32_network.py list")
    names = ", ".join(repr(a.name) for a in wired)
    raise NetworkError(f"several wired adapters ({names}): choose one with --adapter NAME")


def tcp_check(host, port, timeout=2.0):
    """(True, ms) if a TCP connection opens, else (False, reason)."""
    start = time.monotonic()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True, (time.monotonic() - start) * 1000
    except ConnectionRefusedError:
        return False, "refused: the STM32 answers, but its server does not listen on this port"
    except socket.timeout:
        return False, "no answer: cable, power or address of the STM32"
    except OSError as exc:
        return False, str(exc)


def command_list(net, config):
    for adapter in net.adapters():
        print(adapter.describe())
    return 0


def command_check(net, config):
    network, server, port = config["network"], config["server"], config["port"]
    print(f"Settings ({CONFIG_FILE.name}): PC {config['client']}/{config['prefix']}, "
          f"STM32 {server}:{port}")
    adapters = net.adapters()
    on_network = [(a, i) for a in adapters for i in a.interfaces() if i.ip in network]
    problems = []
    if not on_network:
        problems.append(f"no adapter has an address on {network}: run "
                        f"'python stm32_network.py apply'")
    for adapter, interface in on_network:
        print(f"On {network}: {adapter.name} ({interface})")
    if len({a.name for a, _ in on_network}) > 1:
        problems.append("several adapters are on this network: the traffic to the STM32 may "
                        "take the wrong one")
    if on_network and not any(str(i.ip) == config["client"] for _, i in on_network):
        problems.append(f"no adapter has the address of the PC, {config['client']}")
    route = net.route(server)
    if route is None:
        problems.append(f"no route to {server}")
    else:
        alias, source, hop = route
        print(f"Route to {server}: via {alias}" + (f", from {source}" if source else "")
              + (f", through the gateway {hop}" if hop else ""))
        used = next((a for a in adapters if a.name == alias), None)
        if hop:
            problems.append("the traffic to the STM32 goes through a gateway, not the cable: "
                            "the Ethernet adapter is not set for the STM32 network")
        if used is not None and used.wireless:
            problems.append(f"the traffic to the STM32 goes through the wireless adapter {alias}")
    ok, detail = tcp_check(server, port)
    print(f"TCP connection to {server}:{port}: " + (f"OK ({detail:.0f} ms)" if ok else detail))
    if not ok:
        problems.append("the STM32 server cannot be reached (another program, such as "
                        "stm32_sequence.py, may be connected to it)")
    for problem in problems:
        print(f"PROBLEM: {problem}")
    if ok and not problems:
        print("The PC can reach the STM32.")
    return 0 if ok else 1


def command_apply(net, config, adapter_name=None):
    adapter = choose_adapter(net.adapters(), adapter_name)
    path = state_file(adapter.name)
    if path.exists():
        print(f"Previous settings of {adapter.name} already saved ({path}): kept as they are.")
    else:
        if any(str(i.ip) == config["client"] for i in adapter.interfaces()) and not adapter.gateways:
            print(f"{adapter.name} seems to be set for the STM32 already; saving its settings anyway.")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"adapter": adapter.name, "saved_at": datetime.now().isoformat(),
                                    "settings": net.save(adapter)}, indent=2), encoding="utf-8")
        print(f"Saved the settings of {adapter.name} in {path}")
    net.apply(adapter, config)
    print(f"{adapter.name}: {config['client']}/{config['prefix']}, no gateway, no DNS.")
    after = next((a for a in net.adapters() if a.name == adapter.name), None)
    if after is None or not after.up:
        print("No link on this adapter (cable unplugged, or the STM32 off): the settings "
              "apply when there is one.")
    return 0


def command_restore(net, config, adapter_name=None):
    if adapter_name is None:
        saved_files = sorted(state_dir().glob("network_*.json")) if state_dir().exists() else []
        if len(saved_files) == 1:
            adapter_name = json.loads(saved_files[0].read_text(encoding="utf-8"))["adapter"]
        elif not saved_files:
            raise NetworkError("no saved settings to restore (apply was not run, or they were "
                               "already restored)")
        else:
            names = [json.loads(p.read_text(encoding="utf-8"))["adapter"] for p in saved_files]
            raise NetworkError(f"saved settings for several adapters ({', '.join(names)}): "
                               f"choose one with --adapter NAME")
    path = state_file(adapter_name)
    if not path.exists():
        raise NetworkError(f"no saved settings for {adapter_name}")
    saved = json.loads(path.read_text(encoding="utf-8"))["settings"]
    net.restore(adapter_name, saved)
    path.unlink()
    print(f"{adapter_name}: previous settings restored.")
    return 0


def elevate(argv):
    """Run this script again as administrator, in a new window (Windows)."""
    import ctypes
    params = subprocess.list2cmdline([str(Path(__file__).resolve())] + argv + ["--pause"])
    code = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
    if code <= 32:
        raise NetworkError("administrator rights were refused")
    print("A new window asks for administrator rights and shows the result.")
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(description="Network settings of the PC for the STM32 of the rig.")
    parser.add_argument("command", choices=["list", "check", "apply", "restore"])
    parser.add_argument("--adapter", help="name of the wired adapter (see: list)")
    parser.add_argument("--pause", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    code = 2
    try:
        config = read_config()
        net = backend()
        if args.command in ("apply", "restore") and not net.is_admin():
            return elevate([a for a in argv if a != "--pause"])
        if args.command == "list":
            code = command_list(net, config)
        elif args.command == "check":
            code = command_check(net, config)
        elif args.command == "apply":
            code = command_apply(net, config, args.adapter)
        else:
            code = command_restore(net, config, args.adapter)
    except (NetworkError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        if "Not authorized" in str(exc) or "Insufficient privileges" in str(exc):
            print("Run it again with sudo.", file=sys.stderr)
    finally:
        if args.pause:
            input("Press Enter to close this window.")
    return code


if __name__ == "__main__":
    sys.exit(main())
