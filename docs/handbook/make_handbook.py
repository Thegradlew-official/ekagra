# Builds Neurobooster_Halo_Handover.pdf  (python make_handbook.py)
import os, re, datetime
from PIL import Image as PILImage
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Image, Table, TableStyle,
                                PageBreak, KeepTogether, Preformatted, NextPageTemplate)

HERE = os.path.dirname(os.path.abspath(__file__))                                        # docs/handbook/
REPO = os.path.dirname(os.path.dirname(HERE))                                             # repo root
TMP = os.path.join(HERE, "_img"); os.makedirs(TMP, exist_ok=True)
OUT = os.path.join(HERE, "Neurobooster_Halo_Handover.pdf")

F = os.environ.get("NB_FONT_DIR", r"C:\Windows\Fonts")   # needs Segoe UI + Consolas
pdfmetrics.registerFont(TTFont("UI", os.path.join(F, "segoeui.ttf")))
pdfmetrics.registerFont(TTFont("UIB", os.path.join(F, "segoeuib.ttf")))
pdfmetrics.registerFont(TTFont("UISB", os.path.join(F, "seguisb.ttf")))
pdfmetrics.registerFont(TTFont("Mono", os.path.join(F, "consola.ttf")))
from reportlab.lib.fonts import addMapping
addMapping("UI", 0, 0, "UI"); addMapping("UI", 1, 0, "UIB"); addMapping("UI", 0, 1, "UI"); addMapping("UI", 1, 1, "UIB")

INK = colors.HexColor("#14192b"); DIM = colors.HexColor("#5b6478"); CYAN = colors.HexColor("#0b8fc4")
VIOLET = colors.HexColor("#6b4fd8"); LINE = colors.HexColor("#d9dee8"); SOFT = colors.HexColor("#f3f6fb"); WARN = colors.HexColor("#b26a00")

ss = {}
ss["body"] = ParagraphStyle("body", fontName="UI", fontSize=10, leading=14.5, textColor=INK, spaceAfter=5)
ss["small"] = ParagraphStyle("small", parent=ss["body"], fontSize=8.5, leading=12, textColor=DIM)
ss["h1"] = ParagraphStyle("h1", fontName="UIB", fontSize=20, leading=25, textColor=INK, spaceBefore=4, spaceAfter=8)
ss["h2"] = ParagraphStyle("h2", fontName="UIB", fontSize=13, leading=17, textColor=CYAN, spaceBefore=10, spaceAfter=5)
ss["h3"] = ParagraphStyle("h3", fontName="UISB", fontSize=10.5, leading=14, textColor=INK, spaceBefore=6, spaceAfter=3)
ss["eyebrow"] = ParagraphStyle("eb", fontName="UISB", fontSize=8.5, leading=11, textColor=VIOLET, spaceAfter=2)
ss["bullet"] = ParagraphStyle("bl", parent=ss["body"], leftIndent=12, bulletIndent=2, spaceAfter=2.5)
ss["cell"] = ParagraphStyle("cell", fontName="UI", fontSize=8.8, leading=11.8, textColor=INK)
ss["cellb"] = ParagraphStyle("cellb", parent=ss["cell"], fontName="UIB")
ss["code"] = ParagraphStyle("code", fontName="Mono", fontSize=7.2, leading=9.2, textColor=INK)
ss["caption"] = ParagraphStyle("cap", parent=ss["small"], alignment=TA_CENTER, spaceBefore=3, spaceAfter=8)
ss["callout"] = ParagraphStyle("co", parent=ss["body"], textColor=WARN)

def P(t, s="body"): return Paragraph(t, ss[s])
def B(items): return [Paragraph(t, ss["bullet"], bulletText="•") for t in items]
def N(items): return [Paragraph(t, ss["bullet"], bulletText=f"{i+1}.") for i, t in enumerate(items)]

def img(path, width, caption=None, maxh=None):
    if not os.path.exists(path): return [P(f"(image missing: {os.path.basename(path)})", "small")]
    im = PILImage.open(path).convert("RGB")
    if im.width > 1600: im = im.resize((1600, int(im.height * 1600 / im.width)), PILImage.LANCZOS)
    out = os.path.join(TMP, os.path.splitext(os.path.basename(path))[0] + ".jpg"); im.save(out, "JPEG", quality=84)
    h = width * im.height / im.width
    if maxh and h > maxh: width, h = maxh * im.width / im.height, maxh
    r = [Image(out, width=width, height=h)]
    if caption: r.append(P(caption, "caption"))
    return r

