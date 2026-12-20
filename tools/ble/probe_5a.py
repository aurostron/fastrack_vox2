import asyncio
from bleak import BleakClient, BleakScanner

ADDR = "F6:68:60:26:19:32"
CTRL = "0000fee2-0000-1000-8000-00805f9b34fb"
NTFY = "0000fee3-0000-1000-8000-00805f9b34fb"

QUERIES = [
    ("fw_version_5a01", "feea20065a01"),
    ("version_5a00", "feea20065a00"),
    ("ui_version_5a04", "feea20065a04"),
    ("storage_5a08", "feea20065a08"),
    ("test_mode_5a09", "feea20065a09"),
    ("dfu_status_5a020000", "feea20085a020000"),
]


async def main() -> None:
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=40.0)
    if not dev:
        raise SystemExit("watch not found")
    async with BleakClient(dev, timeout=25.0) as client:
        cur = {"name": ""}

        def on_notify(_s, data: bytearray) -> None:
            hx = data.hex()
            if hx == "feea200532":
                return
            print(f"  <- [{cur['name']}] {hx}", flush=True)

        await client.start_notify(NTFY, on_notify)
        for name, pkt in QUERIES:
            cur["name"] = name
            print(f"SEND {name}: {pkt}", flush=True)
            await client.write_gatt_char(CTRL, bytes.fromhex(pkt), response=False)
            await asyncio.sleep(0.6)
        await asyncio.sleep(0.5)
        try:
            await client.stop_notify(NTFY)
        except Exception:
            pass


asyncio.run(main())
