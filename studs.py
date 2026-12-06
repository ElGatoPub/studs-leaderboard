"""Studs counter: reads the stud counter on your screen and sends your gains to the leaderboard.

Run:  python studs.py            (start your 3-hour block)
      python studs.py --setup    (redo the stud counter box or other settings)
      python studs.py --test     (just print what it reads, no scoring)
"""
import json, re, sys, time, urllib.request
from pathlib import Path

import cv2
import mss
import numpy as np
from rapidocr_onnxruntime import RapidOCR

CONFIG = Path("config.json")
STATE = Path("state.json")
BLOCK_SECONDS = 3 * 60 * 60   # length of the competition block
POLL_SECONDS = 1.0            # how often to read the screen
MAX_JUMP = 500_000            # bigger single jumps need extra confirmation (guards against misreads)


def load(path):
    try:
        return json.loads(path.read_text())
    except Exception:
        return {}


def foreground_title():
    """Title of the window you're using (Windows only). None elsewhere."""
    if sys.platform != "win32":
        return None
    import ctypes
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    buf = ctypes.create_unicode_buffer(user32.GetWindowTextLengthW(hwnd) + 1)
    user32.GetWindowTextW(hwnd, buf, len(buf))
    return buf.value


def grab(cfg):
    with mss.mss() as sct:
        mon = sct.monitors[cfg["monitor"]]
        x, y, w, h = cfg["region"]
        shot = sct.grab({"left": mon["left"] + x, "top": mon["top"] + y, "width": w, "height": h})
    img = np.array(shot)[:, :, :3]
    return cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)


def read_number(ocr, img):
    result, _ = ocr(img)
    if not result:
        return None
    result.sort(key=lambda r: r[0][0][0])  # left to right
    digits = "".join(re.sub(r"\D", "", r[1]) for r in result)
    if not digits or len(digits) > 9:
        return None
    return int(digits)


def setup(cfg):
    print("\n--- Setup ---")
    cfg["name"] = input(f"Your streamer name [{cfg.get('name', '')}]: ").strip() or cfg.get("name", "")
    cfg["server"] = input(f"Leaderboard address [{cfg.get('server', '')}]: ").strip() or cfg.get("server", "")
    cfg["key"] = input(f"Event key [{cfg.get('key', '')}]: ").strip() or cfg.get("key", "")
    where = input("Is the game running on this PC, or on a console through a capture card? (pc/card) [pc]: ").strip().lower()
    # On PC we only count while the game window is active. Capture card video has no game window, so skip that check.
    cfg["window_hint"] = "" if where.startswith("c") else "pirates"

    with mss.mss() as sct:
        count = len(sct.monitors) - 1
        mon = 1
        if count > 1:
            mon = int(input(f"Which monitor is the game on? (1-{count}): ") or 1)
        input("\nGet the game on screen with the stud counter visible, then press Enter here...")
        time.sleep(1)
        shot = np.array(sct.grab(sct.monitors[mon]))[:, :, :3]
    h, w = shot.shape[:2]
    scale = min(1.0, 1400 / w, 800 / h)
    small = cv2.resize(shot, (int(w * scale), int(h * scale)))
    print("A picture of your screen will open. Drag a box tightly around the stud number, then press Enter.")
    x, y, rw, rh = cv2.selectROI("Drag a box around the stud number, then press Enter", small, False)
    cv2.destroyAllWindows()
    if rw == 0 or rh == 0:
        sys.exit("No box drawn. Run again with --setup.")
    cfg["monitor"] = mon
    cfg["region"] = [int(x / scale), int(y / scale), int(rw / scale), int(rh / scale)]
    CONFIG.write_text(json.dumps(cfg, indent=2))
    print("Saved. Run: python studs.py --test   to check it reads your studs correctly.\n")


def test(cfg, ocr):
    print("Reading every second. Press Ctrl+C to stop.")
    print(f"(Window check looks for: '{cfg.get('window_hint', '')}')")
    while True:
        print(f"Studs read: {read_number(ocr, grab(cfg))}   | Active window: {foreground_title()}")
        time.sleep(1)


def push(cfg, state, done=False):
    body = json.dumps({
        "key": cfg["key"], "name": cfg["name"], "day": state["day"],
        "gained": state["gained"], "current": state["last"], "done": done,
    }).encode()
    req = urllib.request.Request(cfg["server"].rstrip("/") + "/update", data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=5)
        return True
    except Exception as e:
        print(f"  (couldn't reach the leaderboard: {e}. Will keep trying; your gains are saved.)")
        return False


def run(cfg, ocr):
    state = load(STATE)
    resume = (state.get("name") == cfg["name"] and state.get("block_start")
              and time.time() - state["block_start"] < BLOCK_SECONDS)
    if resume and input("Resume your unfinished block? (y/n): ").lower().startswith("y"):
        print(f"Resuming with {state['gained']:,} studs gained.")
    else:
        day = ""
        while day not in ("1", "2"):
            day = input("Which day is this? (1 or 2): ").strip()
        state = {"name": cfg["name"], "day": day, "block_start": time.time(),
                 "last": None, "gained": 0}
        print("Block started! The 3-hour clock is running.")

    hint = cfg.get("window_hint", "").lower()
    candidate, seen, last_push = None, 0, 0
    while True:
        elapsed = time.time() - state["block_start"]
        if elapsed >= BLOCK_SECONDS:
            push(cfg, state, done=True)
            STATE.write_text(json.dumps(state))
            print(f"\nTime's up! Final: {state['gained']:,} studs gained.")
            return

        title = foreground_title()
        playing = not hint or title is None or hint in title.lower()
        n = read_number(ocr, grab(cfg)) if playing else None

        changed = False
        if n is None:
            candidate, seen = None, 0
        else:
            seen = seen + 1 if n == candidate else 1
            candidate = n
            last = state["last"]
            if last is None:
                need = 3
            elif n > last and n - last > MAX_JUMP:
                need = 6
            else:
                need = 2
            if n != last and seen >= need:
                if last is not None and n > last:
                    state["gained"] += n - last
                    changed = True
                elif last is None:
                    changed = True
                state["last"] = n   # a drop (spending, reload) just resets the reference point
                STATE.write_text(json.dumps(state))

        if changed or time.time() - last_push > 10:
            push(cfg, state)
            last_push = time.time()
        left = int((BLOCK_SECONDS - elapsed) // 60)
        print(f"\r{state['gained']:>12,} studs gained | {left} min left   ", end="", flush=True)
        time.sleep(POLL_SECONDS)


def main():
    cfg = load(CONFIG)
    if "--setup" in sys.argv or not cfg.get("region"):
        setup(cfg)
        if "--setup" in sys.argv:
            return
    print("Loading text reader...")
    ocr = RapidOCR()
    if "--test" in sys.argv:
        test(cfg, ocr)
    else:
        run(cfg, ocr)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped. Your progress is saved; run again to resume.")
