# Control code of the two-motor rig

**New to the rig? Start with [`HOWTO.md`](HOWTO.md)**, a step-by-step guide from a new PC to a calibration run.

Python scripts that drive the two-motor rig: an STM32 board runs a TCP server and controls the two stepper motors; the PC sends it commands. The rig brings the IMU to static poses spread over the sphere, for the calibration described in [`docs/1_math_framework.md`](../../docs/1_math_framework.md).

| File | What it does |
|---|---|
| `stm32_client.py` | Sends commands to the STM32 and reads its answers (`#OK` / `#KO`); interactive prompt. |
| `stm32_sequence.py` | Runs a sequence file: commands and waits, with a safe stop if something goes wrong. |
| `make_sequence.py` | Generates the sequence file of a calibration run, and the table of its poses. |
| `stm32_simulator.py` | A simulated STM32, to test sequences without the rig. |
| `stm32_network.py` | Switches the Ethernet adapter of the PC to the STM32 network and back, and diagnoses the connection. |
| `HOWTO.md` | Step-by-step guide: network, one-time checks, a calibration run, troubleshooting. |
| `test_rig.py`, `test_network.py` | Tests, with the simulator and with fake system commands. |
| `example_sequence.txt`, `example_sequence_poses.csv` | An example made by `make_sequence.py`: 6 poses, held 10 s each. |
| `sequence.txt` | A short test sequence written by hand. `make_sequence.py` writes over it unless given another name (`-o`). |
| `network_config.txt` | Network settings of the PC and of the STM32. |

`stm32_client.py`, `stm32_sequence.py`, `stm32_network.py` and `stm32_simulator.py` need only Python 3.8 or later. `make_sequence.py` and the tests also need NumPy: they load `generate_pitch_roll_poses()` from `analysis/python/src/imu_analysis/rotations.py` in this repository, so the rest of `imu_analysis` (attitude filters with Numba, plots) does not need to be installed. On Linux, type `python3` instead of `python`, or run the scripts directly (`./make_sequence.py`).

---

## 1. Network

The STM32 is connected to the PC by a direct Ethernet cable. Its network is set in `network_config.txt`: the PC at 192.168.1.100 (mask 255.255.255.0), the STM32 at 192.168.1.113, port 1977. `stm32_network.py` sets the Ethernet adapter of the PC for it, and puts its previous settings back, to use the same port on another network:

```bash
python stm32_network.py list      # the network adapters of the PC
python stm32_network.py apply     # save the settings of the Ethernet adapter, set the STM32 ones
python stm32_network.py check     # can the PC reach the STM32?
python stm32_network.py restore   # put the saved settings back
```

- **Administrator rights.** `apply` and `restore` change a network adapter, which needs administrator rights. On Windows, a window asks for them (UAC) and shows the result. On Linux, if NetworkManager refuses, run them with `sudo`.
- **Which adapter.** The script changes only a wired adapter, never the Wi-Fi. With one wired adapter, it uses it; with several, name it: `apply --adapter "Ethernet 2"` (names as given by `list`).
- **The settings.** The address and mask of `network_config.txt`, with no gateway and no DNS server. The gateway and DNS servers listed in `network_config.txt` are not set: a direct cable leads nowhere else, and a gateway on it could take the internet traffic away from the Wi-Fi.
- **Saved settings.** `apply` saves the previous settings once (in `%LOCALAPPDATA%\stm32_rig` on Windows, `~/.local/state/stm32_rig` on Linux); applying again keeps them. `restore` puts them back and deletes the saved copy.
- **`check`** changes nothing and needs no administrator rights. It shows which adapter is on the STM32 network and which one the traffic to the STM32 takes, then opens a TCP connection to the STM32, and says what is wrong if it fails. It cannot connect while another program, such as `stm32_sequence.py`, is connected to the STM32.

On Windows, the script uses the PowerShell commands of Windows (`New-NetIPAddress`, ...); on Linux, NetworkManager (`nmcli`), with a connection profile named `stm32-rig`.

---

## 2. The commands of the rig

The STM32 answers `#OK` as soon as it **accepts** a command, not when a move is finished.

| Command | Effect |
|---|---|
| `#EN3`, `#DIS3` | Enable, disable the motors (device 3 of the STM32). |
| `#STEPSPEED<motor><speed>` | Speed of motor 1 or 2, in microsteps per second (20 to 32000). There are 16 microsteps per step, 3200 per turn. |
| `#MOVESTEPS<motor><direction><steps>` | Turn motor 1 or 2, in direction 1 or 2, by a number of **full** steps (200 per turn, 1.8 degrees each). |
| `#STOPSTEPPER<motor>` | Stop motor 1 or 2. |

