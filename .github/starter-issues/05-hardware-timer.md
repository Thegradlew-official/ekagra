---
title: ESP32: sample using a hardware timer
labels: good first issue,firmware
---
The current sketch polls `micros()`. A hardware timer gives steadier sample timing.

**Task**
- Use `timerBegin` / `timerAttachInterrupt` to sample at 256 Hz into a ring buffer
- Print from the buffer in `loop()`
- Keep the serial output format unchanged
