"""Send arbitrary 'DG' (0x44 0x47) DFU frames to the Goodix bootloader and print replies.

Usage: python goodix_cmd.py <hex frame> [more hex frames...]
"""

import asyncio
import sys

from bleak import BleakClient, BleakScanner

ADDR = "F6:68:60:26:19:32"
NTFY = "a6ed0402-d344-460a-8075-b9e8ec90d71b"
WRITE = "a6ed0403-d344-460a-8075-b9e8ec90d71b"


def frame(ftype: int, data: bytes = b"") -> bytes:
    body = bytes([ftype & 0xFF, ftype >> 8]) + len(data).to_bytes(2, "little") + data
    chk = sum(body) & 0xFFFF
    return b"\x44\x47" + body + chk.to_bytes(2, "little")


async def main() -> None:
    frames = [bytes.fromhex(a.replace(" ", "")) for a in sys.argv[1:]]
    if not frames:
        frames = [frame(0x01), frame(0x42)]  # Get Info, DFU Firmware Info Get

    dev = await BleakScanner.find_device_by_address(ADDR, timeout=40.0)
    if not dev:
        raise SystemExit("ble_dfu device not found")
    print("found:", dev)
    async with BleakClient(dev, timeout=25.0) as client:
        replies = []

        def on_notify(_s, data: bytearray) -> None:
            hx = data.hex()
            replies.append(hx)
            print("  <-", hx)

        await client.start_notify(NTFY, on_notify)
        for fr in frames:
            print("SEND", fr.hex())
            await client.write_gatt_char(WRITE, fr, response=False)
            await asyncio.sleep(1.0)
        await asyncio.sleep(1.0)
        try:
            await client.stop_notify(NTFY)
        except Exception:
            pass


if __name__ == "__main__":
    asyncio.run(main())
