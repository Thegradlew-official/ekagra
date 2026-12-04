"""Command line interface: `neurobooster demo` or `neurobooster live --port COM3`."""

from __future__ import annotations

import argparse
import sys
import time

from neurobooster.metrics import focus_score
from neurobooster.sources import SerialSource, SimulatedEEG


def _bar(value: float, width: int = 30) -> str:
    filled = int(round(value / 100 * width))
    return "#" * filled + "-" * (width - filled)


def _run(source, fs: float, window: float, count: int | None, mains: float) -> None:
    i = 0
    while count is None or i < count:
        x = source.read(window)
        s = focus_score(x, fs, mains_hz=mains)
        print(f"focus {s.focus:5.1f} [{_bar(s.focus)}]  relax {s.relax:5.1f} [{_bar(s.relax)}]")
        sys.stdout.flush()
        i += 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="neurobooster", description="NeuroBooster neurofeedback CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("demo", help="run on simulated EEG")
    d.add_argument("--state", default="focused", choices=["neutral", "focused", "relaxed"])
    d.add_argument("--count", type=int, default=5)

    live = sub.add_parser("live", help="read from the ESP32 over serial")
    live.add_argument("--port", required=True)
    live.add_argument("--baud", type=int, default=115200)
    live.add_argument("--count", type=int, default=None)

    for sp in (d, live):
        sp.add_argument("--fs", type=float, default=250.0)
        sp.add_argument("--window", type=float, default=2.0)
        sp.add_argument("--mains", type=float, default=50.0, help="mains frequency, 50 or 60")

    args = p.parse_args(argv)
    if args.cmd == "demo":
        _run(SimulatedEEG(args.fs, args.state, seed=42), args.fs, args.window, args.count, args.mains)
    else:
        src = SerialSource(args.port, args.baud, args.fs)
        try:
            _run(src, args.fs, args.window, args.count, args.mains)
        except KeyboardInterrupt:
            time.sleep(0)
        finally:
            src.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