Motor 1 has a horizontal shaft and turns the pitch, within [−90, 90] degrees of the flat position (0 to 180 degrees counter-clockwise from the hanging home, below); motor 2, carried by motor 1, turns the roll, within [−180, 180] degrees. These limits keep the cables from winding up.

**Mounting and directions.** Direction 1 turns a motor clockwise, direction 2 counter-clockwise, looking along its shaft. Motor 2 is mounted on the shaft of motor 1 (hub and bracket), its shaft perpendicular to that of motor 1, and the IMU is mounted on motor 2, its x axis along the shaft of motor 2. In the **flat position**, the IMU is flat (z up, x and y horizontal), the shaft of motor 1 points East and that of motor 2 North. From the flat position:

| Move | Accelerometer | Angle of the math framework |
|---|---|---|
| Motor 1, 90 degrees counter-clockwise (`#MOVESTEPS1250`) | x ≈ +1 g | pitch θ = +90 degrees |
| Motor 1, 90 degrees clockwise (`#MOVESTEPS1150`) | x ≈ −1 g | pitch θ = −90 degrees |
| Motor 2, 90 degrees counter-clockwise (`#MOVESTEPS2250`) | y ≈ +1 g | roll φ = −90 degrees |
| Motor 2, 90 degrees clockwise (`#MOVESTEPS2150`) | y ≈ −1 g | roll φ = +90 degrees |

So a positive pitch is motor 1 counter-clockwise, and a positive roll is motor 2 clockwise: `POSITIVE_DIRECTION = {PITCH_MOTOR: 2, ROLL_MOTOR: 1}` in `make_sequence.py`. If the mounting changes, change it there.

**Home.** The motors have no position sensor: every run starts and ends at a home position, from which all the moves are counted. By default, home is the **hanging position**, where the arm of motor 2 settles by its weight when the motors are off: motor 1 turned 90 degrees clockwise from the flat position, so the IMU x axis points down, y West and z North. In the angles of the math framework, it is pitch θ = −90 degrees and roll φ = 0, and the accelerometer reads (−1, 0, 0) g. From there, the poses take the pitch from 0 to 180 degrees counter-clockwise: the same range of motor 1, and the same poses, as from the flat position. Two consequences:

- The pitch of home sets itself: switch the motors off (`#DIS3`) and let the arm hang. The hanging position may be slightly off vertical (the centre of mass of the arm, the detent torque of motor 1), and `#EN3` moves it to the nearest full step: at home, the accelerometer should read z ≈ 0.
- The roll of home cannot be seen by the accelerometer: at home, the shaft of motor 2 is vertical, so turning it turns the IMU around gravity. Set it with a mark (z pointing North). An error there turns all the poses together around the x axis of the IMU: the calibration, which uses only the norm of the acceleration, is not affected, but the directions predicted in the table of poses are.

At the end of a run, the rig comes back home before `#DIS3`, so nothing moves when the motors lose their torque. `make_sequence.py --home flat` starts and ends the runs at the flat position instead.

---

## 3. A calibration run

1. **Generate the sequence**: for example 50 poses, held 10 s each, at 800 microsteps/s (a quarter of a turn per second):
   ```bash
   python make_sequence.py 50 --hold 10 --speed 800
   ```
   This writes `sequence.txt` and `sequence_poses.csv`, and prints the predicted duration (about 10 minutes here). `python make_sequence.py --help` lists the other options.
2. **Test it with the simulator** (optional, takes as long as the run): in a first terminal, `python stm32_simulator.py`; in a second one, `python stm32_sequence.py sequence.txt --host 127.0.0.1`. The simulator prints a warning if a command reaches a motor that is still turning, or if an angle goes beyond its limits.
3. **Connect to the STM32**: `python stm32_network.py apply` once (section 1), then `python stm32_network.py check`.
4. **Put the rig at home** (section 2): motors off, the arm hanging, the roll on its mark. The motors have no position sensor: every run must start at home, and ends there.
5. **Start the IMU recording, then run the sequence**, keeping a log of the commands:
   ```bash
   python stm32_sequence.py sequence.txt --log run.csv
   ```
   Ctrl+C stops the sequence; the motors are then stopped with `#STOPSTEPPER1` and `#STOPSTEPPER2`. After a stop, put the rig back at home by hand (or with `stm32_client.py`) before the next run.

### Finding the poses in the IMU recording

