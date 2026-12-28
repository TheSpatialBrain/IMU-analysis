"""Tests of the rig code, with the simulated STM32 (no rig needed).

    python -m unittest test_rig        (from this folder)

Needs NumPy (the poses come from imu_analysis/rotations.py of this repository).
"""

import csv
import math
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

import numpy as np

import make_sequence as ms
import stm32_simulator as sim
from stm32_client import Stm32Client
from stm32_sequence import RunLog, load_sequence, run_with_safe_stop


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_simulator(strict=False, home="hanging"):
    """Simulated STM32 in a thread; return its port and its Rig."""
    port = free_port()
    rig = sim.Rig(strict, home)
    server = socket.create_server(("127.0.0.1", port))

    def run():
        with server:
            conn, _ = server.accept()
            with conn:
                buffer = b""
                while True:
                    data = conn.recv(4096)
                    if not data:
                        return
                    buffer += data
                    *lines, buffer = buffer.split(b"\r")
                    for line in lines:
                        ok = rig.handle(line.decode().strip())
                        conn.sendall(b"#OK\r\n" if ok else b"#KO\r\n")

    threading.Thread(target=run, daemon=True).start()
    return port, rig


class TestPoses(unittest.TestCase):
    def test_gravity_matches_the_math_framework(self):
        rotations = ms.load_rotations()
        rot_x, rot_y = rotations.rot_x, rotations.rot_y
        for pitch, roll in [(0, 0), (10, -30), (-25, 77), (50, 100), (-50, -100)]:
            theta, phi = math.radians(pitch * ms.STEP_DEG), math.radians(roll * ms.STEP_DEG)
            expected = rot_x(phi) @ rot_y(theta) @ np.array([0.0, 0.0, 1.0])
            np.testing.assert_allclose(ms.gravity(pitch, roll), expected, atol=1e-12)

    def test_angles_are_rounded_to_full_steps_within_the_limits(self):
        poses = ms.poses_on_grid(ms.generate_pitch_roll_poses(200))
        for pose in poses:
            self.assertLessEqual(abs(pose.pitch), ms.PITCH_LIMIT)
            if pose.roll is not None:
                self.assertLessEqual(abs(pose.roll), ms.ROLL_LIMIT)
            reached = ms.gravity(pose.pitch, 0 if pose.roll is None else pose.roll)
            # Half a step on each axis at most
            self.assertLess(ms.angle_deg(pose.target, reached), ms.STEP_DEG)

    def test_roll_is_free_at_pitch_90(self):
        pose = ms.Pose(0, (1, 0, 0), 90.0, 0.0)
        self.assertEqual(pose.pitch, ms.PITCH_LIMIT)
        self.assertIsNone(pose.roll)
        for roll in (-40, 0, 77):  # any roll gives the same pose
            np.testing.assert_allclose(ms.gravity(ms.PITCH_LIMIT, roll), (1, 0, 0), atol=1e-12)

    def test_move_commands(self):
        # Pitch +: stepper 1 counter-clockwise (2); roll +: stepper 2 clockwise (1)
        self.assertEqual(ms.move_command(1, 200), "#MOVESTEPS12200")
        self.assertEqual(ms.move_command(1, -3), "#MOVESTEPS113")
        self.assertEqual(ms.move_command(2, 17), "#MOVESTEPS2117")
        self.assertEqual(ms.move_command(2, -17), "#MOVESTEPS2217")

    def test_directions_match_the_measured_readings(self):
        # Stepper 1 counter-clockwise by 90 degrees: x reads +1 g
        pitch = 50 if ms.POSITIVE_DIRECTION[1] == 2 else -50
        np.testing.assert_allclose(ms.gravity(pitch, 0), (1, 0, 0), atol=1e-12)
        # Stepper 2 counter-clockwise by 90 degrees: y reads +1 g
        roll = 50 if ms.POSITIVE_DIRECTION[2] == 2 else -50
        np.testing.assert_allclose(ms.gravity(0, roll), (0, 1, 0), atol=1e-12)


    def test_poses_need_only_numpy(self):
        # In a new Python: neither the package imu_analysis nor Numba is imported
        code = ("import sys, make_sequence as ms; ms.generate_pitch_roll_poses(5); "
                "print('numba' in sys.modules, 'imu_analysis' in sys.modules)")
        out = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).parent,
                             capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(out, ["False", "False"])


