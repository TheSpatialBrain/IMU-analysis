#!/usr/bin/env python3
"""TCP client for the STM32 command server.

Protocol: the PC sends a command starting with "#". The STM32 answers "#OK"
if the command is valid, "#KO" if it is not.

Works on Windows and Linux. Python 3.8+, standard library only.

Command line:
    python stm32_client.py                       interactive prompt
    python stm32_client.py -c "#CMD1" "#CMD2"    send commands, stop at first #KO
    python stm32_client.py --eol crlf            end commands with CR+LF

Exit code with -c: 0 = all #OK, 1 = a #KO, 2 = communication error.

From another script:
    from stm32_client import Stm32Client, Stm32Error

    with Stm32Client() as stm32:
        if stm32.command("#CMD1"):
            print("accepted")
"""

import argparse
import re
import socket
import sys
import time

HOST = "192.168.1.113"
PORT = 1977
TIMEOUT = 5.0       # seconds, for connecting and for each answer
EOL = "cr"          # must match Tera Term: Setup > Terminal > New-line Transmit
MAX_ANSWER = 65536  # bytes accepted without finding #OK or #KO

EOLS = {"cr": b"\r", "lf": b"\n", "crlf": b"\r\n", "none": b""}
ANSWER = re.compile(rb"#(OK|KO)")


class Stm32Error(Exception):
    """Communication problem: no connection, no answer, connection lost."""


class Stm32Client:
    def __init__(self, host=HOST, port=PORT, timeout=TIMEOUT, eol=EOL,
                 debug=False):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.eol = EOLS[eol]
        self.debug = debug
        self._sock = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *exc_info):
        self.close()

    def connect(self):
        self.close()
        try:
            self._sock = socket.create_connection((self.host, self.port),
                                                  self.timeout)
            # Send short commands at once instead of grouping them.
            self._sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError as exc:
            self.close()
            raise Stm32Error(
                f"cannot connect to {self.host}:{self.port}: {exc}") from exc

    def close(self):
        if self._sock is not None:
            self._sock.close()
            self._sock = None

    def command(self, text):
        """Send one command. Return True for #OK, False for #KO.

        Raises ValueError if the command is malformed (nothing is sent) and
        Stm32Error if no answer arrives. After an Stm32Error the connection is
        closed, and the next command reconnects. A failed command is never
        re-sent, because the STM32 may already have executed it.
        """
        text = text.strip()
        if not text.startswith("#") or len(text) < 2:
            raise ValueError(f"a command must start with '#': {text!r}")
        if not text.isascii() or not text.isprintable():
            raise ValueError(f"plain ASCII characters only: {text!r}")

        if self._sock is None:
            self.connect()
        try:
            self._discard_pending()
            data = text.encode("ascii") + self.eol
            self._log("sent", data)
            self._sock.settimeout(self.timeout)
            self._sock.sendall(data)
            return self._read_answer()
        except Stm32Error:
            self.close()
            raise
        except OSError as exc:
            self.close()
            raise Stm32Error(f"connection lost: {exc}") from exc

    def _discard_pending(self):
        """Drop what is left over, e.g. a welcome text or a line ending."""
        self._sock.settimeout(0)
        try:
            while True:
                self._recv()
        except BlockingIOError:
            pass

    def _read_answer(self):
        """Read until #OK or #KO, which may arrive in several pieces."""
        received = b""
        deadline = time.monotonic() + self.timeout
        while len(received) <= MAX_ANSWER:
            match = ANSWER.search(received)
            if match:
                return match.group(1) == b"OK"
            remaining = deadline - time.monotonic()
            try:
                if remaining <= 0:
                    raise socket.timeout
                self._sock.settimeout(remaining)
                received += self._recv()
            except socket.timeout:
                detail = f", received {received!r}" if received else ""
                raise Stm32Error(
                    f"no #OK or #KO within {self.timeout} s{detail}. "
                    "Check the line ending (--eol)") from None
        raise Stm32Error("too much data without #OK or #KO")

    def _recv(self):
        chunk = self._sock.recv(4096)
        if not chunk:
            raise Stm32Error("connection closed by the STM32")
        self._log("received", chunk)
        return chunk

    def _log(self, label, data):
        if self.debug:
            print(f"  [{label} {data!r}]", file=sys.stderr)


def run_commands(client, commands):
    for text in commands:
        ok = client.command(text)
        print(f"{text} -> {'#OK' if ok else '#KO'}")
        if not ok:
            return 1
    return 0


def run_interactive(client):
    client.connect()
    print(f"Connected to {client.host}:{client.port}. Type 'exit' to quit.")
    while True:
        text = input("PC    > ").strip()
        if text.lower() == "exit":
            return 0
        if not text:
            continue
        try:
            print("STM32 >", "#OK" if client.command(text) else "#KO")
        except (ValueError, Stm32Error) as exc:
            print(f"Error: {exc}")


def main():
    parser = argparse.ArgumentParser(description="STM32 command client")
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--timeout", type=float, default=TIMEOUT)
    parser.add_argument("--eol", choices=EOLS, default=EOL,
                        help=f"line ending sent after a command (default: {EOL})")
    parser.add_argument("--debug", action="store_true",
                        help="show the exact bytes sent and received")
    parser.add_argument("-c", "--command", nargs="+", metavar="CMD",
                        help="send these commands and exit")
    args = parser.parse_args()

    client = Stm32Client(args.host, args.port, args.timeout, args.eol,
                         args.debug)
    try:
        if args.command:
            return run_commands(client, args.command)
        return run_interactive(client)
    except (ValueError, Stm32Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except (KeyboardInterrupt, EOFError):
        print()
        return 0
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())