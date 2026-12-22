# Control code of the two-motor rig

Python scripts that drive the two-motor rig: an STM32 board runs a TCP server and controls the two stepper motors; the PC sends it commands. The rig brings the IMU to static poses spread over the sphere, for the calibration described in [`docs/1_math_framework.md`](../../docs/1_math_framework.md).

| File | What it does |
|---|---|
| `stm32_client.py` | Sends commands to the STM32 and reads its answers (`#OK` / `#KO`); interactive prompt. |
| `stm32_sequence.py` | Runs a sequence file: commands and waits, with a safe stop if something goes wrong. |
| `make_sequence.py` | Generates the sequence file of a calibration run, and the table of its poses. |
| `stm32_simulator.py` | A simulated STM32, to test sequences without the rig. |
| `test_rig.py` | Tests, with the simulator. |
| `example_sequence.txt`, `example_sequence_poses.csv` | An example made by `make_sequence.py`: 6 poses, held 10 s each. |
| `sequence.txt` | A short test sequence written by hand. `make_sequence.py` writes over it unless given another name (`-o`). |
| `network_config.txt` | Network settings of the PC and of the STM32. |

`stm32_client.py`, `stm32_sequence.py` and `stm32_simulator.py` need only Python 3.8 or later. `make_sequence.py` and the tests also need NumPy and `imu_analysis` (the Python package of this repository); if `imu_analysis` is not installed, they import it from this repository.

---

## 1. The commands of the rig

The STM32 answers `#OK` as soon as it **accepts** a command, not when a move is finished.

| Command | Effect |
|---|---|
| `#EN3`, `#DIS3` | Enable, disable the motors (device 3 of the STM32). |
| `#STEPSPEED<motor><speed>` | Speed of motor 1 or 2, in microsteps per second (20 to 32000). There are 16 microsteps per step, 3200 per turn. |
| `#MOVESTEPS<motor><direction><steps>` | Turn motor 1 or 2, in direction 1 or 2, by a number of **full** steps (200 per turn, 1.8 degrees each). |
| `#STOPSTEPPER<motor>` | Stop motor 1 or 2. |

Motor 1 has a horizontal shaft and turns the pitch, within [−90, 90] degrees of home; motor 2, carried by motor 1, turns the roll, within [−180, 180] degrees. These limits keep the cables from winding up.

---

## 2. A calibration run

1. **Generate the sequence**: for example 50 poses, held 10 s each, at 800 microsteps/s (a quarter of a turn per second):
   ```bash
   python make_sequence.py 50 --hold 10 --speed 800
   ```
   This writes `sequence.txt` and `sequence_poses.csv`, and prints the predicted duration (about 10 minutes here). `python make_sequence.py --help` lists the other options.
2. **Test it with the simulator** (optional, takes as long as the run): in a first terminal, `python stm32_simulator.py`; in a second one, `python stm32_sequence.py sequence.txt --host 127.0.0.1`. The simulator prints a warning if a command reaches a motor that is still turning, or if an angle goes beyond its limits.
3. **Put the rig at home**: pitch 0, roll 0, IMU upright. The motors have no position sensor: every run must start at home, and ends there.
4. **Start the IMU recording, then run the sequence**, keeping a log of the commands:
   ```bash
   python stm32_sequence.py sequence.txt --log run.csv
   ```
   Ctrl+C stops the sequence; the motors are then stopped with `#STOPSTEPPER1` and `#STOPSTEPPER2`. After a stop, put the rig back at home by hand (or with `stm32_client.py`) before the next run.

### Finding the poses in the IMU recording

`sequence_poses.csv` has one row per pose, in the order of the run:
- the target direction (`target_x`, `target_y`, `target_z`) and the direction actually reached, after rounding the angles to whole steps (`gravity_x`, `gravity_y`, `gravity_z`: the expected accelerometer reading, in g), with the angle between them (`error_deg`, below 1 degree);
- the angles (`pitch_deg`, `roll_deg`) and the predicted start and end of the hold (`hold_start_s`, `hold_end_s`), in seconds from the first command.

