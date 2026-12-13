#!/usr/bin/env python3
"""Android TV emulator smoke test. Never targets a physical ADB serial."""

import json
import os
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "os/build/evidence"
OUT.mkdir(parents=True, exist_ok=True)
SERIAL = os.environ.get("ANDROID_SERIAL", "")
if not re.fullmatch(r"emulator-\d+", SERIAL):
    raise SystemExit(f"Refusing non-emulator serial: {SERIAL!r}")

results = {"serial": SERIAL, "checks": {}, "measurements": {}}


def adb(*args, timeout=60, binary=False):
    p = subprocess.run(
        ["adb", "-s", SERIAL, *args], capture_output=True, timeout=timeout
    )
    if p.returncode:
        raise RuntimeError(f"adb {' '.join(args)}: {p.stderr.decode(errors='replace').strip()}")
    return p.stdout if binary else p.stdout.decode(errors="replace").strip()


def check(name, fn):
    try:
        detail = fn()
        results["checks"][name] = {"passed": True, "detail": detail}
    except Exception as exc:
        results["checks"][name] = {"passed": False, "detail": str(exc)}
    (OUT / "report.json").write_text(json.dumps(results, indent=2) + "\n")


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)
    return detail


def shot(name):
    (OUT / name).write_bytes(adb("exec-out", "screencap", "-p", binary=True))
    return name


def hierarchy():
    last = None
    for _ in range(4):
        try:
            adb("shell", "uiautomator", "dump", "/sdcard/firedeck-window.xml", timeout=90)
            raw = adb("exec-out", "cat", "/sdcard/firedeck-window.xml", timeout=30)
            return ET.fromstring(raw[raw.find("<?xml") :])
        except Exception as exc:
            last = exc
            time.sleep(2)
    raise RuntimeError(f"UI hierarchy unavailable after retries: {last}")


def center(node):
    nums = list(map(int, re.findall(r"\d+", node.attrib["bounds"])))
    return (nums[0] + nums[2]) // 2, (nums[1] + nums[3]) // 2


def press(key):
    adb("shell", "input", "keyevent", key)
    time.sleep(0.6)


def stable_boot():
    deadline = time.monotonic() + 180
    stable = 0
    last = "not connected"
    while time.monotonic() < deadline:
        try:
            if adb("shell", "getprop", "sys.boot_completed", timeout=10) == "1":
                adb("shell", "pm", "list", "packages", timeout=20)
                stable += 1
                if stable >= 3:
                    return "Boot and package manager stable across three checks"
            else:
                stable = 0
        except Exception as exc:
            stable = 0
            last = str(exc)
        time.sleep(5)
    raise RuntimeError(f"Emulator did not stabilize: {last}")


check("boot", stable_boot)
if not results["checks"]["boot"]["passed"]:
    raise SystemExit("Emulator boot was not stable; see report.json")
check("api", lambda: require(int(adb("shell", "getprop", "ro.build.version.sdk")) >= 28, "API >= 28"))
apk = ROOT / "os/build/home/FireDeckHome-debug.apk"
results["measurements"]["apk_bytes"] = apk.stat().st_size
check("install", lambda: require("Success" in adb("install", "-r", str(apk), timeout=180), "APK installed"))


def start():
    output = adb("shell", "am", "start", "-W", "-n", "org.firedeck.home/.HomeActivity")
    m = re.search(r"TotalTime:\s*(\d+)", output)
    if m:
        results["measurements"]["startup_ms"] = int(m.group(1))
    time.sleep(2)
    return require(bool(adb("shell", "pidof", "org.firedeck.home")), "Home process running")


check("launch", start)
check("home_screenshot", lambda: shot("home.png"))


def grid():
    xml = hierarchy()
    labels = [n.attrib.get("content-desc", "") for n in xml.iter() if n.attrib.get("content-desc")]
    shot("app-grid.png")
    return require(any(x for x in labels if x != "FireDeck"), f"Launchable app tiles: {labels[:8]}")


check("application_grid", grid)


def focus_and_favourite():
    xml = hierarchy()
    tiles = [n for n in xml.iter() if n.attrib.get("content-desc") and n.attrib.get("bounds")]
    require(bool(tiles), "At least one app tile")
    # D-pad focus is exercised from the search field; no touch is required for this check.
    for _ in range(8):
        press("KEYCODE_DPAD_DOWN")
        current = hierarchy()
        focused = [n for n in current.iter() if n.attrib.get("focused") == "true"]
        if any(n.attrib.get("content-desc") for n in focused):
            shot("focused-tile.png")
            press("KEYCODE_MENU")
            time.sleep(1)
            shot("favourite.png")
            updated = hierarchy()
            names = [n.attrib.get("text", "") for n in updated.iter()]
            require(any("★" in name for name in names), "Favourite marker is visible")
            return "D-pad focused app tile; Menu toggled favourite"
    raise AssertionError("D-pad did not focus an app tile")