class TestSequence(unittest.TestCase):
    def generate(self, *args):
        folder = Path(tempfile.mkdtemp())
        path = folder / "sequence.txt"
        ms.main([*args, "-o", str(path)])
        with open(folder / "sequence_poses.csv", newline="") as file:
            rows = list(csv.DictReader(file))
        return path, rows

    def test_file_is_valid_and_ends_at_home(self):
        for home in ("hanging", "flat"):
            with self.subTest(home=home):
                path, rows = self.generate("40", "--hold", "5", "--speed", "800", "--home", home)
                steps, safe = load_sequence(path, repeat=2)
                self.assertEqual(safe, ["#STOPSTEPPER1", "#STOPSTEPPER2"])
                commands = [command for command, _ in steps]
                self.assertEqual(commands[:3], ["#EN3", "#STEPSPEED1800", "#STEPSPEED2800"])
                self.assertEqual(commands[-1], "#DIS3")
                # Angles of the math framework, in steps, from home
                angle = dict(zip((1, 2), ms.HOMES[home]))
                for command in commands:
                    if command.startswith("#MOVESTEPS"):
                        motor, direction, n = int(command[10]), command[11], int(command[12:])
                        angle[motor] += n if direction == str(ms.POSITIVE_DIRECTION[motor]) else -n
                        self.assertLessEqual(abs(angle[1]), ms.PITCH_LIMIT)
                        self.assertLessEqual(abs(angle[2]), ms.ROLL_LIMIT)
                self.assertEqual(angle, dict(zip((1, 2), ms.HOMES[home])))
                self.assertEqual(sorted(int(r["pose_index"]) for r in rows), list(range(40)))
                self.assertIn(f"AT HOME ({home}", path.read_text())

    def test_hanging_home_is_the_default(self):
        path, rows = self.generate("30", "--hold", "1", "--speed", "800")
        self.assertIn("AT HOME (hanging", path.read_text())
        self.assertEqual(ms.HOMES["hanging"], (-ms.PITCH_LIMIT, 0))
        # The accelerometer reads x = -1 g at home
        np.testing.assert_allclose(ms.gravity(*ms.HOMES["hanging"]), (-1, 0, 0), atol=1e-12)
        # From home, the pitch of every pose is 0 to 180 degrees
        pitch = [float(r["pitch_from_home_deg"]) for r in rows]
        self.assertGreaterEqual(min(pitch), 0)
        self.assertLessEqual(max(pitch), 180)
        for r in rows:
            self.assertAlmostEqual(float(r["pitch_from_home_deg"]), float(r["pitch_deg"]) + 90)

    def test_same_poses_from_both_homes(self):
        _, hanging = self.generate("25", "--hold", "1", "--speed", "800", "--home", "hanging")
        _, flat = self.generate("25", "--hold", "1", "--speed", "800", "--home", "flat")
        reached = lambda rows: sorted((r["pose_index"], r["pitch_steps"]) for r in rows)
        self.assertEqual(reached(hanging), reached(flat))

    def check_waits(self, path, speed):
        """Each motor gets its next command only after its move has ended."""
        steps, _ = load_sequence(path)
        t, busy_until = 0.0, {1: 0.0, 2: 0.0}
        for command, wait in steps:
            if command.startswith("#MOVESTEPS") or command.startswith("#DIS"):
                motors = [int(command[10])] if command.startswith("#MOVESTEPS") else [1, 2]
                for motor in motors:
                    self.assertGreaterEqual(t, busy_until[motor])
                if command.startswith("#MOVESTEPS"):
                    busy_until[motors[0]] = t + int(command[12:]) * ms.MICROSTEPS / speed
            t += wait or 0

    def test_waits_cover_the_moves_and_holds(self):
        path, rows = self.generate("20", "--hold", "3", "--speed", "400", "--settle", "1")
        self.check_waits(path, 400)
        path_sequential, _ = self.generate("20", "--hold", "3", "--speed", "400", "--sequential")
        self.check_waits(path_sequential, 400)
        for row in rows:
            self.assertAlmostEqual(float(row["hold_end_s"]) - float(row["hold_start_s"]), 3)
        starts = [float(r["hold_start_s"]) for r in rows]
        self.assertEqual(starts, sorted(starts))

    def test_both_motors_turn_at_the_same_time(self):
        path, _ = self.generate("10", "--hold", "1", "--speed", "800")
        steps, _ = load_sequence(path)
        pairs = [(a, b) for a, b in zip(steps, steps[1:])
                 if a[0].startswith("#MOVESTEPS1") and b[0].startswith("#MOVESTEPS2")]
        self.assertTrue(pairs)
        for (pitch, wait), _ in pairs:
            self.assertEqual(wait, 0)  # the roll move is sent as soon as #OK arrives

    def test_optimized_order_is_not_longer(self):
        timing = ms.Timing(800, 10, 1, 0.3, 0.05, False)
        poses = ms.poses_on_grid(ms.generate_pitch_roll_poses(60))
        given = ms.route_time(list(range(60)), poses, timing)
        optimized = ms.route_time(ms.optimize_order(poses, timing), poses, timing)
        self.assertLess(optimized, given)