`run.csv` gives the clock time at which each command was sent. The holds are the still periods of the recording: `find_blocks()` of `imu_analysis` finds them, as for the offsets (`compute_offsets()`, walkthrough 3 of this repository); the predicted times tell which pose each one is.

---

## 3. How the sequence is built

**Poses.** `generate_pitch_roll_poses()` of `imu_analysis` spreads the poses over the sphere (Fibonacci sphere) and gives the pitch θ and roll φ of each. The angles are rounded to whole steps (1.8 degrees), and the positions of the motors are counted in steps, so that rounding errors do not add up.

**Order of the two rotations.** Two rotations do not commute in general, but here the order of the moves does not matter. Motor 2 is carried by motor 1, so the orientation of the IMU is always $`R_\text{pitch}(\alpha)\,R_\text{roll}(\beta)`$ for the angles α and β of the two motors, whichever moved first. Gravity in the frame of the IMU is then

$$\mathbf{g}_\text{IMU} = \big(R_y(\alpha)R_x(\beta)\big)^T \mathbf{g}_\text{up} = R_x(-\beta)\,R_y(-\alpha)\,(0, 0, 1)^T,$$

the formula of the math framework ($`R_x(\phi)R_y(\theta)\mathbf{v}_0`$), with θ and φ the motor angles up to their sign (set by `POSITIVE_DIRECTION`, see section 4). The order of the matrices reflects the order of the motors along the mechanical chain, not the order of the moves. Only the path between two poses depends on the order of the moves, and nothing is measured during the moves. Both motors therefore turn at the same time: the roll move (`#MOVESTEPS2…`) is sent as soon as the pitch move (`#MOVESTEPS1…`) is answered `#OK`, and the wait after it covers the longer of the two moves. With `--sequential`, the pitch turns first, then the roll, for an STM32 that cannot turn both motors at once (to check, see section 4).

**Order of the poses.** The motors go straight from one pose to the next, never via home, so pitch and roll never leave their ranges, even when they turn at the same time. By default (`--order optimized`), the poses are reordered to shorten the moves: nearest neighbour, then 2-opt. At pitch ±90 degrees, the roll axis is vertical and any roll gives the same pose, so the roll does not move.

**Waits.** Since `#OK` comes as soon as a command is accepted, the wait after a move is its predicted duration, steps × 16 / speed, plus a margin (`--margin`, 0.3 s by default, and `--margin-fraction`, 5% of the move), in case the motors ramp their speed up and down. After the last move to a pose come a settling time (`--settle`, 1 s) and the hold (`--hold`).

**Safe stop.** The sequence file starts with `safe #STOPSTEPPER1` and `safe #STOPSTEPPER2`: if the sequence stops early (`#KO`, no answer, Ctrl+C), `stm32_sequence.py` sends both. This is a convenience, not a safety device: it cannot work if the cable, the PC or the STM32 fails. A timeout in the firmware, which brings the motors to a safe state when the PC stops talking, and an emergency stop button would.

---

## 4. Checks to make once on the rig

1. **Directions.** `POSITIVE_DIRECTION` in `make_sequence.py` gives the direction argument of `#MOVESTEPS` that increases the pitch and the roll of the math framework. With the IMU recording, from home:
   - `#MOVESTEPS1117` (pitch +30.6 degrees): the accelerometer should read x ≈ +0.51 g. If it reads −0.51 g, change `POSITIVE_DIRECTION[PITCH_MOTOR]` to 2.
   - back home, then `#MOVESTEPS2117` (roll +30.6 degrees): y ≈ −0.51 g. If +0.51 g, change `POSITIVE_DIRECTION[ROLL_MOTOR]` to 2.
2. **Timing.** Watch a run with long moves: each move should end before the next command. If not, increase `--margin`.
3. **Both motors at once.** The sequences turn both motors at the same time: check that the STM32 does (otherwise, generate them with `--sequential`). And what does it do with a `#MOVESTEPS` for a motor that is still turning (rejects it, queues it, or replaces the current move)? The waits are meant to avoid it, with their margin.

---

## 5. Tests

From this folder:

```bash
python -m unittest test_rig
```

The tests check the poses against `imu_analysis`, the sequence files, and runs with the simulator (no rig needed).
