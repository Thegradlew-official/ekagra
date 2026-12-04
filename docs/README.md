# Docs

| File | What |
|---|---|
| [`handbook/OpenHalo_Handbook.pdf`](handbook/OpenHalo_Handbook.pdf) | Full 16-page handbook: overview, parts, wiring, printing, assembly, firmware, app, scoring, troubleshooting, safety, code |
| [`architecture.md`](architecture.md) | How the pieces fit together |
| [`images/`](images) | Renders, prototype photo, example report card |
| [`handbook/make_handbook.py`](handbook/make_handbook.py) | Rebuilds the PDF (reportlab + Pillow). Expects `segoeui.ttf`, `segoeuib.ttf`, `seguisb.ttf` and `consola.ttf`; set `NB_FONT_DIR` to a folder with those names (any similar fonts work) |

## Folder names in the handbook

The handbook was written for the original handover folder. In this repo the files live here:

| Handbook path | Repo path |
|---|---|
| `Code/firmware/halo_wifi/` | `firmware/halo_wifi/` |
| `Code/firmware/halo_usb/`, `halo_test/` | `firmware/halo_usb/`, `firmware/halo_test/` |
| `Code/firmware/halo_wifi_previous/` | `firmware/legacy/halo_wifi_previous/` |
| `Code/firmware/halo_app.html` | `app/halo_app.html` |
| `Code/firmware/halo_dashboard.html` | `app/usb_dashboard.html` |
| `STL/` | `hardware/stl/` |
| `Code/blender/` | `hardware/cad/` |
| `Code/3d_viewer/` | `hardware/viewer/` |
| `Images/` | `docs/images/` |

Since the handbook was written, the Wi-Fi name gained a per-headset suffix:
**OpenHalo-XXXX** (see [firmware/README.md](../firmware/README.md)).
