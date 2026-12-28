# How to use the two-motor rig, step by step

This guide takes you from a PC that has never talked to the rig to a complete calibration run. [`README.md`](README.md) explains how the scripts work and why.

The commands below are typed in a terminal (for example the terminal of Positron), **in the folder `rig/code`** of this repository. They are written as on Windows. **On Linux, type `python3` instead of `python`** (Ubuntu has no `python` command unless you install it with `sudo apt install python-is-python3`), or run the scripts directly: `./make_sequence.py ...`. The example outputs are shortened; your names, addresses and times will differ.

---

## 0. What you need

- The rig: the two motors, the STM32 board, its power supply, and an Ethernet cable from the board to the PC.
- The IMU on the rig, and whatever you use to record it.
- Python 3.8 or later, with NumPy for `make_sequence.py` (`pip install numpy`, or on Ubuntu `sudo apt install python3-numpy`). The other scripts need nothing else, and the rest of IMU-analysis does not need to be installed.
- This repository, for example `git clone https://github.com/TheSpatialBrain/IMU-analysis`, then go to `IMU-analysis/rig/code`.

> **Commands with `#` must be in quotes** when typed on the command line, as in `-c "#EN3"`: otherwise, PowerShell and bash read `#` as the start of a comment, and nothing is sent. Inside the prompt of `stm32_client.py` and in sequence files, no quotes are needed.

---

## 1. The first time on a PC: the network

### 1.1 Connect

Connect the Ethernet cable between the STM32 board and the PC, and switch the board on.

### 1.2 See the adapters

```bash
python stm32_network.py list
```

```
Ethernet (wired, cable connected, Intel(R) Ethernet Connection)
    addresses: 169.254.12.7/16; settings: automatic (DHCP)
Wi-Fi (wireless, connected, Intel(R) Wi-Fi 6E AX211)
    addresses: 192.168.0.20/24; settings: automatic (DHCP)
    gateway: 192.168.0.1
```

Note the name of the wired adapter the cable is plugged into (here `Ethernet`). The script never changes the Wi-Fi.

### 1.3 Set the adapter for the STM32

```bash
python stm32_network.py apply
```

On Windows, a window asks for administrator rights; accept it. The result is shown in a new window, which closes when you press Enter:

```
Saved the settings of Ethernet in C:\Users\you\AppData\Local\stm32_rig\network_Ethernet.json
Ethernet: 192.168.1.100/24, no gateway, no DNS.
```

