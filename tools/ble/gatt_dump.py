import asyncio
from bleak import BleakClient, BleakScanner

ADDR = "F6:68:60:26:19:32"


async def main() -> None:
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=40.0)
    if not dev:
        raise SystemExit("watch not found")
    print("found:", dev)
    async with BleakClient(dev, timeout=25.0) as client:
        print("connected, MTU", client.mtu_size)
        for svc in client.services:
            print(f"Service {svc.uuid} ({svc.description})")
            for ch in svc.characteristics:
                print(f"  Char {ch.uuid} [{','.join(ch.properties)}] ({ch.description})")


asyncio.run(main())
