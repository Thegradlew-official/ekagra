---
title: Per-user baseline calibration for focus score
labels: core,ai,enhancement
---
Everyone's EEG is different. Fixed midpoints in `metrics.py` give biased scores.

**Task**
- `Calibrator` class: record 60 s eyes-open relaxed, 60 s mental arithmetic
- Derive personal midpoints for the engagement index and alpha/beta ratio
- Use them in `focus_score(..., calibration=cal)`
- Unit tests with `SimulatedEEG`
