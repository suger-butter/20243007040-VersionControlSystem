"""Validate the practical's login screen on a running Android emulator."""
import io
import re
import subprocess
import sys
import time
from pathlib import Path
from xml.etree import ElementTree

from PIL import Image

PACKAGE = "com.example.practical3_github"


def adb(*args):
    return subprocess.check_output(["adb", *args])


def bounds(view):
    return tuple(map(int, re.findall(r"\d+", view.get("bounds"))))


def inspect(stage):
    adb("shell", "uiautomator", "dump", "/sdcard/practical3.xml")
    root = ElementTree.fromstring(adb("exec-out", "cat", "/sdcard/practical3.xml"))
    nodes = [n for n in root.iter("node") if n.get("package") == PACKAGE]
    by_id = {n.get("resource-id").split("/")[-1]: n for n in nodes if n.get("resource-id")}
    title = bounds(next(n for n in nodes if n.get("text") == "Welcome Back"))
    left, _, right, _ = bounds(by_id["main"])
    assert "usernameInput" in by_id and "passwordInput" in by_id
    assert by_id["passwordInput"].get("password") == "true"
    login = by_id["loginButton"]
    assert login.get("text").lower() == "log in"
    if stage == 1:
        assert abs(title[0] - left) <= 2
    else:
        assert abs(title[0] + title[2] - left - right) <= 3
    buttons = [login]
    if stage >= 3:
        cancel = by_id["cancelButton"]
        assert cancel.get("text").lower() == "cancel"
        l, c = bounds(login), bounds(cancel)
        assert l[2] <= c[0] and abs(l[1] - c[1]) <= 1
        assert abs((l[2] - l[0]) - (c[2] - c[0])) <= 2
        buttons.append(cancel)
    else:
        assert "cancelButton" not in by_id
    png = adb("exec-out", "screencap", "-p")
    screen = Image.open(io.BytesIO(png)).convert("RGB")
    for button in buttons:
        x0, y0, x1, y1 = bounds(button)
        sample = screen.getpixel((x0 + (x1-x0)//4, (y0+y1)//2))
        assert (max(sample) <= 12) == (stage == 4), (stage, sample)
    return png


def run(apk, stage):
    adb("install", "-r", apk)
    adb("shell", "wm", "dismiss-keyguard")
    adb("shell", "am", "force-stop", PACKAGE)
    adb("shell", "am", "start", "-W", "-n", PACKAGE + "/.MainActivity")
    deadline = time.monotonic() + 60
    while True:
        try:
            png = inspect(stage)
            break
        except (AssertionError, KeyError, StopIteration, ElementTree.ParseError):
            if time.monotonic() > deadline:
                raise
            time.sleep(1)
    dest = Path("screenshots")
    dest.mkdir(exist_ok=True)
    (dest / f"commit-00{stage}.png").write_bytes(png)
    print(f"PASS: Commit 00{stage} login screen on emulator", flush=True)


if __name__ == "__main__":
    run(sys.argv[1], int(sys.argv[2]))