`sequence_poses.csv` has one row per pose, in the order of the run:
- the target direction (`target_x`, `target_y`, `target_z`) and the direction actually reached, after rounding the angles to whole steps (`gravity_x`, `gravity_y`, `gravity_z`: the expected accelerometer reading, in g), with the angle between them (`error_deg`: at most about 1.3 degrees, half a step on each axis);
- the angles (`pitch_deg`, `roll_deg`) and the predicted start and end of the hold (`hold_start_s`, `hold_end_s`), in seconds from the first command.

`run.csv` gives the clock time at which each command was sent. The holds are the still periods of the recording: `find_blocks()` of `imu_analysis` finds them, as for the offsets (`compute_offsets()`, walkthrough 3 of this repository); the predicted times tell which pose each one is.

---

## 4. How the sequence is built

**Poses.** `generate_pitch_roll_poses()` of `imu_analysis` spreads the poses over the sphere (Fibonacci sphere) and gives the pitch θ and roll φ of each. The angles are rounded to whole steps (1.8 degrees), and the positions of the motors are counted in steps, so that rounding errors do not add up.

**Order of the two rotations.** Two rotations do not commute in general, but here the order of the moves does not matter. Take the axes of the IMU in the flat position: x along the shaft of motor 2 (North), y to the West, z up; the shaft of motor 1 then points along −y (East). Turning motor 1 counter-clockwise by α and motor 2 counter-clockwise by β gives the orientation $`R = R_y(-\alpha)\,R_x(\beta)`$: motor 2 is carried by motor 1, so its rotation comes second in the product, whichever motor moved first. Gravity in the frame of the IMU is then

$$\mathbf{g}_\text{IMU} = R^T (0, 0, 1)^T = R_x(-\beta)\,R_y(\alpha)\,(0, 0, 1)^T,$$

the formula of the math framework ($`R_x(\phi)R_y(\theta)\mathbf{v}_0`$) with θ = α and φ = −β, as the readings of section 2 show. The order of the matrices reflects the order of the motors along the mechanical chain, not the order of the moves. Only the path between two poses depends on the order of the moves, and nothing is measured during the moves. Both motors therefore turn at the same time: the roll move (`#MOVESTEPS2…`) is sent as soon as the pitch move (`#MOVESTEPS1…`) is answered `#OK`, and the wait after it covers the longer of the two moves. With `--sequential`, the pitch turns first, then the roll, for an STM32 that cannot turn both motors at once (to check, see section 5).

**Order of the poses.** The motors go straight from one pose to the next, never via home, so pitch and roll never leave their ranges, even when they turn at the same time. By default (`--order optimized`), the poses are reordered to shorten the moves: nearest neighbour, then 2-opt. At pitch ±90 degrees, the roll axis is vertical and any roll gives the same pose, so the roll does not move.

**Waits.** Since `#OK` comes as soon as a command is accepted, the wait after a move is its predicted duration, steps × 16 / speed, plus a margin (`--margin`, 0.3 s by default, and `--margin-fraction`, 5% of the move), in case the motors ramp their speed up and down. After the last move to a pose come a settling time (`--settle`, 1 s) and the hold (`--hold`).

**Safe stop.** The sequence file starts with `safe #STOPSTEPPER1` and `safe #STOPSTEPPER2`: if the sequence stops early (`#KO`, no answer, Ctrl+C), `stm32_sequence.py` sends both. This is a convenience, not a safety device: it cannot work if the cable, the PC or the STM32 fails. A timeout in the firmware, which brings the motors to a safe state when the PC stops talking, and an emergency stop button would.

---

## 5. Checks to make once on the rig

1. **Directions** (done: see "Mounting and directions" in section 2). To confirm the whole model, signs and order of the rotations, with one pose: from the hanging home, pitch +30.6 degrees and roll +30.6 degrees (`#MOVESTEPS1267`, i.e. 90 + 30.6 degrees counter-clockwise, and `#MOVESTEPS2117`) should read x ≈ +0.51 g, y ≈ −0.44 g, z ≈ +0.74 g. With the rotations in the other order, x and y would be swapped (+0.44 and −0.51). See [`HOWTO.md`](HOWTO.md), section 2.
2. **Timing.** Watch a run with long moves: each move should end before the next command. If not, increase `--margin`.
3. **Both motors at once.** The sequences turn both motors at the same time: check that the STM32 does (otherwise, generate them with `--sequential`). And what does it do with a `#MOVESTEPS` for a motor that is still turning (rejects it, queues it, or replaces the current move)? The waits are meant to avoid it, with their margin.

---

## 6. Tests

From this folder:

```bash
python -m unittest test_rig test_network
```

The tests check the poses against `imu_analysis`, the sequence files, runs with the simulator (no rig needed), and the network commands with fake system commands (nothing on the PC is changed).
