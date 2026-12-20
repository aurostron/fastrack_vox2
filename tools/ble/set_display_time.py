"""Read or set screen-on timeout (1-255 seconds) on FT_Vox2_F668 (MOYOUNG-V2) over BLE.

Usage:
  python set_display_time.py          # query current timeout
  python set_display_time.py 180      # set to 180s (3 min) and verify read-back
  python set_display_time.py 255      # max protocol value (4m 15s)
  python set_display_time.py 10       # revert to factory 10s
"""

import asyncio
import sys
from bleak import BleakClient, BleakScanner

ADDR = "F6:68:60:26:19:32"
CTRL = "0000fee2-0000-1000-8000-00805f9b34fb"
NTFY = "0000fee3-0000-1000-8000-00805f9b34fb"

CMD_QUERY = bytes.fromhex("feea20058d")


def cmd_set(seconds: int) -> bytes:
    if not 1 <= seconds <= 255:
        raise ValueError("seconds must be between 1 and 255")
    return bytes([0xFE, 0xEA, 0x20, 0x06, 0x7D, seconds])


async def main() -> None:
    target = int(sys.argv[1]) if len(sys.argv) > 1 else None
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=20.0)
    if not dev:
        raise SystemExit(f"Watch {ADDR} not found (make sure it's not connected to another BLE app).")

    got = asyncio.Event()
    last_val = None

    async with BleakClient(dev, timeout=20.0) as client:
        def on_notify(_sender, data: bytearray) -> None:
            nonlocal last_val
            if len(data) >= 6 and data[:5] == bytes.fromhex("feea20068d"):
                last_val = data[5]
                got.set()

        await client.start_notify(NTFY, on_notify)

        got.clear()
        await client.write_gatt_char(CTRL, CMD_QUERY, response=False)
        await asyncio.wait_for(got.wait(), timeout=5.0)
        print(f"Current displayTime: {last_val}s (0x{last_val:02X})")

        if target is not None:
            await client.write_gatt_char(CTRL, cmd_set(target), response=False)
            await asyncio.sleep(1.0)
            got.clear()
            await client.write_gatt_char(CTRL, CMD_QUERY, response=False)
            await asyncio.wait_for(got.wait(), timeout=5.0)
            print(f"Updated displayTime: {last_val}s (0x{last_val:02X})")

        await client.stop_notify(NTFY)


if __name__ == "__main__":
    asyncio.run(main())
