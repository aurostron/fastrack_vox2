"""Read-only watchface & capability probe for FT_Vox2_F668 (MOYOUNG-V2) over BLE."""

import asyncio
from bleak import BleakClient, BleakScanner

ADDR = "F6:68:60:26:19:32"
CTRL = "0000fee2-0000-1000-8000-00805f9b34fb"
NTFY = "0000fee3-0000-1000-8000-00805f9b34fb"

QUERIES = [
    ("queryDisplayTime", "feea20058d"),
    ("queryDisplayWatchFace", "feea200529"),
    ("queryWatchFaceLayout", "feea200539"),
    ("queryWatchFaceList", "feea2006a601"),
    ("querySupportWatchFace_84", "feea200584"),
    ("querySupportWatchFace_B4_00", "feea2006b400"),
    ("querySupportWatchFace_B4_10", "feea2006b410"),
    ("querySupportWatchFace_B4_12", "feea2006b412"),
    ("queryJieliWFInfo", "feea2006ba02"),
    ("queryDisplayDeviceFn", "feea200525"),
    ("queryDeviceSupportFn", "feea200625ff"),
    ("queryDfuStatus", "feea20085a020000"),
]


async def main() -> None:
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=20.0)
    if not dev:
        raise SystemExit(
            f"Watch {ADDR} not advertising — wake the watch screen (and make sure no phone app holds BLE)."
        )
    async with BleakClient(dev, timeout=20.0) as client:
        print(f"Connected! MTU={client.mtu_size}")

        def on_notify(_sender, data: bytearray) -> None:
            if data.hex() == "feea200532":
                return
            print(f"  <- {data.hex()}")

        await client.start_notify(NTFY, on_notify)
        for name, pkt in QUERIES:
            print(f"SEND {name}: {pkt}")
            await client.write_gatt_char(CTRL, bytes.fromhex(pkt), response=False)
            await asyncio.sleep(0.9)
        await asyncio.sleep(0.8)
        await client.stop_notify(NTFY)


if __name__ == "__main__":
    asyncio.run(main())