On Linux, if NetworkManager refuses ("Not authorized"), run `sudo python3 stm32_network.py apply`, and later `restore` with `sudo` too (the saved settings are then in root's folder). Adapter names look like `enp57s0u1u1` there: `apply --adapter enp57s0u1u1`.

If `apply` says there is no link on the adapter, check that the cable is in that port and that the board is on, then run `apply` again.

If the PC has several wired adapters, the script asks which one: `python stm32_network.py apply --adapter "Ethernet 2"`, with the name given by `list`.

The adapter keeps these settings, even after a restart, until you run `restore` (section 5).

### 1.4 Check the connection

```bash
python stm32_network.py check
```

```
Settings (network_config.txt): PC 192.168.1.100/24, STM32 192.168.1.113:1977
On 192.168.1.0/24: Ethernet (192.168.1.100/24)
Route to 192.168.1.113: via Ethernet, from 192.168.1.100
TCP connection to 192.168.1.113:1977: OK (2 ms)
The PC can reach the STM32.
```

Any line starting with `PROBLEM:` says what is wrong; see section 6.

### 1.5 Talk to the STM32

```bash
python stm32_client.py
```

```
Connected to 192.168.1.113:1977. Type 'exit' to quit.
PC    > #EN3
STM32 > #OK
PC    > #DIS3
STM32 > #OK
PC    > exit
```

`#EN3` switches the motors on (they hold their position), `#DIS3` switches them off. A command the STM32 does not know is answered `#KO`.

---

## 2. Once on the rig: check the poses

The directions of the motors are set in `make_sequence.py` from the mounting of the rig (see [`README.md`](README.md), section 2): a positive pitch is motor 1 counter-clockwise (`#MOVESTEPS12…`), a positive roll is motor 2 clockwise (`#MOVESTEPS21…`). One pose confirms them, and the order of the two rotations, with the IMU recording:

1. Put the rig at **home**: motors off (`python stm32_client.py -c "#DIS3"`), let the arm hang, and turn the roll to its mark (IMU z pointing North).
2. Start the IMU recording. At home, the accelerometer should read **x ≈ −1 g, y ≈ 0, z ≈ 0**. The roll does not change this reading: only the mark sets it.
3. Pitch and roll +30.6 degrees: motor 1 turns 90 + 30.6 degrees counter-clockwise (67 steps) and motor 2 30.6 degrees clockwise (17 steps). Wait a few seconds, then back home and motors off:
   ```bash
   python stm32_client.py -c "#EN3" "#STEPSPEED1800" "#STEPSPEED2800" "#MOVESTEPS1267" "#MOVESTEPS2117"
   python stm32_client.py -c "#MOVESTEPS1167" "#MOVESTEPS2217" "#DIS3"
   ```
4. During the wait, the accelerometer should read **x ≈ +0.51 g, y ≈ −0.44 g, z ≈ +0.74 g**.
   - x and y swapped (x ≈ +0.44, y ≈ −0.51): the rotations do not compose as expected; tell whoever maintains the code.
   - x or y with the wrong sign: the mounting differs from the README; change `POSITIVE_DIRECTION` near the top of `make_sequence.py` (`1` to `2` or back for that motor).

---

## 3. A calibration run

### 3.1 Generate the sequence

Choose the number of poses, the hold time in each, and the speed of the motors (in microsteps per second; 800 is a quarter of a turn per second). Name the files after the run:

```bash
python make_sequence.py 50 --hold 10 --speed 800 -o run_2026-12-23.txt
```

```
50 poses, order optimized: run_2026-12-23.txt and run_2026-12-23_poses.csv
Predicted duration: 9.8 min (100 moves)
Rounding to the 1.8 degree steps: pose error up to 1.13 degrees (mean 0.58)
```

`python make_sequence.py --help` lists the other options (settling time, margins, order of the poses).

### 3.2 Test it without the rig (optional)

In a first terminal:

```bash
python stm32_simulator.py
```

In a second one:

```bash
python stm32_sequence.py run_2026-12-23.txt --host 127.0.0.1
```

The simulator takes as long as the run. At the end, it should print `0 warning(s)` and both motors at 0 degrees. Stop it with Ctrl+C.

### 3.3 Before the run

- `python stm32_network.py check` ends with `The PC can reach the STM32.`
- The rig is at **home**: motors off and the arm hanging (the accelerometer reads x ≈ −1 g), the roll on its mark. The motors have no position sensor, so the run assumes it starts there.
- Nothing can hit the rig or catch its cables.

### 3.4 Run

Start the IMU recording, then:

```bash
python stm32_sequence.py run_2026-12-23.txt --log run_2026-12-23_log.csv
```

```
Safe stop: #STOPSTEPPER1, #STOPSTEPPER2
19:02:11.004  [1/104] #EN3 -> #OK (3 ms)
19:02:11.507  [2/104] #STEPSPEED1800 -> #OK (2 ms)
...
19:11:58.120  [104/104] #DIS3 -> #OK (2 ms)
Sequence complete.
```

Each line shows the clock time, the command and its answer. At the end, the rig is back home (the arm hanging) and the motors are off. Stop the IMU recording.

**To stop early**, press Ctrl+C: both motors stop (`SAFE STOP #STOPSTEPPER1 -> #OK`, then motor 2). The rig is then somewhere between two poses: bring it back home before the next run. Switch the motors off (`python stm32_client.py -c "#DIS3"`): the arm hangs by itself. Then turn the roll to its mark.

### 3.5 Keep the files together

Keep the IMU recording with the three files of the run:

| File | Content |
|---|---|
| `run_2026-12-23.txt` | The commands and waits. |
| `run_2026-12-23_poses.csv` | One row per pose, in order: the direction of gravity expected in the IMU frame (`gravity_x`, `gravity_y`, `gravity_z`, in g), and the predicted start and end of the hold (`hold_start_s`, `hold_end_s`, from the first command). |
| `run_2026-12-23_log.csv` | The clock time at which each command was sent. |

The holds are the still periods of the IMU recording; the predicted times tell which pose each one is (see [`README.md`](README.md), "Finding the poses in the IMU recording").

---

## 4. Next runs

The network settings stay: start at section 3, with `check` (3.3).

---

## 5. When you are done: the network back

To use the Ethernet port on another network again:

```bash
python stm32_network.py restore
```

```
Ethernet: previous settings restored.
```

As for `apply`, Windows asks for administrator rights. Next time, start again at 1.3.

---

## 6. Troubleshooting

| What you see | Likely cause | What to do |
|---|---|---|
| `PROBLEM: no adapter has an address on 192.168.1.0/24` | The adapter is not set for the STM32. | `python stm32_network.py apply` (1.3). |
| `TCP connection ...: no answer` | Cable unplugged, board off, or wrong address. | Check the cable and the power; the board's address is in `network_config.txt`. |
| `TCP connection ...: refused` | The board answers, but its server is not running. | Reset or switch the board off and on. |
| `PROBLEM: ... goes through a gateway` or `... wireless adapter` | The traffic to the STM32 does not take the cable. | `apply` on the right adapter (`--adapter`), then `check`. |
| `check` fails while a sequence runs | The STM32 accepts one connection at a time. | Normal: check before or after the run. |
| `several wired adapters` | The script cannot guess which one. | Add `--adapter "name"`, with a name from `list`. |
| Nothing sent with `-c #EN3` | `#` read as a comment. | Quotes: `-c "#EN3"`. |
| `#KO` | Command unknown or malformed. | Check its spelling against [`README.md`](README.md), section 2. |
| `Sequence stopped: no answer ...` | The board stopped answering. | Motors stopped as far as possible: check the rig, bring it home, check the board, then run again. |
| `make_sequence.py needs NumPy` | NumPy missing (only `make_sequence.py` needs it). | `pip install numpy`, or on Ubuntu `sudo apt install python3-numpy`. |
| `Command 'python' not found` (Linux) | Ubuntu has only `python3`. | Type `python3`, run `./script.py`, or `sudo apt install python-is-python3`. |
| `python` is not recognized (Windows) | Python is not on the PATH of this terminal. | Use the terminal of Positron, where `python` works. |
