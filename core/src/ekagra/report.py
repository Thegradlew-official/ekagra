"""Summarise a session CSV written by `ekagra demo/live --csv FILE`.

`summarize_csv("session.csv")` returns a `SessionSummary` with the number of
windows, how many were flat ("no signal"), the session length and the mean,
lowest and highest focus and relax scores, plus the share of scored windows at
or above a threshold (default 50). `ekagra summary session.csv` prints it.
"""

from __future__ import annotations

import csv
import math
import os
from dataclasses import dataclass

REQUIRED_COLUMNS = ("window", "t_start_s", "focus", "relax")


@dataclass(frozen=True)
class SessionSummary:
    windows: int  # rows in the file, scored or not
    no_signal: int  # flat windows (blank scores)
    duration_s: float  # from the first window's start to the last window's end
    focus_mean: float  # NaN when no window was scored
    focus_min: float
    focus_max: float
    relax_mean: float
    relax_min: float
    relax_max: float
    threshold: float
    focus_above: float  # fraction of scored windows with focus >= threshold
    relax_above: float

    @property
    def scored(self) -> int:
        return self.windows - self.no_signal


def _stats(values: list[float]) -> tuple[float, float, float]:
    if not values:
        return math.nan, math.nan, math.nan
    return sum(values) / len(values), min(values), max(values)


def summarize_csv(path: str | os.PathLike, threshold: float = 50.0) -> SessionSummary:
    """Read a session CSV and summarise its scores.

    Raises `ValueError` when the file is empty, is missing the score columns or
    holds a value that is not a number. Blank focus/relax cells (flat windows)
    are counted as `no_signal`, not as zeros.
    """
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(
                f"{os.fspath(path)!r} is not an ekagra session CSV: missing column(s) {', '.join(missing)}"
            )
        rows = list(reader)
    if not rows:
        raise ValueError(f"{os.fspath(path)!r} has no windows")

    focus, relax, starts = [], [], []
    for line, row in enumerate(rows, start=2):  # line 1 is the header
        try:
            starts.append(float(row["t_start_s"]))
            if (row["focus"] or "").strip() and (row["relax"] or "").strip():
                focus.append(float(row["focus"]))
                relax.append(float(row["relax"]))
        except (TypeError, ValueError):
            raise ValueError(f"{os.fspath(path)!r} line {line}: not a number") from None

    # Window length = gap between window starts; a one-window file has no gap to measure.
    step = (starts[-1] - starts[0]) / (len(starts) - 1) if len(starts) > 1 else 0.0
    f_mean, f_min, f_max = _stats(focus)
    r_mean, r_min, r_max = _stats(relax)
    n = len(focus)
    return SessionSummary(
        windows=len(rows),
        no_signal=len(rows) - n,
        duration_s=starts[-1] - starts[0] + step,
        focus_mean=f_mean,
        focus_min=f_min,
        focus_max=f_max,
        relax_mean=r_mean,
        relax_min=r_min,
        relax_max=r_max,
        threshold=threshold,
        focus_above=sum(v >= threshold for v in focus) / n if n else math.nan,
        relax_above=sum(v >= threshold for v in relax) / n if n else math.nan,
    )


def format_summary(s: SessionSummary) -> str:
    """Human-readable lines for `ekagra summary`."""
    lines = [
        f"windows   {s.windows} ({s.scored} scored, {s.no_signal} no signal)",
        f"duration  {s.duration_s:.0f} s" if s.duration_s else "duration  one window",
    ]
    if not s.scored:
        lines.append("no scored windows: every window was flat, check the electrodes")
        return "\n".join(lines)
    for name, mean, lo, hi, above in (
        ("focus", s.focus_mean, s.focus_min, s.focus_max, s.focus_above),
        ("relax", s.relax_mean, s.relax_min, s.relax_max, s.relax_above),
    ):
        lines.append(
            f"{name}     mean {mean:5.1f}  min {lo:5.1f}  max {hi:5.1f}  "
            f"{above:4.0%} of windows >= {s.threshold:g}"
        )
    return "\n".join(lines)
