"""Sync local time and send bond-complete vibration to FT_Vox2_F668 (MOYOUNG-V2) over BLE.

Dismisses the post-reset "Scan QR code to pair" screen and sets the watch clock.
"""

import asyncio
import datetime
import struct
from bleak import BleakClient, BleakScanner

ADDR = "F6:68:60:26:19:32"
CTRL = "0000fee2-0000-1000-8000-00805f9b34fb"
NTFY = "0000fee3-0000-1000-8000-00805f9b34fb"


def build_sync_time() -> bytes:
    now_local = datetime.datetime.now()
    # Format local wall-clock time and interpret as GMT+8 (matches com.crrepa.f.o1.b)
    as_gmt8 = now_local.replace(tzinfo=datetime.timezone(datetime.timedelta(hours=8)))
    ts = int(as_gmt8.timestamp())
    return bytes([0xFE, 0xEA, 0x20, 0x0A, 0x31]) + struct.pack(">I", ts) + bytes([0x08])


async def main() -> None:
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=25.0)
    if not dev:
        raise SystemExit(
            f"Watch {ADDR} not found — wake the watch screen and keep it on the QR screen."
        )
    async with BleakClient(dev, timeout=20.0) as client:
        def cb(_s, data: bytearray) -> None:
            if data.hex() != "feea200532":
                print(f"  <- {data.hex()}")

        await client.start_notify(NTFY, cb)

        pkt_time = build_sync_time()
        print(f"Local time: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"SEND syncTime (0x31):           {pkt_time.hex()}")
        await client.write_gatt_char(CTRL, pkt_time, response=False)
        await asyncio.sleep(1.5)

        pkt_bond = bytes.fromhex("feea2006530c")
        print(f"SEND sendBoundVibration (0x53): {pkt_bond.hex()}")
        await client.write_gatt_char(CTRL, pkt_bond, response=False)
        await asyncio.sleep(1.5)

        await client.stop_notify(NTFY)
        print("Done — check the watch screen.")


if __name__ == "__main__":
    asyncio.run(main())