def table(rows, widths, header=True):
    data = [[Paragraph(str(c), ss["cellb"] if (header and i == 0) else ss["cell"]) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
          ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5)]
    if header: st.append(("BACKGROUND", (0, 0), (-1, 0), SOFT))
    t.setStyle(TableStyle(st)); return t

def code(text, maxlines=None):
    lines = text.replace("\t", "    ").splitlines()
    if maxlines: lines = lines[:maxlines]
    out = []
    for i in range(0, len(lines), 60):
        out.append(Preformatted("\n".join(l[:118] for l in lines[i:i + 60]), ss["code"]))
    return out

def box(flow):
    t = Table([[flow]], colWidths=[170 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SOFT), ("BOX", (0, 0), (-1, -1), 0.5, LINE),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return t

# ---------------------------------------------------------------- page decoration
TODAY = datetime.date.today().strftime("%d %B %Y")
def deco(c, doc):
    c.saveState()
    c.setFont("UISB", 8); c.setFillColor(DIM)
    c.drawString(20 * mm, 287 * mm, "NEUROBOOSTER HALO · PROJECT HANDOVER")
    c.drawRightString(190 * mm, 287 * mm, TODAY)
    c.setStrokeColor(LINE); c.line(20 * mm, 285 * mm, 190 * mm, 285 * mm)
    c.drawString(20 * mm, 10 * mm, "Learning game and prototype. Not a medical device.")
    c.drawRightString(190 * mm, 10 * mm, f"Page {doc.page}")
    c.restoreState()
def cover(c, doc):
    c.saveState()
    c.setFillColor(colors.HexColor("#0a0e1a")); c.rect(0, 0, 210 * mm, 297 * mm, fill=1, stroke=0)
    c.restoreState()

doc = BaseDocTemplate(OUT, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=16 * mm,
                      title="Neurobooster Halo – Project Handover", author="Neurobooster")
fr = Frame(20 * mm, 16 * mm, 170 * mm, 266 * mm, id="f")
frc = Frame(18 * mm, 18 * mm, 174 * mm, 262 * mm, id="c")
doc.addPageTemplates([PageTemplate("cover", [frc], onPage=cover), PageTemplate("body", [fr], onPage=deco)])

W = 170 * mm
I = lambda n: os.path.join(REPO, "docs", "images", n)
STLP = lambda n: os.path.join(REPO, "hardware", "renders", n)
s = []

# ---------------------------------------------------------------- cover
cw = ParagraphStyle("cw", fontName="UIB", fontSize=40, leading=44, textColor=colors.white)
cs = ParagraphStyle("cs", fontName="UI", fontSize=13, leading=19, textColor=colors.HexColor("#b8c2dd"))
ce = ParagraphStyle("ce", fontName="UISB", fontSize=10, leading=13, textColor=colors.HexColor("#39d0ff"))
s += [Spacer(1, 18 * mm), Paragraph("PROJECT HANDOVER · VERSION 3", ce), Spacer(1, 4),
      Paragraph('NEURO<font color="#39d0ff">BOOSTER</font> HALO', cw), Spacer(1, 6),
      Paragraph("A 3D-printed wireless EEG headset and focus-training app for school students. "
                "This handbook covers everything needed to build, program, run and change it.", cs), Spacer(1, 10 * mm)]
s += img(I("v3-01-back.png"), 174 * mm)
s += [Spacer(1, 8 * mm), Paragraph(f"Prepared {TODAY}", cs),
      Paragraph("Contents: overview · parts list · wiring · 3D-printed parts · assembly · firmware · student app · "
                "how the focus score works · troubleshooting · safety · file index · code listings", ParagraphStyle("cl", parent=cs, fontSize=10, leading=15)),
      NextPageTemplate("body"), PageBreak()]

# ---------------------------------------------------------------- 1 overview
s += [P("1 · OVERVIEW", "eyebrow"), P("What Neurobooster Halo is", "h1"),
      P("Neurobooster is a project to help school students understand and train their attention through short, game-based "
        "brain exercises. The <b>Halo</b> is the hardware: a lightweight 3D-printed headset that reads one channel of EEG "
        "(brain-wave) signal from three stick-on gel pads and streams it wirelessly to a phone or laptop."),
      P("On the phone, the student plays a focus game for one minute. The app compares their brain signal with their own "
        "relaxed baseline, shows a live focus score, and at the end gives them a report card they can save, print and take home."),
      P("How it works", "h2")]
s.append(table([
    ["Stage", "What happens", "Where"],
    ["1. Sense", "3 gel pads: forehead (IN+), behind the right ear (IN−), behind the left ear (REF). The BioAmp EXG Pill amplifies the tiny EEG voltage.", "Head → Pill"],
    ["2. Digitise", "ESP32-S3 reads the Pill output 250 times a second on GPIO4 (12-bit ADC, 4× averaged).", "ESP box"],
    ["3. Stream", "ESP32-S3 makes its own Wi-Fi network (Neurobooster-Halo). It serves the app at http://192.168.4.1 and streams samples over a WebSocket (port 81).", "Wi-Fi"],
    ["4. Analyse", "The phone filters the signal, measures brain-wave bands (FFT), detects blinks and jaw clenches, and computes focus and calm scores.", "Phone browser"],
    ["5. Play & report", "Blink Glider or Focus Flight game, 1- or 2-minute focus test, report card image with tips.", "Phone browser"],
], [26 * mm, 112 * mm, 32 * mm]))
s += [Spacer(1, 6), P("Key facts", "h2")]
s.append(table([
    ["Item", "Value"],
    ["Electrodes", "3 snap-type Ag/AgCl gel pads, placed by hand on coiled/loose leads (fits every head size)"],
    ["Signal chain", "BioAmp EXG Pill (Upside Down Labs) → ESP32-S3-DevKitC-1 ADC1 (GPIO4)"],
    ["Sampling", "250 samples/s, streamed in packets of ~10 samples every 40 ms"],
    ["Power", "Portronics 10,000 mAh slim power bank (140 × 68 × 16 mm) via USB-A → right-angle USB-C cable"],
    ["Wireless", "ESP32 Wi-Fi access point: SSID Neurobooster-Halo, password halo1234, app at http://192.168.4.1"],
    ["App", "Single web page served by the ESP32 (no internet, no install). Works in Chrome on Android, Safari on iPhone, and laptops"],
    ["Printed parts", "11 STL files, PETG, no supports, all verified as single closed solids"],
    ["Status", "Parts printed and working; firmware and app tested (app also tested end-to-end in demo mode)"],
], [40 * mm, 130 * mm]))
s += [Spacer(1, 8)]

# ---------------------------------------------------------------- 2 BOM
s += [P("2 · PARTS LIST", "eyebrow"), P("Bill of materials", "h1")]
s.append(table([
    ["Qty", "Part", "Notes"],
    ["1", "ESP32-S3-DevKitC-1 (WROOM, two USB-C ports)", "Bare board, no pin headers needed. 62.7 × 25.4 mm. Wires soldered directly."],
    ["1", "BioAmp EXG Pill (Upside Down Labs)", "25.4 × 10 mm. Power from 3V3 (not 5 V)."],
    ["1", "Portronics 10,000 mAh slim power bank", "140 × 68 × 16 mm, ports on one short end."],
    ["1", "USB-A → right-angle (L-shaped) USB-C cable, ~15 cm", "Must be right-angle: the USB-C plug sits inside the closed ESP box."],
    ["1", "3-lead snap electrode cable (red / yellow / white or similar)", "Connects to the Pill's IN+, IN−, REF."],
    ["3+", "Snap gel electrodes (Ag/AgCl, disposable)", "Fresh pads for each student. Alcohol wipes for skin prep."],
    ["6", "Ø2 mm steel pins (or M2 × 16 screws)", "2 × visor-arm size adjust, 2 × rear arm to side hub, 2 × rear arm to sleeve lug."],
    ["1", "VHB double-sided tape strip", "Sticks the ESP box to the power-bank sleeve."],
    ["1", "Soft foam tape", "Comfort on the head side of the sleeve and visor."],
    ["–", "Thin silicone wire (26–28 AWG), heat-shrink, solder", "Pill ↔ ESP32 wiring inside the box."],
    ["~150 g", "PETG filament (PLA works for indoor use)", "Optional: red / yellow / white for the snap caps."],
], [14 * mm, 62 * mm, 94 * mm]))
s += [Spacer(1, 6), P("Tools: 3D printer (≥ 180 × 180 mm bed, 150 mm height for the sleeve), soldering iron, side cutters, "
                      "laptop with Arduino IDE 2 and the ESP32 board package (3.x).", "small")]

# ---------------------------------------------------------------- 3 wiring
s += [P("3 · WIRING", "eyebrow"), P("Electronics wiring", "h1")]
s.append(table([
    ["From", "To", "Wire"],
    ["BioAmp Pill VCC", "ESP32-S3 3V3", "Red. Use 3.3 V so the output stays inside the ADC range."],
    ["BioAmp Pill GND", "ESP32-S3 GND", "Black."],
    ["BioAmp Pill OUT", "ESP32-S3 GPIO4", "Signal. GPIO4 is on ADC1, which still works with Wi-Fi on."],
    ["Pill IN+", "Forehead gel pad (centre, ~2 cm above the eyebrows)", "Red snap cap."],
    ["Pill IN−", "Right mastoid pad (bone behind the right ear)", "Yellow snap cap."],
    ["Pill REF", "Left mastoid pad (bone behind the left ear)", "White snap cap."],
    ["Power bank USB-A", "ESP32-S3 USB-C (inside the box)", "Right-angle cable through the floor hole and underside channel."],
    ["Optional: 18650+ via 100 k / 100 k divider", "GPIO5", "Battery sense, used by the early test firmware only."],
], [46 * mm, 62 * mm, 62 * mm]))
s += [Spacer(1, 6)]
s.append(KeepTogether([P("Board settings in Arduino IDE", "h2"), table([
    ["Setting", "Value"],
    ["Board", "ESP32S3 Dev Module (not ESP32-S3-USB-OTG)"],
    ["Port", "The COM port that appears when the cable is in the port marked COM/UART"],
    ["USB CDC On Boot", "Disabled when using the COM/UART port; Enabled when using the USB/OTG port"],
    ["Upload Mode", "UART0 / Hardware CDC"],
    ["Flash size / PSRAM", "Match the module (N8 = 8 MB, N16 = 16 MB). PSRAM not needed"],
    ["If upload hangs", "Hold BOOT, tap RST, release BOOT, then upload. Close the Serial Monitor first"],
], [46 * mm, 124 * mm])]))
s += [Spacer(1, 6), box(P("<b>Safety:</b> when the pads are on a person, the headset must run only from the power bank. "
                          "Never connect the ESP32 to a mains-powered computer (or a charging laptop) while pads are on someone. "
                          "Remove the pads before plugging in to upload code.", "callout"))]

# ---------------------------------------------------------------- 4 printed parts
s += [P("4 · 3D-PRINTED PARTS", "eyebrow"), P("Printed parts (v3)", "h1"),
      P("All parts are in <b>STL/</b> (handover folder) and were generated by <b>Code/blender/build_v3.py</b> in Blender 4.3. "
        "Every file is a single closed (manifold) solid, already turned to its print orientation, and prints without supports.")]
s.append(table([
    ["File", "Qty", "Size (mm)", "Print orientation / notes"],
    ["visor.stl", "1", "167 × 102 × 20", "Standing on its bottom edge. One piece with recessed hex badge, light-line channel, inner wire groove 3.6 × 4.2 mm, press-in forehead lead slot at bottom centre."],
    ["arm_L.stl, arm_R.stl", "1 + 1", "70 × 76 × 14", "Head side down. Side hub with cap seat. Tongue with 6 size-adjust holes (5 mm pitch). Groove 3.6 × 3.6 mm."],
    ["yoke_L.stl, yoke_R.stl", "1 + 1", "27 × 56 × 10", "Flat. Rear arm from side hub to sleeve lug. Groove 3 × 4.2 mm."],
    ["sleeve.stl", "1", "145 tall × 73 × 31", "Standing upright on its closed end. Holds the power bank; ribbed windows; thumb hole; two lugs for the rear arms."],
    ["esp_box.stl", "1", "93 × 38 × 20", "Flat underside down. Capsule box for ESP32-S3 + Pill; closed USB end with room for a right-angle plug; floor hole + underside cable channel (4.8 × 4 mm); open lead slot at the other end."],
    ["esp_lid.stl", "1", "93 × 38 × 4", "Outer face down. Snap lid with light slit over the RGB LED."],
    ["crown_arc.stl", "1", "160 × 48 × 4.5", "Flat. Optional strap over the top of the head."],
    ["hub_cap.stl", "2", "Ø13.7 × 2.9", "Flat. Covers for the side-hub cavities."],
    ["snap_cap.stl", "3", "Ø14 × 8", "Flat. Red / yellow / white covers for the electrode snaps."],
], [36 * mm, 12 * mm, 26 * mm, 96 * mm]))
s += [Spacer(1, 6), P("Print settings: PETG, 0.2 mm layers, 3 walls, 20–25 % infill (gyroid), ~235 °C nozzle / 80 °C bed. "
                      "Total ≈ 150 g of filament.", "small")]
s += img(STLP("preview_4_print_parts.png"), W, "All printed parts in print orientation (Blender render).", maxh=72 * mm)
s += [KeepTogether([P("Changing sizes", "h2"),
      P("All dimensions are numbers at the top of each section in <b>build_v3.py</b> (for example <font name='Mono'>BANK</font>, "
        "<font name='Mono'>CAP_R, CAP_S, IH, BFLOOR</font> for the ESP box, <font name='Mono'>SLOT</font> for socket clearance). "
        "Edit and run:"),
      Preformatted('"C:\\Program Files\\Blender Foundation\\Blender 4.3\\blender.exe" -b --python Code\\blender\\build_v3.py', ss["code"]),
      P("This rewrites every STL, checks each one for split or broken geometry (printed as RESULT lines), renders previews and "
        "saves an editable .blend file.", "small")])]

# ---------------------------------------------------------------- 5 assembly
s += [P("5 · ASSEMBLY", "eyebrow"), P("Putting it together", "h1")]
s += N([
    "<b>ESP box.</b> Solder the Pill to the ESP32-S3 (VCC→3V3, GND→GND, OUT→GPIO4). Lay the ESP32 on the two rails, USB-C end toward the closed rounded end; the Pill lies across the other rounded end.",
    "<b>Power cable.</b> Plug the right-angle USB-C into the ESP32 with the cable pointing down through the floor hole, then press the cable into the underside channel so it leaves at the USB end.",
    "<b>Leads.</b> Lay the 3 electrode leads (IN+, IN−, REF) into the open slot at the lead end. Snap the lid on.",
    "<b>Power bank.</b> Slide it into the sleeve from the open end, ports facing out, until it clicks past the two bumps. Push it out later through the thumb hole.",
    "<b>Mount the box.</b> Put VHB tape on the box's flat underside (either side of the cable channel) and press it onto the middle of the sleeve, USB end toward the power-bank ports. Plug the cable's USB-A end into the power bank.",
    "<b>Frame.</b> Push each side arm into a visor socket and pin it at the hole that fits the wearer. Pin each rear arm into its side hub and into the sleeve lug (Ø2 mm pins).",
    "<b>Forehead lead.</b> Run it over the top edge of the sleeve, along the left rear-arm, side-arm and visor grooves, and press it into the slot at the bottom centre of the visor.",
    "<b>Finish.</b> Fit the hub caps, add foam tape on the head side, clip on the crown arc if used.",
])
s += [Spacer(1, 4)]
row = Table([[img(I("v3-04-back-close.png"), 82 * mm, "Back: power bank sleeve and capsule ESP box."),
              img(I("v3-05-box-xray.png"), 82 * mm, "X-ray: ESP32 and Pill inside; cable leaving through the underside channel.")]],
            colWidths=[85 * mm, 85 * mm])
row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
s += [row]
s += img(I("v3-02-front.png"), 92 * mm, "Front: one-piece visor with light line; forehead pad lead from the bottom slot.")
s += [P("Placing the pads", "h2")]
s += B(["Wipe the forehead and the bone behind each ear with an alcohol wipe and let it dry.",
        "Forehead pad (IN+, red): centre of the forehead, about 2 cm above the eyebrows.",
        "Right mastoid (IN−, yellow) and left mastoid (REF, white): on the bone just behind each ear.",
        "Snap the leads on, then put the headset on. Sit still for 20 seconds before starting."])
s += [Spacer(1, 8)]

# ---------------------------------------------------------------- 6 firmware
s += [P("6 · FIRMWARE", "eyebrow"), P("ESP32-S3 firmware", "h1"),
      P("The main firmware is <b>Code/firmware/halo_wifi/halo_wifi.ino</b>: one file with no extra libraries. "
        "It contains the whole student app as a web page inside the code, so the phone needs nothing installed and no internet.")]
s.append(table([
    ["Part of the code", "What it does"],
    ["samplerTask (FreeRTOS, core 1)", "Every 4 ms (250 Hz): reads GPIO4 four times, averages, stores in a 1024-sample ring buffer."],
    ["Wi-Fi access point", "WiFi.softAP(\"Neurobooster-Halo\", \"halo1234\"); IP 192.168.4.1. Change AP_SSID / AP_PASS at the top."],
    ["Web server (port 80)", "GET / returns the app page (PAGE string), with Cache-Control: no-store so phones always get the latest."],
    ["WebSocket (port 81)", "Minimal built-in WebSocket (SHA-1 + Base64 handshake from mbedtls). One viewer at a time; a newer phone replaces the older one."],
    ["sendSamples() every 40 ms", "Binary packet of 16-bit values: [sequence, 0, 0, Wi-Fi RSSI, n, n samples]."],
    ["On-board RGB LED", "Blinking blue = waiting for a phone; green = phone connected."],
], [52 * mm, 118 * mm]))
s += [P("Uploading", "h2")]
s += N(["Open Arduino IDE 2. Boards Manager: install <i>esp32 by Espressif Systems</i> (3.x).",
        "Open halo_wifi.ino (or paste the whole file into a new sketch). Select ESP32S3 Dev Module and the COM port.",
        "Click Upload. Open Serial Monitor at 115200 baud and press RST: it prints the Wi-Fi name and address.",
        "Unplug from the computer, power from the power bank, and connect the phone."])
s += [P("Other code in the handover", "h2")]
s.append(table([
    ["File", "Use"],
    ["firmware/halo_app.html", "Source of the student app (the same page that is embedded in halo_wifi.ino). Edit here, then paste between R\"HTML( and )HTML\" in the .ino."],
    ["firmware/halo_wifi_previous/", "The earlier Wi-Fi dashboard version, kept as a backup."],
    ["firmware/halo_usb/halo_usb.ino + halo_dashboard.html", "USB-cable version: the ESP32 prints samples over serial; the dashboard opens in Chrome/Edge and connects with Web Serial. Useful for bench testing."],
    ["firmware/halo_test/halo_test.ino", "First bench/placement test firmware (Wi-Fi, placement checks)."],
    ["blender/build_v3.py, render_turntable.py, .blend", "Parametric CAD for all printed parts and the 360° video."],
    ["3d_viewer/", "Interactive 3D web page of the headset (needs a local web server to open, or use the shared link)."],
], [62 * mm, 108 * mm]))
s += [PageBreak()]

# ---------------------------------------------------------------- 7 app
s += [P("7 · STUDENT APP", "eyebrow"), P("Using the app", "h1")]
s += N(["Switch the headset on (power bank). The ESP32 LED blinks blue.",
        "On the phone, join Wi-Fi <b>Neurobooster-Halo</b> (password <b>halo1234</b>). If Android says “No internet”, choose <i>Stay connected</i>; turn off mobile data if the page does not load.",
        "Open <b>http://192.168.4.1</b> in Chrome or Safari. The pill at the top says <i>Headset connected</i> and the LED turns green.",
        "Wait ~20 s while the app learns the student's normal signal. The focus dial appears.",
        "Type the student's name, choose 1-minute or 2-minute test, tap <b>Start focus test</b>.",
        "10-second countdown (relax, look at the screen), then the game. The report card pops up at the end."])
s += [P("Screens", "h2")]
s.append(table([
    ["Section", "What the student sees"],
    ["Home (top)", "Big focus dial 0–100, state (Steady / Focused / Relaxed / Restless / Drowsy), level (Warming up 0–39, Steady mind 40–59, Sharp focus 60–74, Laser focus 75+), calm score, blinks, signal quality."],
    ["Focus test", "Name field, 1- or 2-minute length, Start button."],
    ["Blink Glider", "Blink hard or clench the jaw to flap through neon gates; green sparks give bonus points. During a test, a crash does not end the test."],
    ["Focus Flight", "No blinking: the glider climbs as focus rises. Stay in the Focus Zone (top half) to catch stars."],
    ["Settings", "Sensitivity presets (Gentle / Normal / Sensitive) + fine slider, flap with Blink / Jaw / Either, time between flaps, difficulty Easy / Normal / Hard, sound, tap-to-flap (free play). Calibrate blink: blink hard 3 times in 6 s. Saved on the phone."],
    ["Report card", "Focus score, level, peak focus, time in the zone (% of time ≥ 60), longest focus streak, calm score, game score, blinks, signal quality, crashes, focus timeline and tips. Save image / Print / Try again. Long-press the image on a phone to save it."],
    ["Past reports", "Last 30 reports kept on that phone; tap to reopen."],
    ["Live data (scroll down)", "Live brain-wave trace, 2-minute focus chart, brain-wave mix (delta … gamma) with plain meanings, signal checks with fix-it tips, connection stats."],
    ["Demo mode", "If no headset is found after 4 s, a button runs a simulated signal: useful for showing the app without hardware."],
], [34 * mm, 136 * mm]))
s += img(I("app-report-test.png"), 58 * mm, "Example report card (from a demo-mode test run).")
s += [P("At the summit", "h2")]
s += B(["One phone per headset: a second phone opening the page takes over the connection.",
        "Use fresh gel pads for each student; wipe the skin first.",
        "Run Calibrate blink once per student if flaps are missed or too frequent.",
        "Reports can be saved as images on the phone, or printed from a laptop on the same Wi-Fi."])
s += [PageBreak()]

# ---------------------------------------------------------------- 8 science
s += [P("8 · HOW IT WORKS", "eyebrow"), P("How the focus score is calculated", "h1"),
      P("All analysis runs in the phone's browser (JavaScript inside the app page). The ESP32 only samples and streams.")]
s.append(table([
    ["Step", "Method"],
    ["Filtering", "1 Hz high-pass (removes drift), 50 Hz and 100 Hz notch (Indian mains), 45 Hz low-pass. Biquad (RBJ) filters at 250 Hz."],
    ["Spectrum", "Every 250 ms: 256-point FFT (≈1 s window, Hann) of the high-passed signal."],
    ["Bands", "Delta 1–4 Hz, Theta 4–8, Alpha 8–13, Beta 13–30, Gamma 30–45 (relative to 1–45 Hz power)."],
    ["Focus index", "β / (θ + α), log-scaled."],
    ["Personal baseline", "During the 10-second countdown (and the first ~20 s after connecting) the app records the student's own focus index and alpha level."],
    ["Focus score 0–100", "50 + 20 × z, where z = (log index − baseline mean) / baseline SD (SD ≥ 0.15); smoothed. 50 = the student's normal level."],
    ["Calm score 0–100", "Same method using relative alpha power."],
    ["Artifact rejection", "Windows with a blink/jaw event in the last 0.6 s, gamma > 35 %, a flat signal or a saturated signal are not used for focus (they count against signal quality)."],
    ["Blink / jaw detection", "Blink: envelope of the 1–8 Hz signal; Jaw: envelope of the >25 Hz signal. A flap fires when the envelope exceeds sensitivity × the adaptive background level, with a cooldown."],
    ["Report metrics", "Focus = mean during the game; Peak = 90th percentile; In the zone = % of time ≥ 60; Longest streak = longest run ≥ 60 (s); Signal quality = % of clean windows."],
], [36 * mm, 134 * mm]))
s += [Spacer(1, 6), box(P("<b>Important:</b> the focus score is relative to each student's own baseline and is meant for learning and motivation. "
                          "It is not a clinical measurement and must not be used to diagnose anything.", "callout"))]

# ---------------------------------------------------------------- 9 troubleshooting
s += [P("9 · TROUBLESHOOTING", "eyebrow"), P("Common problems", "h1")]
s.append(table([
    ["Problem", "Fix"],
    ["Upload fails: “Could not open COM7, port busy”", "Close Serial Monitor and other serial apps; replug; use the COM/UART port; hold BOOT + tap RST; check the board is ESP32S3 Dev Module; try another cable."],
    ["Compile error: page.h not found", "Use the single-file halo_wifi.ino (the page is inside it)."],
    ["Phone shows nothing at 192.168.4.1", "Check the phone is on Neurobooster-Halo; choose Stay connected; turn off mobile data; use http:// (not https)."],
    ["“Reconnecting…” / Weak link", "Move the phone closer; only one phone per headset; check the power bank is on."],
    ["Signal check: no signal", "Check Pill VCC→3V3, GND, OUT→GPIO4 solder joints."],
    ["Signal check: pads loose / hum", "Press pads on, use fresh pads, clean skin, check the REF (left ear) lead; keep away from chargers."],
    ["Glider flaps by itself", "Choose Gentle or move the slider right; increase time between flaps; relax the face."],
    ["Blinks not detected", "Run Calibrate blink; choose Sensitive; check the forehead pad."],
    ["Focus stays near 50", "That is normal at rest (50 = the student's own baseline). Try Focus Flight and mental arithmetic to raise it."],
    ["Right-angle USB-C plug does not fit", "There is 8–9 mm at the USB end. Increase CAP_S in build_v3.py and reprint esp_box/esp_lid."],
], [56 * mm, 114 * mm]))
s += [P("10 · SAFETY &amp; LIMITATIONS", "eyebrow"), P("Safety", "h2")]
s += B(["Battery power only while worn; never connect a worn headset to mains-powered equipment.",
        "Single-use gel pads; stop if skin irritation appears.",
        "Educational prototype: not a medical device; results are relative and for motivation only.",
        "Keep the power bank in the sleeve; do not use a damaged power bank."])
s += [PageBreak()]

# ---------------------------------------------------------------- 11 file index
s += [P("11 · FILE INDEX", "eyebrow"), P("What is in the handover folder", "h1")]
s += [Preformatted("""Handover/
  Neurobooster_Halo_Handover.pdf      this handbook
  Neurobooster_Halo_360.mp4           12-second 360-degree video of the headset
  STL/                                11 printable parts + README.md
  Code/
    firmware/halo_wifi/halo_wifi.ino   MAIN firmware + student app (upload this)
    firmware/halo_app.html             app source (edit, then paste into the .ino)
    firmware/halo_wifi_previous/       previous Wi-Fi dashboard (backup)
    firmware/halo_usb/halo_usb.ino     USB-serial streaming sketch
    firmware/halo_dashboard.html       USB dashboard (Chrome/Edge, Web Serial)
    firmware/halo_test/halo_test.ino   first bench/placement test firmware
    blender/build_v3.py                parametric CAD: makes every STL
    blender/render_turntable.py        makes the 360-degree video
    blender/neurobooster_halo_v3.blend editable Blender scene
    3d_viewer/                         interactive 3D web page + model
  Images/                             renders, report card example, prototype photo""", ss["code"])]
s += [Spacer(1, 6)] + img(os.path.join(REPO, "docs", "images", "prototype_bench.jpg"), 110 * mm, "Working prototype on the bench: ESP32-S3, BioAmp Pill and leads, Portronics power bank.")
s += [PageBreak()]

# ---------------------------------------------------------------- 12 code listings
s += [P("12 · CODE LISTINGS", "eyebrow"), P("Firmware source (C++ part of halo_wifi.ino)", "h1"),
      P("The web app (≈40 kB of HTML/CSS/JavaScript) is in the PAGE string and in halo_app.html; it is not printed here. "
        "Full source files are in the Code folder.", "small")]
ino = open(os.path.join(REPO, "firmware", "halo_wifi", "halo_wifi.ino"), encoding="utf-8").read()
a = ino.index('R"HTML('); b = ino.index(')HTML"')
cpp = ino[:a] + 'R"HTML( ...student app page, see halo_app.html... )HTML";' + ino[b + 7:]
s += code(cpp)
s += [PageBreak(), P("USB streaming sketch (halo_usb.ino)", "h2")]
s += code(open(os.path.join(REPO, "firmware", "halo_usb", "halo_usb.ino"), encoding="utf-8").read())
s += [Spacer(1, 6), P("Key app functions (from halo_app.html)", "h2")]
app = open(os.path.join(REPO, "app", "halo_app.html"), encoding="utf-8").read()
js = app[app.index("// ---------------- signal processing"):app.index("// ---------------- link")]
s += code(js)

doc.build(s)
print("PDF:", OUT, os.path.getsize(OUT) // 1024, "kB")
