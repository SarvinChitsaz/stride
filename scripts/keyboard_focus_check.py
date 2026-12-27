from __future__ import annotations

import socket
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

from app.main import create_app

ACTIVE = "(() => { const a = document.activeElement; return a.tagName + '.' + a.className; })()"
COMPOSER_OPEN = "document.getElementById('composer').open"


def main() -> None:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with tempfile.TemporaryDirectory() as tmp:
        config = uvicorn.Config(create_app(Path(tmp) / "check.db"), port=port, log_level="warning")
        server = uvicorn.Server(config)
        threading.Thread(target=server.run, daemon=True).start()
        while not server.started:
            time.sleep(0.05)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(f"http://127.0.0.1:{port}")
            page.fill("#quick-title", "one")
            page.press("#quick-title", "Enter")
            page.wait_for_selector(".row")
            page.focus(".row")
            print("on row:", page.evaluate(ACTIVE))
            page.keyboard.press("Tab")
            print("after tab:", page.evaluate(ACTIVE))
            page.keyboard.press("n")
            time.sleep(0.3)
            print("N on checkbox opens composer:", page.evaluate(COMPOSER_OPEN))
            page.keyboard.press("Escape")
            time.sleep(0.3)
            page.focus(".task-check")
            page.keyboard.press("Space")
            time.sleep(0.6)
            checked = page.is_checked(".task-check")
            print("after Space toggle, focus:", page.evaluate(ACTIVE), "checked:", checked)
            page.click(".task-check")
            time.sleep(0.6)
            print("after click toggle, focus:", page.evaluate(ACTIVE))
            browser.close()
        server.should_exit = True


if __name__ == "__main__":
    main()
