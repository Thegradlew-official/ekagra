---
title: Add `neurobooster record` to save raw EEG to CSV
labels: good first issue,core,enhancement
---
Contributors need recordings to share and test against.

**Task**
- New CLI subcommand `record --port COM3 --seconds 60 --out session.csv`
- Also works with `--simulate focused` for testing
- Columns: `t_seconds,uv`
- Test it with the simulator
