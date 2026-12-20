"""Discover which watch actions emit BLE events (inputs for PC control).

Connects, optionally opens a watch UI page, then logs every 0xFEE3 notification.
Press things on the watch while it runs; the logged frames become the input map.

Usage:
  python watch_input_probe.py [mode] [seconds]
    mode: camera | music | plain   (default: camera)
"""

import asyncio
import datetime
import sys

from bleak import BleakClient, BleakScanner

ADDR = "F6:68:60:26:19:32"
CTRL = "0000fee2-0000-1000-8000-00805f9b34fb"
NTFY = "0000fee3-0000-1000-8000-00805f9b34fb"

# UI openers (phone -> watch) tried before listening
SETUP = {
    "camera": bytes.fromhex("feea200566"),   # enter camera shutter view (0x66)
    "music": bytes.fromhex("feea20067b00"),  # music player state (0x7B, state 0)
    "plain": b"",
}
# UI closers after listening
TEARDOWN = {
    "camera": bytes.fromhex("feea2006530e"),  # exit camera view (0x53 0E)
}


async def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "camera"
    duration = int(sys.argv[2]) if len(sys.argv) > 2 else 120
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=40.0)
    if not dev:
        raise SystemExit("Watch not found - wake it and disconnect the phone.")

    async with BleakClient(dev, timeout=25.0) as client:
        count = 0

        def on_notify(_s, data: bytearray) -> None:
            nonlocal count
            hx = data.hex()
            if hx == "feea200532":  # periodic sleep sync / heartbeat
                return
            count += 1
            ts = dtstr()
            op = f"0x{data[4]:02x}" if len(data) >= 5 else "?"
            print(f"[{ts}] #{count:02d} op={op} len={data[3] if len(data) > 3 else '?'} hex={hx}", flush=True)

        def dtstr():
            return datetime.datetime.now().strftime("%H:%M:%S")

        await client.start_notify(NTFY, on_notify)
        setup = SETUP.get(mode, b"")
        if setup:
            print(f"sending setup ({mode}): {setup.hex()}", flush=True)
            await client.write_gatt_char(CTRL, setup, response=False)
            await asyncio.sleep(1.0)
        print(f"listening {duration}s - interact with the watch now", flush=True)
        await asyncio.sleep(duration)
        td = TEARDOWN.get(mode)
        if td:
            try:
                await client.write_gatt_char(CTRL, td, response=False)
            except Exception:
                pass
        try:
            await client.stop_notify(NTFY)
        except Exception:
            pass
        print(f"Done. {count} event(s).", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
