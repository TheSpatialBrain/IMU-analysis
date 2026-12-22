#!/usr/bin/env python3
"""Send a timed series of commands to the STM32.

Each command is sent only after the previous one was answered with #OK.
The sequence stops at the first #KO, missing answer, lost connection or Ctrl+C,
and then sends the safe-stop commands that the file defines.

Keep this file in the same folder as stm32_client.py.

    python stm32_sequence.py sequence.txt
    python stm32_sequence.py sequence.txt --repeat 10
    python stm32_sequence.py sequence.txt --log run.csv

Sequence file, one item per line:
    #CMD1        a command
    wait 5       seconds between the command above and the one below
    safe #STOP   command to send if the sequence stops early (several lines
                 allowed: they are sent in the order of the file)
    ; text       a comment (";" because "#" starts a command)

--log writes the time at which each command was sent and its answer (CSV),
to find the poses in the IMU recording.

All timing comes from the file: a "wait" is required between two commands, and
after the last one if --repeat is used (it is the gap between two rounds).

A wait runs from one send to the next. If the answer takes longer than the
wait, the next command is sent as soon as #OK arrives.

The safe stop is a convenience, not a safety device: it cannot work if the
cable, the PC or the STM32 fails, or if the terminal window is closed.

Exit code: 0 = all #OK, 1 = a #KO, 2 = any other error, 130 = Ctrl+C,
3 = stopped early and the safe stop was not confirmed.
"""

import argparse
import csv
import math
import signal
import sys
import time
from datetime import datetime

from stm32_client import (EOL, EOLS, HOST, PORT, TIMEOUT, Stm32Client,
                          Stm32Error)

SAFE_ATTEMPTS = 3   # tries for the safe-stop command
SAFE_PAUSE = 1.0    # seconds between those tries


def seconds(text):
    value = float(text)
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"invalid duration: {text}")
    return value


def count(text):
    value = int(text)
    if value < 1:
        raise ValueError(f"must be at least 1: {text}")
    return value


def is_command(text):
    return (text.startswith("#") and len(text) > 1
            and text.isascii() and text.isprintable())


def load_sequence(path, repeat=1):
    """Return (steps, list of safe-stop commands, possibly empty).

    Each step is [command, seconds before the next command]. The last one may
    have None instead of a duration if the sequence runs only once.
    """
    steps = []
    safe = []
    with open(path, encoding="utf-8-sig") as file:
        for number, line in enumerate(file, 1):
            line = line.strip()
            if not line or line.startswith(";"):
                continue
            words = line.split()
            if is_command(line):
                if steps and steps[-1][1] is None:
                    raise ValueError(f"{path}, line {number}: missing 'wait "
                                     f"SECONDS' before {line!r}")
                steps.append([line, None])
            elif words[0].lower() == "safe":
                command = line[4:].strip()
                if not is_command(command):
                    raise ValueError(f"{path}, line {number}: expected "
                                     f"'safe #COMMAND': {line!r}")
                safe.append(command)
            elif (words[0].lower() == "wait" and len(words) == 2
                  and steps and steps[-1][1] is None):
                try:
                    steps[-1][1] = seconds(words[1])
                except ValueError:
                    raise ValueError(
                        f"{path}, line {number}: invalid wait: {line!r}"
                    ) from None
            else:
                raise ValueError(f"{path}, line {number}: expected a #command, "
                                 "one 'wait SECONDS' after a command, or "
                                 f"'safe #COMMAND': {line!r}")
    if not steps:
        raise ValueError(f"{path}: no commands found")
    if repeat > 1 and steps[-1][1] is None:
        raise ValueError(f"{path}: --repeat needs a 'wait SECONDS' after the "
                         "last command, for the gap between two rounds")
    return steps, safe


def log(text, end="\n"):
    clock = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    print(f"{clock}  {text}", end=end, flush=True)


class RunLog:
    """CSV of the commands sent: clock time, seconds since the start, answer."""

    def __init__(self, path=None):
        self.start = time.monotonic()
        self._file = open(path, "w", newline="", encoding="utf-8") if path else None
        if self._file:
            self._writer = csv.writer(self._file)
            self._writer.writerow(["time", "elapsed_s", "round", "step", "command",
                                   "answer", "answer_ms"])

    def write(self, sent_at, round_number, step, command, answer, answer_ms):
        if self._file:
            clock = datetime.now().isoformat(timespec="milliseconds")
            self._writer.writerow([clock, f"{sent_at - self.start:.3f}", round_number,
                                   step, command, answer, f"{answer_ms:.0f}"])
            self._file.flush()

    def close(self):
        if self._file:
            self._file.close()


