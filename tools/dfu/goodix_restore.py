"""Replicate the MoYoung SDK "restore firmware" handshake on the Goodix bootloader.

Sequence (from com.crrepa.ble.ota.goodix):
  1. read 350 KB from flash 0x40000 and locate "ble_app_band"
  2. extract the 40-byte img_info at [pos - 28 : pos + 12] and 24-byte boot_info_t at img_info[4:28]
  3. send boot_info_t to 0x01000000 (frame type 0x26, len 0x18)
  4. send shutdown (frame type 0x02) -> watch reboots into normal firmware
"""

import asyncio

from bleak import BleakClient, BleakScanner

ADDR = "F6:68:60:26:19:32"
NTFY = "a6ed0402-d344-460a-8075-b9e8ec90d71b"
WRITE = "a6ed0403-d344-460a-8075-b9e8ec90d71b"

DUMP = r"D:\voxx-watch\mcu_dump\full_flash_1M.bin"
FLAG = b"ble_app_band"


def checksum(data: bytes) -> bytes:
    return (sum(data) & 0xFFFF).to_bytes(2, "little")


def boot_info_frame(img_info: bytes) -> bytes:
    """Write 24-byte boot_info_t (img_info[4:28]) to flash 0x01000000 via 0x26."""
    boot24 = img_info[4:28]
    body = bytearray([0x26, 0x00, 0x1F, 0x00, 0x00]) + (0x01000000).to_bytes(4, "little") + (24).to_bytes(2, "little")
    body += boot24
    return b"\x44\x47" + bytes(body) + checksum(body)


def start_info_frame(img_info: bytes) -> bytes:
    """Write 40-byte img_info_t to flash 0x01000040 via 0x26."""
    body = bytearray([0x26, 0x00, 0x2F, 0x00, 0x00]) + (0x01000040).to_bytes(4, "little") + (40).to_bytes(2, "little")
    body += img_info
    return b"\x44\x47" + bytes(body) + checksum(body)


SHUTDOWN = bytes([0x44, 0x47, 0x02, 0x00, 0x00, 0x00, 0x02, 0x00])


async def main() -> None:
    d = open(DUMP, "rb").read()
    pos = d.find(FLAG, 0x40000)  # SDK searches the region read from 0x40000
    if pos < 0 or pos < 28:
        raise SystemExit("boot flag not found")
    img_info = d[pos - 28:pos + 12]
    if img_info[:2] != b"DG":
        raise SystemExit(f"unexpected img_info header: {img_info[:4].hex()}")
    print("img_info @", hex(pos - 28), ":", img_info.hex())
    print("boot24   :", img_info[4:28].hex())

    dev = await BleakScanner.find_device_by_address(ADDR, timeout=40.0)
    if not dev:
        raise SystemExit("ble_dfu device not found")
    print("found:", dev)

    async with BleakClient(dev, timeout=25.0) as client:
        replies = asyncio.Queue()

        def on_notify(_s, data: bytearray) -> None:
            print("  <-", data.hex())
            replies.put_nowait(bytes(data))

        await client.start_notify(NTFY, on_notify)

        async def send_wait(name: str, frame: bytes, expect_ack: bool = True) -> bool:
            print(f"SEND {name}: {frame.hex()}")
            await client.write_gatt_char(WRITE, frame, response=False)
            try:
                while True:
                    rep = await asyncio.wait_for(replies.get(), timeout=5.0)
                    if len(rep) == 9 and rep[0] == 0x44 and rep[1] == 0x47:
                        ok = rep[6] == 1
                        print(f"  ack {name}: {'OK' if ok else 'FAIL'}")
                        return ok
            except asyncio.TimeoutError:
                print(f"  no ack for {name}")
                return False

        if not await send_wait("boot_info", boot_info_frame(img_info)):
            print("boot info rejected - aborting before shutdown")
            await client.stop_notify(NTFY)
            return
        print("SEND shutdown:", SHUTDOWN.hex())
        await client.write_gatt_char(WRITE, SHUTDOWN, response=False)
        await asyncio.sleep(3.0)
        try:
            await client.stop_notify(NTFY)
        except Exception:
            pass

    print("done - check the watch")


if __name__ == "__main__":
    asyncio.run(main())
