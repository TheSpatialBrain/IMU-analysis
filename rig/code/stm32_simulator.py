#!/usr/bin/env python3
"""Simulated STM32 of the two-motor rig, to test sequences without the rig.

It accepts the commands of the rig (#EN3, #DIS3, #STEPSPEED, #MOVESTEPS,
#STOPSTEPPER) like the STM32: it answers #OK at once, and the motors then turn
for the time their move takes at the set speed. It reports what the real rig
would not tolerate or what the sequence did not plan:

- a command sent to a motor that is still turning (the wait before it was too
  short);
- a pitch beyond +-90 degrees or a roll beyond +-180 degrees from home;
- the position at the end, which should be home.

    python stm32_simulator.py                  (in a first terminal)
    python stm32_sequence.py sequence.txt --host 127.0.0.1

What the real STM32 does when a motor receives a move while it is turning is
not known: here, with --strict, it answers #KO; otherwise #OK, and the new
move starts after the current one. Python 3.8+, standard library only.
"""

import argparse
import re
import socket
import sys
import time

DEVICE = 3
STEPS_PER_REV = 200
MICROSTEPS = 16
STEP_DEG = 360 / STEPS_PER_REV
LIMITS = {1: 90.0, 2: 180.0}  # degrees from home: pitch (motor 1), roll (motor 2)

COMMANDS = [
    (re.compile(rf"#EN{DEVICE}"), "enable"),
    (re.compile(rf"#DIS{DEVICE}"), "disable"),
    (re.compile(r"#STEPSPEED([12])(\d+)"), "speed"),
    (re.compile(r"#MOVESTEPS([12])([12])(\d+)"), "move"),
    (re.compile(r"#STOPSTEPPER([12])"), "stop"),
]


class Motor:
    def __init__(self, number):
        self.number = number
        self.speed = None      # microsteps/s
        self.moves = []        # (t_start, t_end, position at start, at end), in time order
        self.home = 0.0        # position before the first move, in full steps
        self.extreme = 0.0     # largest |position| reached, in steps

    @property
    def busy_until(self):
        return self.moves[-1][1] if self.moves else 0.0

    def position_at(self, now):
        """Position at time `now`, in full steps from home."""
        position = self.home
        for t0, t1, p0, p1 in self.moves:
            if now < t0:
                break
            if now < t1:
                return p0 + (now - t0) / (t1 - t0) * (p1 - p0)
            position = p1
        return position

    def add_move(self, now, steps):
        """Start a move of `steps` (signed) after the current ones."""
        t0 = max(now, self.busy_until)
        p0 = self.position_at(t0)
        p1 = p0 + steps
        self.moves.append((t0, t0 + abs(steps) * MICROSTEPS / self.speed, p0, p1))
        self.extreme = max(self.extreme, abs(p1))
        return p1

    def stop(self, now):
        """Stop at once: the current move ends here, later ones are dropped."""
        position = self.position_at(now)
        self.moves = [m for m in self.moves if m[1] <= now] + [(now, now, position, position)]


class Rig:
    def __init__(self, strict=False):
        self.strict = strict
        self.enabled = False
        self.motors = {1: Motor(1), 2: Motor(2)}
        self.warnings = []
        self.t0 = time.monotonic()

    def warn(self, text):
        line = f"{time.monotonic() - self.t0:9.3f} s  WARNING: {text}"
        self.warnings.append(line)
        print(line, flush=True)

    def handle(self, text):
        """Return True for #OK, False for #KO."""
        now = time.monotonic()
        for pattern, kind in COMMANDS:
            match = pattern.fullmatch(text)
            if match:
                return getattr(self, kind)(now, *match.groups())
        return False

    def enable(self, now):
        self.enabled = True
        return True

    def disable(self, now):
        for motor in self.motors.values():
            if now < motor.busy_until:
                self.warn(f"#DIS{DEVICE} while motor {motor.number} is turning")
        self.enabled = False
        return True

    def speed(self, now, motor, value):
        value = int(value)
        if not 20 <= value <= 32000:
            return False
        self.motors[int(motor)].speed = value
        return True

    def move(self, now, motor, direction, steps):
        m = self.motors[int(motor)]
        steps = int(steps)
        if not self.enabled or m.speed is None or steps < 1:
            return False
        if now < m.busy_until:
            self.warn(f"#MOVESTEPS{motor}{direction}{steps}: motor {motor} still "
                      f"turning for {m.busy_until - now:.3f} s")
            if self.strict:
                return False
        target = m.add_move(now, steps if direction == "1" else -steps)
        if abs(target) * STEP_DEG > LIMITS[m.number] + 1e-9:
            self.warn(f"motor {motor} goes to {target * STEP_DEG:.1f} degrees, "
                      f"beyond +-{LIMITS[m.number]:.0f}")
        return True

    def stop(self, now, motor):
        self.motors[int(motor)].stop(now)
        return True

    def report(self):
        now = time.monotonic()
        print("Positions: " + ", ".join(
            f"motor {m.number} {m.position_at(now) * STEP_DEG:.1f} deg "
            f"(furthest {m.extreme * STEP_DEG:.1f})" for m in self.motors.values()),
            flush=True)
        print(f"{len(self.warnings)} warning(s)", flush=True)


def serve(host, port, strict, once):
    rig = Rig(strict)
    with socket.create_server((host, port)) as server:
        print(f"Simulated STM32 on {host}:{port}", flush=True)
        while True:
            conn, _ = server.accept()
            with conn:
                buffer = b""
                while True:
                    data = conn.recv(4096)
                    if not data:
                        break
                    buffer += data
                    *lines, buffer = re.split(rb"\r\n|\r|\n", buffer)
                    for line in lines:
                        text = line.decode("ascii", "replace").strip()
                        if not text:
                            continue
                        ok = rig.handle(text)
                        print(f"{time.monotonic() - rig.t0:9.3f} s  {text} -> "
                              f"{'#OK' if ok else '#KO'}", flush=True)
                        conn.sendall(b"#OK\r\n" if ok else b"#KO\r\n")
            rig.report()
            if once:
                return 1 if rig.warnings else 0


def main():
    parser = argparse.ArgumentParser(description="Simulated STM32 of the two-motor rig")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=1977)
    parser.add_argument("--strict", action="store_true",
                        help="answer #KO to a move sent to a motor that is still turning")
    parser.add_argument("--once", action="store_true",
                        help="stop after the first client; exit code 1 if there were warnings")
    args = parser.parse_args()
    try:
        return serve(args.host, args.port, args.strict, args.once)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
