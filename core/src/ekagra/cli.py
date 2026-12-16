"""Command line interface: `ekagra demo` or `ekagra live --port COM3`.

Both commands accept `--csv FILE` to save one row per window (scores and band
powers) for later analysis in a spreadsheet or pandas.

A flat window (electrode off, amplifier unpowered) is reported as "no signal"
instead of a fake 0/0 score; its CSV row keeps the time but leaves the scores blank.

If `live` cannot open the serial port (wrong name, unplugged, port busy) or
pyserial is missing, it prints a short hint and exits with status 1 instead of
a traceback. The same goes for a `--csv` path that cannot be written (missing
folder, no permission); `live` then closes the serial port before exiting.
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from typing import TextIO

from ekagra.bands import BANDS
from ekagra.metrics import MIN_FS_HZ, MIN_WINDOW_S, FlatSignalError, FocusScore, focus_score
from ekagra.sources import SerialSource, SimulatedEEG

CSV_FIELDS = ["window", "t_start_s", "focus", "relax", "engagement_index", *BANDS]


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
) -> None:
    writer = None
    if csv_file is not None:
        writer = csv.DictWriter(csv_file, fieldnames=CSV_FIELDS)
        writer.writeheader()
    i = 0
    while count is None or i < count:
        x = source.read(window)
        try:
            s = focus_score(x, fs, mains_hz=mains)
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


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ekagra", description="Ekagra neurofeedback CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("demo", help="run on simulated EEG")
    d.add_argument("--state", default="focused", choices=["neutral", "focused", "relaxed"])
    d.add_argument("--count", type=int, default=5)

    live = sub.add_parser("live", help="read from the ESP32 over serial")
    live.add_argument("--port", required=True)
    live.add_argument("--baud", type=int, default=115200)
    live.add_argument("--count", type=int, default=None)
    live.add_argument(
        "--max-silence",
        type=float,
        default=5.0,
        metavar="SECONDS",
        help="give up if no samples arrive for this long (0 = wait forever)",
    )

    for sp in (d, live):
        sp.add_argument("--fs", type=float, default=250.0, help=f"sampling rate in Hz (min {MIN_FS_HZ:g})")
        sp.add_argument("--window", type=float, default=2.0, help=f"seconds per score (min {MIN_WINDOW_S:g})")
        sp.add_argument("--mains", type=float, default=50.0, help="mains hum to notch, 50 or 60 (0 = off)")
        sp.add_argument("--csv", metavar="FILE", default=None, help="also save one row per window to FILE")

    args = p.parse_args(argv)
    if args.fs < MIN_FS_HZ:
        p.error(
            f"--fs must be at least {MIN_FS_HZ:g} Hz to resolve the beta band used for focus, got {args.fs:g}"
        )
    if args.mains < 0:
        p.error(f"--mains must be 0 (no notch) or positive, got {args.mains:g}")
    if args.window < MIN_WINDOW_S:
        p.error(f"--window must be at least {MIN_WINDOW_S:g} s to resolve the EEG bands, got {args.window:g}")
    if args.cmd == "demo":
        src = SimulatedEEG(args.fs, args.state, seed=42)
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
            _run(src, args.fs, args.window, args.count, args.mains, csv_file)
        else:
            try:
                _run(src, args.fs, args.window, args.count, args.mains, csv_file)
            except KeyboardInterrupt:
                time.sleep(0)
            except TimeoutError as e:
                print(f"ekagra: {e}", file=sys.stderr)
                return 1
            finally:
                src.close()
    finally:
        if csv_file is not None:
            csv_file.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
