---
title: WebSocket server that streams focus/relax scores as JSON
labels: help wanted,core,app
---
The app needs live scores.

**Task**
- `neurobooster serve --port 8765 [--simulate focused | --serial COM3]`
- Every window, broadcast `{"t": ..., "focus": ..., "relax": ..., "bands": {...}}`
- Put the server dependency behind an optional extra: `pip install neurobooster[server]`
- Document the message format in `docs/protocol.md`
