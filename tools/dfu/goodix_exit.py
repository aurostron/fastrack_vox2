"""Exit the Goodix DFU bootloader back to the watch firmware.

Sends the SDK's shutdown command (BleRestoreWriteFormatter.getShutdownCmd)
to the OTA write characteristic. Read-only with respect to flash.
"""

import asyncio

from bleak import BleakClient, BleakScanner

ADDR = "F6:68:60:26:19:32"
NTFY = "a6ed0402-d344-460a-8075-b9e8ec90d71b"
WRITE = "a6ed0403-d344-460a-8075-b9e8ec90d71b"

SHUTDOWN = bytes([68, 71, 2, 0, 0, 0, 2, 0])


async def main() -> None:
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=40.0)
    if not dev:
        raise SystemExit("ble_dfu device not found (watch may already be back in normal mode)")
    print("found:", dev)
    async with BleakClient(dev, timeout=25.0) as client:
        got = asyncio.Event()

        def on_notify(_s, data: bytearray) -> None:
            print("  <-", data.hex())
            got.set()

        await client.start_notify(NTFY, on_notify)
        print("SEND shutdown:", SHUTDOWN.hex())
        await client.write_gatt_char(WRITE, SHUTDOWN, response=False)
        try:
            await asyncio.wait_for(got.wait(), timeout=5.0)
        except asyncio.TimeoutError:
            print("  (no reply)")
        await asyncio.sleep(2.0)
        try:
            await client.stop_notify(NTFY)
        except Exception:
            pass
    print("done - check the watch screen")


if __name__ == "__main__":
    asyncio.run(main())