check("remote_focus_and_favourite", focus_and_favourite)


def search():
    xml = hierarchy()
    fields = [n for n in xml.iter() if n.attrib.get("class") == "android.widget.EditText"]
    require(bool(fields), "Search field found")
    x, y = center(fields[0])
    adb("shell", "input", "tap", str(x), str(y))
    adb("shell", "input", "text", "Settings")
    time.sleep(1)
    shot("search.png")
    value = [n.attrib.get("text", "") for n in hierarchy().iter() if n.attrib.get("class") == "android.widget.EditText"]
    press("KEYCODE_BACK")
    return require(any("Settings" in x for x in value), f"Search text: {value}")


check("search", search)


def settings():
    # Restart to dismiss the TV keyboard and test navigation from a fresh Home.
    adb("shell", "am", "force-stop", "org.firedeck.home")
    adb("shell", "am", "start", "-n", "org.firedeck.home/.HomeActivity")
    time.sleep(1)
    tile_focused = False
    for _ in range(8):
        press("KEYCODE_DPAD_DOWN")
        focused = [n for n in hierarchy().iter() if n.attrib.get("focused") == "true"]
        if any(n.attrib.get("content-desc") for n in focused):
            tile_focused = True
            break
    require(tile_focused, "D-pad reached app grid from fresh Home")
    found = False
    for _ in range(5):
        press("KEYCODE_DPAD_UP")
        focused = [n for n in hierarchy().iter() if n.attrib.get("focused") == "true"]
        if any(n.attrib.get("class") == "android.widget.TextView" and n.attrib.get("text", "").strip() == "Settings" for n in focused):
            found = True
            break
    require(found, "D-pad reached Settings control")
    shot("settings-focused.png")
    press("KEYCODE_DPAD_CENTER")
    time.sleep(1)
    shot("settings.png")
    xml = hierarchy()
    text = " ".join(n.attrib.get("text", "") for n in xml.iter())
    require("Storage" in text and "Network" in text, "Settings categories visible")
    press("KEYCODE_BACK")
    return "Settings rendered; Back returned"


check("settings_and_back", settings)


def home_role():
    command = adb("shell", "cmd", "package", "set-home-activity", "org.firedeck.home/.HomeActivity")
    press("KEYCODE_HOME")
    time.sleep(1)
    text = " ".join(n.attrib.get("text", "") for n in hierarchy().iter())
    shot("home-key.png")
    selected = "FireDeck" in text
    results["measurements"]["home_key_selected_firedeck"] = selected
    adb("shell", "am", "start", "-n", "org.firedeck.home/.HomeActivity")
    time.sleep(1)
    return f"Stock-image HOME selected FireDeck: {selected}; set-home output: {command!r}"


check("home_key", home_role)
check("lifecycle", lambda: require(bool(adb("shell", "pidof", "org.firedeck.home")), "Process remains alive"))
def memory():
    mem = adb("shell", "dumpsys", "meminfo", "org.firedeck.home", timeout=90)
    (OUT / "meminfo.txt").write_text(mem + "\n")
    for key, pattern in {"total_pss_kib": r"TOTAL PSS:\s*([\d,]+)|^\s*TOTAL\s+([\d,]+)", "java_heap_kib": r"Java Heap:\s*([\d,]+)", "native_heap_kib": r"Native Heap:\s*([\d,]+)"}.items():
        match = re.search(pattern, mem, re.MULTILINE)
        if match:
            results["measurements"][key] = int(next(x for x in match.groups() if x).replace(",", ""))
    return require("total_pss_kib" in results["measurements"], "PSS captured")


check("memory", memory)


def no_crash():
    log = adb("logcat", "-d", "-t", "400", "-s", "AndroidRuntime:E", timeout=60)
    (OUT / "android-runtime.txt").write_text(log + "\n")
    return require("FATAL EXCEPTION" not in log, "No AndroidRuntime fatal exception")


check("no_crash", no_crash)
(OUT / "report.json").write_text(json.dumps(results, indent=2) + "\n")
failed = [name for name, value in results["checks"].items() if not value["passed"]]
print(json.dumps(results, indent=2))
if failed:
    raise SystemExit("Failed checks: " + ", ".join(failed))