def run_sequence(client, steps, repeat=1, run_log=None):
    """Run all rounds. Return True if every command was answered with #OK."""
    run_log = run_log or RunLog()
    next_send = time.monotonic()
    for round_number in range(1, repeat + 1):
        if repeat > 1:
            print(f"Round {round_number}/{repeat}", flush=True)
        for number, (command, delay) in enumerate(steps, 1):
            time.sleep(max(0, next_send - time.monotonic()))
            log(f"[{number}/{len(steps)}] {command} -> ", end="")
            start = time.monotonic()
            next_send = start + (delay or 0)
            try:
                ok = client.command(command)
            except Stm32Error:
                print("no answer", flush=True)
                run_log.write(start, round_number, number, command, "none",
                              (time.monotonic() - start) * 1000)
                raise
            except KeyboardInterrupt:
                # Its answer may still arrive: do not let it be mistaken for
                # the answer to the safe stop.
                client.close()
                raise
            elapsed = (time.monotonic() - start) * 1000
            print(f"{'#OK' if ok else '#KO'} ({elapsed:.0f} ms)", flush=True)
            run_log.write(start, round_number, number, command, "#OK" if ok else "#KO", elapsed)
            if not ok:
                return False
    return True


def safe_stop(client, commands):
    """Send each safe command until it is answered with #OK. Return success."""
    # A second Ctrl+C must not interrupt the safe stop.
    previous = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        all_ok = True
        for command in commands:
            for attempt in range(1, SAFE_ATTEMPTS + 1):
                if attempt > 1:
                    time.sleep(SAFE_PAUSE)
                try:
                    ok = client.command(command)  # reconnects if needed
                    result = "#OK" if ok else "#KO"
                except Stm32Error as exc:
                    ok, result = False, str(exc)
                log(f"SAFE STOP {command} -> {result}")
                if ok:
                    break
            else:
                all_ok = False
        return all_ok
    finally:
        signal.signal(signal.SIGINT, previous)


def run_with_safe_stop(client, steps, safe, repeat, run_log=None):
    """Run the sequence and return the exit code."""
    code = 2
    try:
        if run_sequence(client, steps, repeat, run_log):
            code = 0
            print("Sequence complete.")
        else:
            code = 1
            print("Sequence stopped: command rejected (#KO).")
    except Stm32Error as exc:
        print(f"Sequence stopped: {exc}")
    except KeyboardInterrupt:
        code = 130
        print("\nSequence interrupted.")
    finally:
        if code != 0:
            if not safe:
                print("WARNING: no safe-stop command defined, the STM32 stays "
                      "in its current state.")
            elif not safe_stop(client, safe):
                code = 3
                print("WARNING: SAFE STOP NOT CONFIRMED. Check the equipment.")
    return code


def main():
    parser = argparse.ArgumentParser(
        description="Send a timed series of commands to the STM32")
    parser.add_argument("file", help="sequence file: commands and waits")
    parser.add_argument("-n", "--repeat", type=count, default=1,
                        help="number of times to run the sequence (default: 1)")
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--timeout", type=seconds, default=TIMEOUT,
                        help="longest wait for #OK (default: %(default)s s)")
    parser.add_argument("--eol", choices=EOLS, default=EOL)
    parser.add_argument("--debug", action="store_true",
                        help="show the exact bytes sent and received")
    parser.add_argument("--log", metavar="FILE",
                        help="write the time and answer of each command to FILE (CSV)")
    args = parser.parse_args()

    try:
        # The whole file is checked before anything is sent.
        steps, safe = load_sequence(args.file, args.repeat)
        print(f"Safe stop: {', '.join(safe) or 'NONE (add a line: safe #COMMAND)'}")
        run_log = RunLog(args.log)
        try:
            with Stm32Client(args.host, args.port, args.timeout, args.eol,
                             args.debug) as client:
                return run_with_safe_stop(client, steps, safe, args.repeat, run_log)
        finally:
            run_log.close()
    except (OSError, ValueError, Stm32Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nInterrupted.")
        return 130


if __name__ == "__main__":
    sys.exit(main())