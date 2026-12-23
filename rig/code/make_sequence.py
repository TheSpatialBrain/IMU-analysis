#!/usr/bin/env python3
"""Generate the command sequence of a calibration run of the two-motor rig.

The IMU is brought to N static poses spread over the sphere
(`generate_pitch_roll_poses()` of imu_analysis: Fibonacci sphere, then the
pitch and roll angles of each pose, see docs/1_math_framework.md), held still
in each for a given time, then brought back home. The result is a sequence
file for stm32_sequence.py, and a table of the poses with their predicted
times.

    python make_sequence.py 50 --hold 10 --speed 800
    python stm32_sequence.py sequence.txt --log run.csv

How the sequence is built:

- Angles are rounded to the step of the motors (1.8 degrees: MOVESTEPS takes
  full steps), and positions are tracked in steps, so that rounding errors do
  not add up. The table gives the pose actually reached.
- The rig has no position sensor: each run must start at the home position
  (pitch 0, roll 0, IMU upright), and ends there.
- The order of the moves does not change the pose: stepper 2 is carried by
  stepper 1, so the orientation of the IMU depends only on the angles of the
  two motors, not on which one turned first (see README.md). Both motors
  therefore turn at the same time: the roll move is sent as soon as the pitch
  move is accepted (--sequential: one after the other). By default, the poses
  are also reordered to shorten the run.
- Pitch stays within [-90, 90] degrees and roll within [-180, 180] degrees at
  all times: the motors go straight from one pose to the next, never around,
  so that the cables do not wind up.
- The STM32 answers #OK as soon as it accepts a command, so the wait after a
  move is its predicted duration (steps x 16 microsteps / speed), plus a
  margin, then a settling time and the hold time.

Python 3.8+ and NumPy. The poses come from imu_analysis/rotations.py of this
repository, which needs nothing else: the rest of imu_analysis need not be
installed.
"""

import argparse
import csv
import math
import sys
from datetime import datetime
from pathlib import Path

# Rig ----

DEVICE = 3              # number of the two-motor device on the STM32
PITCH_MOTOR = 1         # stepper 1: horizontal shaft, pitch
ROLL_MOTOR = 2          # stepper 2: carried by stepper 1, roll
STEPS_PER_REV = 200     # full steps per revolution (MOVESTEPS counts full steps)
MICROSTEPS = 16         # microsteps per full step (STEPSPEED is in microsteps/s)
SPEED_RANGE = (20, 32000)
STEP_DEG = 360 / STEPS_PER_REV
PITCH_LIMIT = round(90 / STEP_DEG)    # in steps, either side of home
ROLL_LIMIT = round(180 / STEP_DEG)

# Direction argument of MOVESTEPS that increases the pitch (theta) or the roll
# (phi) of docs/1_math_framework.md, from the mounting (README.md, section 2).
# Direction 1 is clockwise, 2 counter-clockwise. Pitch +: stepper 1
# counter-clockwise (the accelerometer x reads +1 g at +90 degrees). Roll +:
# stepper 2 clockwise (y reads -1 g at +90 degrees).
POSITIVE_DIRECTION = {PITCH_MOTOR: 2, ROLL_MOTOR: 1}


ROTATIONS_FILE = (Path(__file__).resolve().parents[2] / "analysis" / "python" / "src"
                  / "imu_analysis" / "rotations.py")


