# Hardware

![Ekagra v3 front](../docs/images/v3-02-front.png)

| Folder | Contents |
|---|---|
| [`stl/`](stl) | 11 printable parts, print orientation, no supports. Print notes in [`stl/README.md`](stl/README.md) |
| [`cad/`](cad) | `build_v3.py` (parametric model, writes every STL), `render_turntable.py` (360° video), editable `.blend` |
| [`viewer/`](viewer) | Interactive 3D page of the headset (`index.html` + `ekagra_v3.json`) |

## Bill of materials

| Qty | Part | Notes |
|---|---|---|
| 1 | ESP32-S3-DevKitC-1 (WROOM, two USB-C) | bare board, no headers, 62.7 × 25.4 mm |
| 1 | BioAmp EXG Pill (Upside Down Labs) | 25.4 × 10 mm, powered from 3V3 |
| 1 | Portronics 10,000 mAh slim power bank | 140 × 68 × 16 mm, ports on one short end |
| 1 | USB-A → right-angle USB-C cable, ~15 cm | must be right-angle, the plug sits inside the closed box |
| 1 | 3-lead snap electrode cable | to IN+, IN−, REF |
| 3+ | Ag/AgCl snap gel electrodes | fresh pads for each person, plus alcohol wipes |
| 6 | Ø2 mm steel pins (or M2 × 16 screws) | arm adjust and joints |
| 1 | VHB tape strip | ESP box onto the sleeve |
| – | foam tape, 26–28 AWG silicone wire, heat-shrink | |
| ~150 g | PETG (PLA is fine indoors) | red / yellow / white for the snap caps |

## Changing the design

All dimensions are constants at the top of each section in `cad/build_v3.py`. Edit and run:

```bash
blender -b --python hardware/cad/build_v3.py
```

It rewrites `stl/`, checks every part is a single closed solid (`RESULT` lines), renders previews
into `hardware/renders/` (git-ignored) and saves the `.blend`.

`render_turntable.py` makes the 360° video into `hardware/renders/`.

## 3D viewer

The viewer loads `ekagra_v3.json`, so it needs a local web server:

```bash
cd hardware/viewer && python -m http.server 8000
# open http://localhost:8000
```

## Print status

Print `esp_box.stl` first and check that your ESP32-S3 board and right-angle USB-C plug fit
(8–9 mm of room at the USB end). If you print the set, please share results with the
**Hardware test report** issue template.
