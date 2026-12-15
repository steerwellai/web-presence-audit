"""Report HTML -> PDF with headless Chrome."""
from __future__ import annotations

import base64
import os
import re
import shutil
import subprocess
from pathlib import Path

from wpa.config import STATIC_DIR


def css() -> str:
    """report.css with the vendored fonts embedded, so each HTML file stands alone."""
    text = (STATIC_DIR / "report.css").read_text()

    def embed(m: re.Match) -> str:
        data = base64.b64encode((STATIC_DIR / m.group(1)).read_bytes()).decode()
        return f"url('data:font/woff2;base64,{data}')"

    return re.sub(r"url\('(fonts/[^']+)'\)", embed, text)


CHROME_NAMES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome")
CHROME_APP_PATHS = [          # where a desktop install lives when it is not on PATH (macOS)
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    str(Path.home() / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
]


def find_chrome() -> str | None:
    """$WPA_CHROME if set (and it exists), else Chrome or Chromium on PATH, else a desktop install."""
    mine = os.environ.get("WPA_CHROME")
    if mine:
        return mine if Path(mine).exists() else shutil.which(mine)
    for name in CHROME_NAMES:
        if shutil.which(name):
            return shutil.which(name)
    return next((p for p in CHROME_APP_PATHS if Path(p).exists()), None)


def chrome() -> str:
    found = find_chrome()
    if not found:
        raise RuntimeError("no Chrome or Chromium found (it prints the PDF); install one, or set WPA_CHROME to its path")
    return found


def print_pdf(html_path: Path, pdf_path: Path) -> None:
    subprocess.run(
        [chrome(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
         "--virtual-time-budget=8000", f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri()],
        check=True, capture_output=True, text=True,
    )