def load_rotations():
    """The module imu_analysis.rotations, which needs only NumPy.

    Loaded from this repository by its file, so that the rest of imu_analysis
    (attitude filters with Numba, plots, ...) does not have to be installed;
    from the installed package if this repository's copy is missing.
    """
    try:
        import numpy  # noqa: F401
    except ImportError:
        raise SystemExit("make_sequence.py needs NumPy: 'sudo apt install python3-numpy' (Linux) "
                         "or 'pip install numpy'.") from None
    if ROTATIONS_FILE.exists():
        import importlib.util
        spec = importlib.util.spec_from_file_location("imu_analysis_rotations", ROTATIONS_FILE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    from imu_analysis import rotations
    return rotations


def generate_pitch_roll_poses(n):
    """Poses of imu_analysis.rotations.generate_pitch_roll_poses()."""
    return load_rotations().generate_pitch_roll_poses(n)


# Poses on the grid of the motors ----

class Pose:
    """A target direction, with its pitch and roll in steps.

    `roll` is None when the pitch is +-90 degrees: the roll axis then points
    along gravity, so any roll gives the same pose, and the roll stays where
    it is.
    """

    def __init__(self, index, target, theta_deg, phi_deg):
        self.index = index
        self.target = tuple(float(v) for v in target)
        self.pitch = max(-PITCH_LIMIT, min(PITCH_LIMIT, round(theta_deg / STEP_DEG)))
        if abs(self.pitch) == PITCH_LIMIT:
            self.roll = None
        else:
            self.roll = max(-ROLL_LIMIT, min(ROLL_LIMIT, round(phi_deg / STEP_DEG)))


def poses_on_grid(table):
    """Poses from the output of generate_pitch_roll_poses()."""
    return [Pose(i, row[0:3], row[5], row[6]) for i, row in enumerate(table)]


def gravity(pitch_steps, roll_steps):
    """Gravity in the IMU frame, in g, at these angles (math framework, 4.2)."""
    theta = math.radians(pitch_steps * STEP_DEG)
    phi = math.radians(roll_steps * STEP_DEG)
    return (math.sin(theta), -math.cos(theta) * math.sin(phi),
            math.cos(theta) * math.cos(phi))


def angle_deg(u, v):
    dot = sum(a * b for a, b in zip(u, v))
    norm = math.sqrt(sum(a * a for a in u) * sum(b * b for b in v))
    return math.degrees(math.acos(max(-1.0, min(1.0, dot / norm))))


# Timing ----

class Timing:
    """Predicted durations, in seconds."""

    def __init__(self, speed, hold, settle, margin, margin_fraction, simultaneous):
        self.speed = speed
        self.hold = hold
        self.settle = settle
        self.margin = margin
        self.margin_fraction = margin_fraction
        self.simultaneous = simultaneous

    def move(self, steps):
        """Wait after a move of `steps` full steps: its duration and a margin."""
        if steps == 0:
            return 0.0
        duration = abs(steps) * MICROSTEPS / self.speed
        return duration * (1 + self.margin_fraction) + self.margin

    def travel(self, d_pitch, d_roll):
        """Time from one pose to the next, without settling and holding."""
        if self.simultaneous:
            return max(self.move(d_pitch), self.move(d_roll))
        return self.move(d_pitch) + self.move(d_roll)


def walk(order, poses):
    """Positions in steps along a route from home, through the poses, to home."""
    pitch, roll = 0, 0
    states = []
    for i in order:
        pose = poses[i]
        pitch = pose.pitch
        roll = roll if pose.roll is None else pose.roll
        states.append((i, pitch, roll))
    return states


def route_time(order, poses, timing):
    total, pitch, roll = 0.0, 0, 0
    for _, p, r in walk(order, poses) + [(None, 0, 0)]:
        total += timing.travel(p - pitch, r - roll)
        pitch, roll = p, r
    return total


def optimize_order(poses, timing, max_passes=50):
    """Shorten the route: nearest neighbour from home, then 2-opt."""
    remaining = set(range(len(poses)))
    order, pitch, roll = [], 0, 0
    while remaining:
        def cost(i):
            pose = poses[i]
            r = roll if pose.roll is None else pose.roll
            return (timing.travel(pose.pitch - pitch, r - roll), i)
        best = min(remaining, key=cost)
        remaining.remove(best)
        order.append(best)
        pitch = poses[best].pitch
        roll = roll if poses[best].roll is None else poses[best].roll

    best_time = route_time(order, poses, timing)
    for _ in range(max_passes):
        improved = False
        for i in range(len(order) - 1):
            for k in range(i + 1, len(order)):
                candidate = order[:i] + order[i:k + 1][::-1] + order[k + 1:]
                t = route_time(candidate, poses, timing)
                if t < best_time - 1e-9:
                    order, best_time, improved = candidate, t, True
        if not improved:
            break
    return order


# Sequence ----

def move_command(motor, steps):
    direction = POSITIVE_DIRECTION[motor] if steps > 0 else 3 - POSITIVE_DIRECTION[motor]
    return f"#MOVESTEPS{motor}{direction}{abs(steps)}"


def build_sequence(poses, order, timing, enable_wait, disable_at_end):
    """Return (lines of the sequence file, rows of the pose table)."""
    lines = [f"safe #STOPSTEPPER{PITCH_MOTOR}", f"safe #STOPSTEPPER{ROLL_MOTOR}"]
    # [command, wait, comment before it, notes between it and its wait];
    # the time runs from one send to the next
    steps = []

    def add(command, wait, comment=None):
        steps.append([command, wait, comment, []])

    def last_command():
        return steps[-1]

    def elapsed():
        return sum(s[1] for s in steps)

    add(f"#EN{DEVICE}", enable_wait)
    add(f"#STEPSPEED{PITCH_MOTOR}{timing.speed}", 0.0)
    add(f"#STEPSPEED{ROLL_MOTOR}{timing.speed}", 0.0)

    def go_to(pitch_from, roll_from, pitch, roll, comment):
        """Moves from one position to another; return True if anything moved."""
        d_pitch, d_roll = pitch - pitch_from, roll - roll_from
        moves = [(PITCH_MOTOR, d_pitch), (ROLL_MOTOR, d_roll)]
        moves = [(m, d) for m, d in moves if d != 0]
        for n, (motor, d) in enumerate(moves):
            if timing.simultaneous:
                wait = 0.0 if n < len(moves) - 1 else timing.travel(d_pitch, d_roll)
            else:
                wait = timing.move(d)
            add(move_command(motor, d), wait, comment if n == 0 else None)
        return bool(moves)

    rows = []
    pitch, roll = 0, 0
    states = walk(order, poses)
    for number, (i, p, r) in enumerate(states, 1):
        pose = poses[i]
        comment = (f"pose {number}/{len(states)} (index {i}): pitch "
                   f"{p * STEP_DEG:.1f} deg, roll {r * STEP_DEG:.1f} deg")
        if not go_to(pitch, roll, p, r, comment):
            last_command()[3].append(comment + ": no move, already there")
        pitch, roll = p, r
        last_command()[1] += timing.settle
        hold_start = elapsed()
        last_command()[1] += timing.hold
        reached = gravity(p, r)
        rows.append({
            "order": number, "pose_index": i,
            "target_x": pose.target[0], "target_y": pose.target[1], "target_z": pose.target[2],
            "pitch_deg": round(p * STEP_DEG, 6), "roll_deg": round(r * STEP_DEG, 6),
            "pitch_steps": p, "roll_steps": r,
            "gravity_x": reached[0], "gravity_y": reached[1], "gravity_z": reached[2],
            "error_deg": angle_deg(pose.target, reached),
            "hold_start_s": round(hold_start, 3), "hold_end_s": round(hold_start + timing.hold, 3),
        })

    if go_to(pitch, roll, 0, 0, "back home"):
        last_command()[1] += timing.settle
    if disable_at_end:
        add(f"#DIS{DEVICE}", 0.0, "motors off")
    last_command()[1] = max(last_command()[1], 1.0)  # gap between rounds with --repeat

    for command, wait, comment, notes in steps:
        if comment:
            lines.append(f"; {comment}")
        lines.append(command)
        lines.extend(f"; {note}" for note in notes)
        lines.append(f"wait {wait:.3f}")
    return lines, rows, elapsed()


def check_speed(text):
    value = int(text)
    if not SPEED_RANGE[0] <= value <= SPEED_RANGE[1]:
        raise argparse.ArgumentTypeError(
            f"speed must be between {SPEED_RANGE[0]} and {SPEED_RANGE[1]} microsteps/s")
    return value


def non_negative(text):
    value = float(text)
    if not math.isfinite(value) or value < 0:
        raise argparse.ArgumentTypeError(f"must be a number >= 0: {text}")
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Generate the command sequence of a calibration run of the two-motor rig.")
    parser.add_argument("n", type=int, help="number of poses (Fibonacci sphere)")
    parser.add_argument("--hold", type=non_negative, required=True,
                        help="time held still in each pose, in s")
    parser.add_argument("--speed", type=check_speed, required=True,
                        help="speed of both motors, in microsteps/s "
                             f"({SPEED_RANGE[0]}-{SPEED_RANGE[1]}; {STEPS_PER_REV * MICROSTEPS} = 1 turn/s)")
    parser.add_argument("--settle", type=non_negative, default=1.0,
                        help="time after a move before the hold starts, in s (default: 1)")
    parser.add_argument("--margin", type=non_negative, default=0.3,
                        help="time added to each predicted move, in s (default: 0.3)")
    parser.add_argument("--margin-fraction", type=non_negative, default=0.05,
                        help="fraction of each predicted move added to it (default: 0.05)")
    parser.add_argument("--enable-wait", type=non_negative, default=0.5,
                        help="wait after #EN, in s (default: 0.5)")
    parser.add_argument("--order", choices=["optimized", "fibonacci"], default="optimized",
                        help="order of the poses (default: optimized, the shortest run found)")
    parser.add_argument("--sequential", action="store_true",
                        help="turn the pitch, then the roll, instead of both at the same time "
                             "(if the STM32 cannot turn both motors at once)")
    parser.add_argument("--keep-enabled", action="store_true",
                        help=f"do not send #DIS{DEVICE} at the end")
    parser.add_argument("-o", "--output", default="sequence.txt",
                        help="sequence file (default: sequence.txt)")
    parser.add_argument("--poses", default=None,
                        help="table of the poses (default: the sequence file with _poses.csv)")
    args = parser.parse_args(argv)
    if args.n < 1:
        parser.error("n must be at least 1")

    timing = Timing(args.speed, args.hold, args.settle, args.margin, args.margin_fraction,
                    simultaneous=not args.sequential)
    poses = poses_on_grid(generate_pitch_roll_poses(args.n))
    order = (optimize_order(poses, timing) if args.order == "optimized"
             else list(range(len(poses))))
    lines, rows, total = build_sequence(poses, order, timing, args.enable_wait,
                                        not args.keep_enabled)

    output = Path(args.output)
    poses_path = Path(args.poses) if args.poses else output.with_name(output.stem + "_poses.csv")
    header = [
        f"; Calibration run of the two-motor rig: {args.n} poses, generated by make_sequence.py",
        f"; on {datetime.now():%Y-%m-%d %H:%M}, with: {' '.join(sys.argv[1:] if argv is None else argv)}",
        f"; Predicted duration: {total / 60:.1f} min. Poses and hold times: {poses_path.name}",
        "; START WITH THE RIG AT HOME (pitch 0, roll 0, IMU upright).",
    ]
    output.write_text("\n".join(header + lines) + "\n", encoding="utf-8")
    with open(poses_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    errors = [row["error_deg"] for row in rows]
    print(f"{args.n} poses, order {args.order}: {output} and {poses_path}")
    print(f"Predicted duration: {total / 60:.1f} min "
          f"({sum(1 for line in lines if line.startswith('#MOVESTEPS'))} moves)")
    print(f"Rounding to the {STEP_DEG} degree steps: pose error up to "
          f"{max(errors):.2f} degrees (mean {sum(errors) / len(errors):.2f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
