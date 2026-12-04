---
title: Detect eye blinks and drop affected windows
labels: good first issue,core,enhancement
---
Eye blinks cause large low-frequency spikes on forehead electrodes and distort the focus score.

**Task**
- Add `detect_blinks(x, fs, threshold_uv=100)` in `core/src/neurobooster/artifacts.py` returning sample indices of blinks
- In `focus_score`, add an option to return `None` (or flag) when a window contains a blink
- Add tests using a synthetic spike

**Good to know:** NumPy only, no new dependencies.
