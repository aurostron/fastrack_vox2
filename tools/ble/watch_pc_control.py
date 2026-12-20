"""Control the PC from FT_Vox2_F668 (MOYOUNG-V2) over BLE.

Listens to 0xFEE3 notifications and turns watch events into keyboard / mouse /
media actions via PyAutoGUI. The mapping lives in `watch_control_map.json`
(created with defaults on first run); edit it to remap.

Event keys are "<op>:<payload-hex>" matched by longest prefix, e.g.
  "67:00"  -> opcode 0x67 with payload starting 00 (play/pause)
  "35:"    -> opcode 0x35 with any payload (find phone)

Usage:
  python watch_pc_control.py              # run with the current map
  python watch_pc_control.py --capture    # only log events (no actions)
  python watch_pc_control.py --seconds 0  # run forever (default)

Action types:
  {"type": "key", "value": "space"}                 press one key
  {"type": "keydown", "value": "space"}             hold key down (until keyup)
  {"type": "keyup", "value": "space"}               release key
  {"type": "hotkey", "value": ["win", "d"]}         key combo
  {"type": "media", "value": "playpause"}           media key (playpause,
                                                   nexttrack, prevtrack,
                                                   volumeup, volumedown,
                                                   volumemute)
  {"type": "mouse", "value": [dx, dy]}              move cursor
  {"type": "click", "value": "left"}                click
  {"type": "scroll", "value": -3}                   scroll wheel
  {"type": "exec", "value": "notepad.exe"}          run a command
"""

import asyncio
import json
import subprocess
import sys
from pathlib import Path

import pyautogui
from bleak import BleakClient, BleakScanner

ADDR = "F6:68:60:26:19:32"
CTRL = "0000fee2-0000-1000-8000-00805f9b34fb"
NTFY = "0000fee3-0000-1000-8000-00805f9b34fb"

MAP_FILE = Path(__file__).with_name("watch_control_map.json")

DEFAULT_MAP = {
    # 0x62 = camera/find-phone button: payload 00 = pressed, ff = released
    "62:00": {"type": "keydown", "value": "space"},
    "62:ff": {"type": "keyup", "value": "space"},
    # 0x67 = phone/music operation, payload[0] = PhoneOperationType id
    "67:00": {"type": "media", "value": "playpause"},
    "67:01": {"type": "media", "value": "prevtrack"},
    "67:02": {"type": "media", "value": "nexttrack"},
    "67:03": {"type": "key", "value": "escape"},
    "67:04": {"type": "media", "value": "volumeup"},
    "67:05": {"type": "media", "value": "volumedown"},
    "67:06": {"type": "media", "value": "playpause"},
    "67:07": {"type": "media", "value": "playpause"},
    # 0x35 = find-phone button on the watch
    "35:": {"type": "hotkey", "value": ["win", "l"]},
}

pyautogui.FAILSAFE = False
HELD: set[str] = set()


def load_map() -> dict:
    if not MAP_FILE.exists():
        MAP_FILE.write_text(json.dumps(DEFAULT_MAP, indent=2), encoding="utf-8")
        print(f"created default map: {MAP_FILE}")
        return dict(DEFAULT_MAP)
    return json.loads(MAP_FILE.read_text(encoding="utf-8"))


def resolve(mapping: dict, op: int, payload: bytes) -> dict | None:
    key = f"{op:02x}:{payload.hex()}"
    best = None
    for k in mapping:
        if key.startswith(k) and (best is None or len(k) > len(best)):
            best = k
    return mapping[best] if best else None


def run_action(action: dict) -> None:
    t, v = action.get("type"), action.get("value")
    if t == "key":
        pyautogui.press(v)
    elif t == "keydown":
        if v not in HELD:
            HELD.add(v)
            pyautogui.keyDown(v)
    elif t == "keyup":
        if v in HELD:
            HELD.discard(v)
            pyautogui.keyUp(v)
    elif t == "hotkey":
        pyautogui.hotkey(*v)
    elif t == "media":
        pyautogui.press(v)
    elif t == "mouse":
        pyautogui.moveRel(int(v[0]), int(v[1]))
    elif t == "click":
        pyautogui.click(button=v)
    elif t == "scroll":
        pyautogui.scroll(int(v))
    elif t == "exec":
        subprocess.Popen(v, shell=True)
    else:
        print(f"  unknown action: {action}")


async def main() -> None:
    capture = "--capture" in sys.argv
    seconds = 0
    if "--seconds" in sys.argv:
        seconds = int(sys.argv[sys.argv.index("--seconds") + 1])

    mapping = {} if capture else load_map()
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=40.0)
    if not dev:
        raise SystemExit("Watch not found - wake it and disconnect the phone.")

    async with BleakClient(dev, timeout=25.0) as client:
        print(f"connected {dev.name}; {'capture' if capture else 'control'} mode", flush=True)

        def on_notify(_s, data: bytearray) -> None:
            hx = data.hex()
            if hx == "feea200532":
                return
            op = data[4] if len(data) >= 5 else None
            payload = bytes(data[5:])
            if op is None:
                return
            action = resolve(mapping, op, payload)
            label = f" -> {action}" if action else ""
            print(f"op=0x{op:02x} payload={payload.hex()} hex={hx}{label}", flush=True)
            if action:
                try:
                    run_action(action)
                except Exception as e:
                    print(f"  action failed: {e}", flush=True)

        await client.start_notify(NTFY, on_notify)
        try:
            if seconds > 0:
                await asyncio.sleep(seconds)
            else:
                print("listening forever (Ctrl+C to stop)", flush=True)
                while True:
                    await asyncio.sleep(1.0)
        except KeyboardInterrupt:
            pass
        finally:
            try:
                await client.stop_notify(NTFY)
            except Exception:
                pass


if __name__ == "__main__":
    asyncio.run(main())
