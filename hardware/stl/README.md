# Neurobooster Halo v3: printable parts

There are 11 files to print, and none of them need supports.

| File | Qty | Size (mm) | Print |
|---|---|---|---|
| `visor.stl` | 1 | 167 × 102 × 20 | Standing on its bottom edge, as it is in the file. |
| `arm_L.stl`, `arm_R.stl` | 1 each | 70 × 76 × 14 | Head side down. Groove 3.6 × 3.6. |
| `yoke_L.stl`, `yoke_R.stl` | 1 each | 27 × 56 × 10 | Flat. Side hub → sleeve lug. Groove 3 × 4.2. |
| `sleeve.stl` | 1 | 145 tall × 73 × 31 | Standing upright on its closed end, as it is in the file. |
| `esp_box.stl` | 1 | 93 × 38 × 20 | Flat underside down. |
| `esp_lid.stl` | 1 | 93 × 38 × 4 | Outer face down. |
| `crown_arc.stl` | 1 | 160 × 48 × 4.5 | Flat. Optional. |
| `hub_cap.stl` | 2 | Ø13.7 × 2.9 | Flat. |
| `snap_cap.stl` | 3 | Ø14 × 8 | Flat. Red / yellow / white. |

Settings: PETG, 0.2 mm layers, 3 walls, 20–25 % infill.

## Front

- **One piece.** The separate front hub is gone. The visor has a recessed hex badge in the middle.
- **Bigger wire groove** on the inside: 3.6 deep × 4.2 tall, so 2 wires fit.
- **Forehead lead:** it presses into an open slot at the bottom centre, from the inside. The metal snap tip never has to go through a hole.
- **Print fix:** the band now sits flat on the print bed. Before, it floated 2 mm up and would have needed supports.

## Back

- **Power bank sleeve:**
  - The Portronics 10,000 mAh (140 × 68 × 16 mm) slides in from the open end, ports facing out.
  - Two small bumps hold it in. A thumb hole in the closed end pushes it out.
  - Ribbed slots on both sides show the orange.
- **Capsule ESP box:** sticks to the middle of the sleeve with VHB double-sided tape. It's 15 mm deep inside (about 22 mm thick with the lid).
  - **USB-C is closed inside.** Use a cable with a **right-angle (L-shaped) USB-C plug**. Plug it into the ESP32 with the cable pointing down through the hole in the floor; there's about 8–9 mm of room for the plug head.
  - **Cable channel:** the cable runs through a channel in the underside (4.8 wide × 4 deep) and out at the USB end. Stick the box on over it. The cable stays fitted; you only plug and unplug its USB-A end at the power bank.
  - **ESP32-S3:** the bare DevKitC-1 (62.7 × 25.4 mm) lies along the box on two rails, USB-C end toward the right-hand rounded end.
  - **BioAmp Pill:** (25.4 × 10 mm) lies across the left-hand rounded end.
  - **Wiring:** solder everything inside (Pill VCC → 3V3, GND → GND, OUT → GPIO4).
  - **Leads:** lay the 3 electrode leads (IN+, IN−, REF) into the open slot at the left end, then snap the lid on.
- **Power:** USB-A (power bank) to right-angle USB-C (ESP32), about 15 cm.
- **Rear arms:** each one pushes into a sleeve lug from the head side and is held with a Ø2 pin.
- **Electrode leads:**
  - The two ear leads go straight from the box to the pads behind the ears.
  - The forehead lead runs over the top edge of the sleeve, then along the left rear arm, side arm and visor grooves to the slot.

Print `esp_box` first to check the board fit and that your right-angle USB-C plug fits in the 8–9 mm space at the USB end. All sizes are at the top of section 4 in [`../cad/build_v3.py`](../cad/build_v3.py). To rebuild:

```
blender -b --python hardware/cad/build_v3.py
```

On Windows: `"C:\Program Files\Blender Foundation\Blender 4.3\blender.exe" -b --python hardware\cad\build_v3.py`
