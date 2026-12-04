#!/usr/bin/env python3
"""Copy app/ekagra_app.html into the PAGE string of firmware/ekagra_wifi/ekagra_wifi.ino.

Edit the app in app/ekagra_app.html, then run:

    python tools/embed_app.py          # update the .ino
    python tools/embed_app.py --check  # exit 1 if they are out of sync (used in CI)
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app" / "ekagra_app.html"
INO = ROOT / "firmware" / "ekagra_wifi" / "ekagra_wifi.ino"
PATTERN = re.compile(r'(const char PAGE\[\] = R"HTML\()(.*?)(\)HTML";)', re.S)


def main() -> int:
    html = APP.read_text(encoding="utf-8").strip()
    if ')HTML"' in html:
        print('app contains the raw-string terminator )HTML" and cannot be embedded')
        return 1
    ino = INO.read_text(encoding="utf-8")
    m = PATTERN.search(ino)
    if not m:
        print(f"could not find PAGE string in {INO}")
        return 1
    if m.group(2).strip() == html:
        print("firmware page is up to date")
        return 0
    if "--check" in sys.argv:
        print("firmware page differs from app/ekagra_app.html: run python tools/embed_app.py")
        return 1
    INO.write_text(ino[: m.start(2)] + html + ino[m.end(2) :], encoding="utf-8")
    print(f"updated {INO.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
