"""Command line interface: `ekagra demo`, `ekagra live --port COM3`, `ekagra live --ws`,
`ekagra calibrate --ws --out asha.json` and `ekagra summary session.csv`.

`live --port` reads `firmware/ekagra_usb` over USB serial; `live --ws [URL]` reads
`firmware/ekagra_wifi` over its WebSocket (default ws://192.168.4.1:81, needs
`pip install ekagra[wifi]`) and warns at the end if any packets were lost.

Both commands accept `--csv FILE` to save one row per window (scores and band
powers) for later analysis in a spreadsheet or pandas, and `--calibration FILE` to
score with a person's own midpoints saved by `ekagra.save_calibration`.

A flat window (electrode off, amplifier unpowered) is reported as "no signal"
instead of a fake 0/0 score; its CSV row keeps the time but leaves the scores blank.

If `live` cannot open the serial port (wrong name, unplugged, port busy) or
pyserial is missing, it prints a short hint and exits with status 1 instead of
a traceback; so does `live --ws` when the headset cannot be reached or drops the
connection mid-run, and `live --port` when the USB cable is pulled mid-run. The
same goes for a `--csv` path that cannot be written (missing folder, no
permission); `live` then closes the serial port before exiting.

`calibrate` records one person for `--seconds` relaxed (eyes open, calm) and then
`--seconds` focused (mental arithmetic) from the same `--port` or `--ws` headset,
or from simulated EEG with `--simulate`, and saves their midpoints to `--out FILE`
for `live --calibration FILE`. When run in a terminal it waits for Enter before
each phase, so the person can settle into the state first; samples that streamed
in during that wait are discarded, so each phase records only what came after it.

`summary FILE` reads a CSV written by `--csv` and prints the session length, how
many windows had no signal, and the mean, lowest and highest focus and relax
scores with the share of windows at or above `--threshold` (default 50) and the
longest unbroken run of such windows (a flat window ends a run).

Numeric options are checked up front: `nan`/`inf` (which `float()` accepts) and
negative `--max-silence` or a `--count` or `--baud` below 1 are usage errors (exit
status 2), not tracebacks or runs that silently do nothing.

Ctrl+C stops `demo` and `live` quietly (exit status 0, the CSV keeps every finished
row) and cancels `calibrate` without saving (exit status 1), with or without a headset.
"""

from __future__ import annotations

import argparse
import csv
import math
import os
import sys
import time
from typing import TextIO

import numpy as np

from ekagra.bands import BANDS
from ekagra.calibration import calibrate, load_calibration, save_calibration
from ekagra.metrics import MIN_FS_HZ, MIN_WINDOW_S, Calibration, FlatSignalError, FocusScore, focus_score
from ekagra.report import format_summary, summarize_csv
from ekagra.sources import DEFAULT_WS_URL, EkagraWebSocket, SerialSource, SimulatedEEG

CSV_FIELDS = ["window", "t_start_s", "focus", "relax", "engagement_index", *BANDS]


def _finite_float(text: str) -> float:
    """argparse type: a float that is not NaN or infinite."""
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid number: {text!r}") from None
    if not math.isfinite(value):
        raise argparse.ArgumentTypeError(f"must be a finite number, got {text!r}")
    return value


def _positive_int(text: str) -> int:
    """argparse type: an integer of at least 1."""
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid whole number: {text!r}") from None
    if value < 1:
        raise argparse.ArgumentTypeError(f"must be at least 1, got {value}")
    return value


def _bar(value: float, width: int = 30) -> str:
    filled = int(round(value / 100 * width))
    return "#" * filled + "-" * (width - filled)


def _csv_row(i: int, window: float, s: FocusScore | None) -> dict[str, object]:
    row: dict[str, object] = {"window": i, "t_start_s": round(i * window, 3)}
    if s is None:  # flat window: keep the timeline, leave the scores blank
        return row
    row.update(
        {
            "focus": s.focus,
            "relax": s.relax,
            "engagement_index": f"{s.engagement_index:.6g}",
        }
    )
    row.update({band: f"{s.bands.get(band, 0.0):.6g}" for band in BANDS})
    return row


def _run(
    source,
    fs: float,
    window: float,
    count: int | None,
    mains: float,
    csv_file: TextIO | None = None,
    calibration: Calibration | None = None,
) -> None:
    writer = None
    if csv_file is not None:
        writer = csv.DictWriter(csv_file, fieldnames=CSV_FIELDS)
        writer.writeheader()
    i = 0
    while count is None or i < count:
        x = source.read(window)
        try:
            s = focus_score(x, fs, mains_hz=mains, calibration=calibration)
        except FlatSignalError:
            s = None
            print("no signal: flat window, check the electrodes")
        else:
            print(f"focus {s.focus:5.1f} [{_bar(s.focus)}]  relax {s.relax:5.1f} [{_bar(s.relax)}]")
        sys.stdout.flush()
        if writer is not None:
            writer.writerow(_csv_row(i, window, s))
            csv_file.flush()
        i += 1


