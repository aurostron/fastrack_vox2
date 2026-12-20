"""Send commands FROM this PC TO FT_Vox2_F668 (MOYOUNG-V2) over BLE.

Payload formats come from the official SDK (crpblelib-1.8.3, com.crrepa.f) -
see BLE_OPCODES.md for the full opcode map.

Usage:
  python watch_send.py list                 # show presets
  python watch_send.py find                # make the watch buzz
  python watch_send.py display_time 30     # screen-on timeout (seconds)
  python watch_send.py brightness 3        # brightness level
  python watch_send.py battery_saving on
  python watch_send.py watchface 2         # switch active watchface slot
  python watch_send.py camera_enter        # open camera shutter remote
  python watch_send.py camera_exit
  python watch_send.py calibrate           # g-sensor calibration
  python watch_send.py sync_time           # set clock from PC
  python watch_send.py bond_vibrate        # post-bond vibration
  python watch_send.py bt_mac              # query BT MAC (0xF1)
  python watch_send.py reset               # reboot the watch (risky-ish)
  python watch_send.py shutdown            # power off (recover with button)
  python watch_send.py raw feea20067f05    # any raw 0xFEEA frame
"""

import asyncio
import datetime
import struct
import sys

from bleak import BleakClient, BleakScanner

ADDR = "F6:68:60:26:19:32"
CTRL = "0000fee2-0000-1000-8000-00805f9b34fb"
NTFY = "0000fee3-0000-1000-8000-00805f9b34fb"


def frame(op: int, payload: bytes = b"") -> bytes:
    """Build a 0xFEEA frame: FE EA 20 <len=payload+5> <op> <payload>."""
    return bytes([0xFE, 0xEA, 0x20, len(payload) + 5, op]) + payload


def sync_time_frame() -> bytes:
    # Same as the SDK: wall-clock epoch (big-endian) + timezone byte 0x08 (GMT+8).
    now = datetime.datetime.now().replace(tzinfo=datetime.timezone(datetime.timedelta(hours=8)))
    return frame(0x31, struct.pack(">I", int(now.timestamp())) + b"\x08")


# name -> (description, builder taking the remaining CLI args)
PRESETS = {
    "find": ("Buzz the watch (find device, 0x61)", lambda a: frame(0x61)),
    "display_time": ("Screen-on timeout in seconds (0x7D)", lambda a: frame(0x7D, bytes([int(a[0]) & 0xFF]))),
    "brightness": ("Brightness level (0x7F)", lambda a: frame(0x7F, bytes([int(a[0]) & 0xFF]))),
    "battery_saving": ("Battery saving on|off (0x94)", lambda a: frame(0x94, bytes([1 if a[0].lower() in ("on", "1", "true") else 0]))),
    "watchface": ("Switch active watchface slot (0x19)", lambda a: frame(0x19, bytes([int(a[0]) & 0xFF]))),
    "camera_enter": ("Open camera shutter remote (0x66)", lambda a: frame(0x66)),
    "camera_exit": ("Close camera shutter remote (0x53 0E)", lambda a: frame(0x53, b"\x0e")),
    "calibrate": ("G-sensor calibration (0x52)", lambda a: frame(0x52)),
    "sync_time": ("Set watch clock from PC (0x31)", lambda a: sync_time_frame()),
    "bond_vibrate": ("Post-bond vibration (0x53 0C)", lambda a: frame(0x53, b"\x0c")),
    "bt_mac": ("Query BT MAC address (0xF1)", lambda a: frame(0xF1, b"\x00")),
    "reset": ("Reboot the watch (0x51 02)", lambda a: frame(0x51, b"\x02")),
    "shutdown": ("Power the watch off (0x51 00)", lambda a: frame(0x51, b"\x00")),
    "user_mode": ("User mode (0x51 25 00)", lambda a: frame(0x51, b"\x25\x00")),
}


async def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] in ("list", "-h", "--help", "help"):
        print(__doc__)
        print("Presets:")
        for name, (desc, _) in PRESETS.items():
            print(f"  {name:16s} {desc}")
        return

    name = sys.argv[1]
    args = sys.argv[2:]
    if name == "raw":
        if not args:
            raise SystemExit("usage: watch_send.py raw <hex frame>")
        pkt = bytes.fromhex("".join(args).replace(" ", ""))
    elif name in PRESETS:
        pkt = PRESETS[name][1](args)
    else:
        raise SystemExit(f"unknown command {name!r}; run 'watch_send.py list'")

    print(f"SEND {name}: {pkt.hex()}")
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=40.0)
    if not dev:
        raise SystemExit("Watch not found - wake it and make sure no phone is connected.")

    async with BleakClient(dev, timeout=25.0) as client:
        replies = []

        def on_notify(_s, data: bytearray) -> None:
            hx = data.hex()
            if hx == "feea200532":  # periodic sleep sync / heartbeat
                return
            replies.append(hx)
            print(f"  <- {hx}")

        await client.start_notify(NTFY, on_notify)
        await client.write_gatt_char(CTRL, pkt, response=False)
        await asyncio.sleep(2.5)
        try:
            await client.stop_notify(NTFY)
        except Exception:
            pass
        if not replies:
            print("  (no reply - command may be unsupported or needs the watch awake)")


if __name__ == "__main__":
    asyncio.run(main())
