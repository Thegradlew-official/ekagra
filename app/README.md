# Student app

[`ekagra_app.html`](ekagra_app.html) is the whole app: one page of HTML, CSS and JavaScript with no
dependencies. The ESP32 serves it from memory, so phones need no install and no internet.
It works in Chrome on Android, Safari on iPhone and on laptops.

## What students see

| Section | What it does |
|---|---|
| Home | Focus dial 0–100, state (Steady / Focused / Relaxed / Restless / Drowsy), level, calm score, blinks, signal quality |
| Focus test | Name, 1- or 2-minute length, 10 s countdown, then the game |
| Blink Glider | Blink or clench the jaw to flap through gates |
| Focus Flight | No blinking: the glider climbs as focus rises; stay in the Focus Zone |
| Report card | Focus, peak, time in the zone, longest streak, calm, blinks, signal quality, timeline and tips. Save as image or print |
| Past reports | Last 30 reports, stored only on that phone |
| Live data | Raw trace, 2-minute focus chart, band mix, signal checks, link stats |
| Demo mode | Simulated signal when no headset is found, for trying the app without hardware |

![Example report card](../docs/images/app-report-test.png)

## How the score is worked out

All analysis runs in the browser.

| Step | Method |
|---|---|
| Filtering | 1 Hz high-pass, 50 + 100 Hz notch, 45 Hz low-pass (RBJ biquads at 250 Hz) |
| Spectrum | every 250 ms: 256-point FFT, Hann window |
| Bands | delta 1–4, theta 4–8, alpha 8–13, beta 13–30, gamma 30–45 Hz |
| Focus index | log(β / (θ + α)) |
| Baseline | the student's own index during the countdown and the first ~20 s |
| Focus score | 50 + 20 × z against that baseline, smoothed. 50 = the student's normal level |
| Calm score | same method on relative alpha |
| Artifacts | windows with a blink/jaw event in the last 0.6 s, gamma > 35 %, flat or saturated signal are skipped |

The score is relative to each student and is meant for learning and motivation only.

## Developing

- Open `ekagra_app.html` directly in a browser and use **Demo mode** to work without a headset.
- After editing, run `python tools/embed_app.py` to copy it into the firmware.
- [`usb_dashboard.html`](usb_dashboard.html) is a separate bench tool: it reads `firmware/ekagra_usb`
  over Web Serial in Chrome or Edge.

Student names and reports are stored only in the phone's local storage. Nothing leaves the device.