def _record_phase(source, seconds: float, instruction: str, chunk_s: float = 10.0) -> np.ndarray:
    """Print `instruction`, wait for Enter in a terminal, then read `seconds` of EEG."""
    print(instruction)
    if sys.stdin.isatty():
        input("press Enter to start ")
    source.discard_pending()  # skip what streamed in while the person read and got ready
    parts, left = [], seconds
    while left > 1e-9:
        part = source.read(min(chunk_s, left))
        parts.append(part)
        left -= min(chunk_s, left)
        print(f"  {left:3.0f} s left" if left > 1e-9 else "  done")
        sys.stdout.flush()
    return np.concatenate(parts) if parts else np.empty(0)


def _calibrate_cmd(args, relaxed_src, focused_src) -> int:
    """Record both states, derive the calibration and save it to `args.out`."""
    relaxed = _record_phase(
        relaxed_src, args.seconds, f"1/2 relax: sit still, eyes open, breathe calmly for {args.seconds:g} s"
    )
    focused = _record_phase(
        focused_src,
        args.seconds,
        f"2/2 focus: count back from 1000 in sevens (993, 986, ...) in your head for {args.seconds:g} s",
    )
    try:
        cal = calibrate(relaxed, focused, args.fs, window_s=args.window, mains_hz=args.mains)
    except ValueError as e:  # includes FlatSignalError
        print(f"ekagra: calibration failed: {e}", file=sys.stderr)
        return 1
    try:
        save_calibration(cal, args.out)
    except OSError as e:
        print(f"ekagra: cannot write calibration file {args.out!r}: {e.strerror or e}", file=sys.stderr)
        return 1
    print(
        f"saved {args.out}: engagement midpoint {cal.engagement_midpoint:.4g}, "
        f"relax midpoint {cal.relax_midpoint:.4g}\n"
        f"use it with: ekagra live ... --calibration {args.out}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ekagra", description="Ekagra neurofeedback CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("demo", help="run on simulated EEG")
    d.add_argument("--state", default="focused", choices=["neutral", "focused", "relaxed"])
    d.add_argument("--count", type=_positive_int, default=5)

    live = sub.add_parser("live", help="read from the headset over USB serial or Wi-Fi")
    live.add_argument(
        "--count", type=_positive_int, default=None, help="stop after N windows (default: run until Ctrl+C)"
    )
    cal = sub.add_parser("calibrate", help="record one person relaxed and focused, save their midpoints")
    cal.add_argument("--out", metavar="FILE", required=True, help="where to save the calibration (JSON)")
    cal.add_argument(
        "--seconds", type=_finite_float, default=60.0, help="seconds to record each state (default 60)"
    )

    for sp in (live, cal):
        how = sp.add_mutually_exclusive_group(required=True)
        how.add_argument("--port", help="serial port of firmware/ekagra_usb, e.g. COM3 or /dev/ttyUSB0")
        how.add_argument(
            "--ws",
            nargs="?",
            const=DEFAULT_WS_URL,
            metavar="URL",
            help=f"WebSocket of firmware/ekagra_wifi (default {DEFAULT_WS_URL}); join its Wi-Fi first",
        )
        if sp is cal:
            how.add_argument("--simulate", action="store_true", help="use simulated EEG (no headset)")
        sp.add_argument("--baud", type=_positive_int, default=115200, help="serial baud rate (--port only)")
        sp.add_argument(
            "--max-silence",
            type=_finite_float,
            default=5.0,
            metavar="SECONDS",
            help="give up if no samples arrive for this long (0 = wait forever)",
        )

    for sp in (d, live, cal):
        sp.add_argument(
            "--fs", type=_finite_float, default=250.0, help=f"sampling rate in Hz (min {MIN_FS_HZ:g})"
        )
        sp.add_argument(
            "--window", type=_finite_float, default=2.0, help=f"seconds per score (min {MIN_WINDOW_S:g})"
        )
        sp.add_argument(
            "--mains", type=_finite_float, default=50.0, help="mains hum to notch, 50 or 60 (0 = off)"
        )

    for sp in (d, live):
        sp.add_argument("--csv", metavar="FILE", default=None, help="also save one row per window to FILE")
        sp.add_argument(
            "--calibration",
            metavar="FILE",
            default=None,
            help="score with personal midpoints from FILE (written by ekagra.save_calibration)",
        )

    sm = sub.add_parser("summary", help="summarise a session CSV saved with --csv")
    sm.add_argument("file", metavar="FILE", help="CSV written by `ekagra demo/live --csv FILE`")
    sm.add_argument(
        "--threshold",
        type=_finite_float,
        default=50.0,
        help="count windows scoring at least this (default 50)",
    )

    args = p.parse_args(argv)
    if args.cmd == "summary":
        try:
            print(format_summary(summarize_csv(args.file, threshold=args.threshold)))
        except OSError as e:
            print(f"ekagra: cannot read CSV file {args.file!r}: {e.strerror or e}", file=sys.stderr)
            return 1
        except ValueError as e:
            print(f"ekagra: {e}", file=sys.stderr)
            return 1
        return 0
    if args.fs < MIN_FS_HZ:
        p.error(
            f"--fs must be at least {MIN_FS_HZ:g} Hz to resolve the beta band used for focus, got {args.fs:g}"
        )
    if args.mains < 0:
        p.error(f"--mains must be 0 (no notch) or positive, got {args.mains:g}")
    if args.window < MIN_WINDOW_S:
        p.error(f"--window must be at least {MIN_WINDOW_S:g} s to resolve the EEG bands, got {args.window:g}")
    if args.cmd != "demo" and args.max_silence < 0:
        p.error(f"--max-silence must be 0 (wait forever) or positive, got {args.max_silence:g}")
    if args.cmd == "calibrate":
        if args.seconds < args.window:
            p.error(f"--seconds must be at least one --window ({args.window:g} s), got {args.seconds:g}")
        folder = os.path.dirname(os.path.abspath(args.out))
        if not os.path.isdir(folder):  # fail now, not after two minutes of recording
            print(
                f"ekagra: cannot write calibration file {args.out!r}: no folder {folder!r}", file=sys.stderr
            )
            return 1
        if args.simulate:
            try:
                return _calibrate_cmd(
                    args, SimulatedEEG(args.fs, "relaxed", seed=1), SimulatedEEG(args.fs, "focused", seed=2)
                )
            except KeyboardInterrupt:
                print("ekagra: calibration cancelled, nothing saved", file=sys.stderr)
                return 1
    calibration = None
    if getattr(args, "calibration", None) is not None:
        try:
            calibration = load_calibration(args.calibration)
        except OSError as e:
            print(
                f"ekagra: cannot read calibration file {args.calibration!r}: {e.strerror or e}",
                file=sys.stderr,
            )
            return 1
        except ValueError as e:
            print(f"ekagra: {e}", file=sys.stderr)
            return 1
    if args.cmd == "demo":
        src = SimulatedEEG(args.fs, args.state, seed=42)
    elif args.ws is not None:
        try:
            src = EkagraWebSocket(args.ws, args.fs, max_silence_s=args.max_silence or None)
        except ValueError as e:
            p.error(f"--ws: {e}")
        except (ImportError, ConnectionError) as e:
            print(f"ekagra: {e}", file=sys.stderr)
            return 1
    else:
        try:
            src = SerialSource(args.port, args.baud, args.fs, max_silence_s=args.max_silence or None)
        except ImportError as e:
            print(f"ekagra: {e}", file=sys.stderr)
            return 1
        except OSError as e:  # serial.SerialException is an OSError
            print(
                f"ekagra: cannot open serial port {args.port!r}: {e}\n"
                "check the port name (e.g. COM3 on Windows, /dev/ttyUSB0 or /dev/ttyACM0 on Linux, "
                "/dev/cu.usbserial-* on macOS), that the headset is plugged in and that no other "
                "program (such as the Arduino serial monitor) has the port open",
                file=sys.stderr,
            )
            return 1
    if args.cmd == "calibrate":
        try:
            return _calibrate_cmd(args, src, src)
        except KeyboardInterrupt:
            print("ekagra: calibration cancelled, nothing saved", file=sys.stderr)
            return 1
        except (TimeoutError, ConnectionError) as e:
            print(f"ekagra: {e}", file=sys.stderr)
            return 1
        finally:
            src.close()
    # Opened only once the source is ready, so a bad port leaves no empty CSV behind.
    try:
        csv_file = open(args.csv, "w", newline="", encoding="utf-8") if args.csv else None
    except OSError as e:  # missing folder, no permission, path is a directory, ...
        print(
            f"ekagra: cannot write CSV file {args.csv!r}: {e.strerror or e}\n"
            "check that the folder exists and you can write to it",
            file=sys.stderr,
        )
        if args.cmd == "live":
            src.close()  # release the port so the next run (or the Arduino IDE) can open it
        return 1
    try:
        if args.cmd == "demo":
            try:
                _run(src, args.fs, args.window, args.count, args.mains, csv_file, calibration)
            except KeyboardInterrupt:  # stop quietly, like `live`; the CSV keeps every finished row
                time.sleep(0)
        else:
            try:
                _run(src, args.fs, args.window, args.count, args.mains, csv_file, calibration)
            except KeyboardInterrupt:
                time.sleep(0)
            except (TimeoutError, ConnectionError) as e:
                print(f"ekagra: {e}", file=sys.stderr)
                return 1
            finally:
                lost = getattr(src, "packets_lost", 0)
                if lost:
                    print(
                        f"ekagra: warning: {lost} Wi-Fi packet(s) lost; scores near the gaps "
                        "may be off (move closer to the headset or close the phone app)",
                        file=sys.stderr,
                    )
                src.close()
    finally:
        if csv_file is not None:
            csv_file.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