class TestWithSimulator(unittest.TestCase):
    def run_file(self, path, strict=False, home="hanging"):
        port, rig = start_simulator(strict, home)
        steps, safe = load_sequence(path)
        log_path = Path(tempfile.mkdtemp()) / "run.csv"
        run_log = RunLog(log_path)
        with Stm32Client("127.0.0.1", port, timeout=2) as client:
            code = run_with_safe_stop(client, steps, safe, 1, run_log)
        run_log.close()
        time.sleep(0.1)
        return code, rig, log_path

    def test_generated_sequence_runs_without_warnings(self):
        for home in ("hanging", "flat"):
            with self.subTest(home=home):
                folder = Path(tempfile.mkdtemp())
                path = folder / "fast.txt"
                ms.main(["15", "--hold", "0.05", "--speed", "32000", "--settle", "0",
                         "--margin", "0.02", "--enable-wait", "0", "--home", home, "-o", str(path)])
                code, rig, log_path = self.run_file(path, strict=True, home=home)
                self.assertEqual(code, 0)
                self.assertEqual(rig.warnings, [])
                self.assertTrue(rig.at_home())
                with open(log_path, newline="") as file:
                    rows = list(csv.DictReader(file))
                self.assertEqual(rows[-1]["command"], "#DIS3")
                self.assertTrue(all(r["answer"] == "#OK" for r in rows))

    def test_simulator_reports_a_pitch_beyond_the_limits(self):
        # From the hanging home, a clockwise pitch (direction 1) goes below -90 degrees
        path = Path(tempfile.mkdtemp()) / "below.txt"
        path.write_text("#EN3\nwait 0\n#STEPSPEED132000\nwait 0\n#MOVESTEPS1110\nwait 0.1\n"
                        "#MOVESTEPS1210\nwait 0.1\n")
        code, rig, _ = self.run_file(path)
        self.assertEqual(code, 0)
        self.assertEqual(len(rig.warnings), 1)
        self.assertIn("pitch to -108.0 degrees", rig.warnings[0])

    def test_early_move_is_reported_and_ko_stops_both_motors(self):
        path = Path(tempfile.mkdtemp()) / "bad.txt"
        path.write_text("safe #STOPSTEPPER1\nsafe #STOPSTEPPER2\n#EN3\nwait 0\n"
                        "#STEPSPEED1800\nwait 0\n#MOVESTEPS1250\nwait 0.1\n"
                        "#MOVESTEPS1250\nwait 0.1\n#BAD\n")
        code, rig, _ = self.run_file(path)
        self.assertEqual(code, 1)
        self.assertEqual(len(rig.warnings), 1)
        self.assertIn("still turning", rig.warnings[0])
        # Stopped about 0.2 s into the first move: 10 of its 50 steps (direction 2)
        position = -rig.motors[1].position_at(time.monotonic())
        self.assertGreater(position, 5)
        self.assertLess(position, 20)
        self.assertEqual(rig.motors[1].busy_until, rig.motors[1].moves[-1][1])


if __name__ == "__main__":
    unittest.main()
