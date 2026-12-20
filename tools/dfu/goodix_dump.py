"""Dump the main MCU application flash from the Goodix GR551x DFU bootloader.

Read-only: sends the SDK's read-flash command (BleRestoreWriteFormatter.getReadFlashCmd)
350 times (1 KB each, flash offset 0x40000..0x97800) and reassembles the replies.
Nothing is written to the watch.

Usage: python goodix_dump.py [outfile]
"""

import asyncio
import os
import sys

from bleak import BleakClient, BleakScanner

ADDR = "F6:68:60:26:19:32"
NTFY = "a6ed0402-d344-460a-8075-b9e8ec90d71b"
WRITE = "a6ed0403-d344-460a-8075-b9e8ec90d71b"

BASE_ADDR = 0x1000000  # GR551x memory-mapped flash
START_KB = 256        # SDK reads from (index + 256) KB -> offset 0x40000
BLOCKS = 350          # allFlashBytes = 358400 = 350 * 1024
BLOCK_SIZE = 1024


def read_cmd(index: int, start_off: int = 0x40000) -> bytes:
    """Replicates BleRestoreWriteFormatter.getReadFlashCmd(index), offset by start_off."""
    buf = bytearray(15)
    buf[0] = 0x44  # 'D'
    buf[1] = 0x47  # 'G'
    buf[2] = 0x21
    buf[3] = 0x00
    buf[4] = 0x07
    buf[5] = 0x00
    buf[6] = 0x00
    addr = BASE_ADDR + start_off + index * BLOCK_SIZE
    buf[7:11] = addr.to_bytes(4, "little")
    buf[11] = 0x00
    buf[12] = 0x04
    chk = sum(buf[2:13]) & 0xFFFF
    buf[13] = chk & 0xFF
    buf[14] = (chk >> 8) & 0xFF
    return bytes(buf)


class Reader:
    def __init__(self):
        self.buf = None
        self.total = 0
        self.got = 0
        self.done = asyncio.Event()
        self.last_data = None

    def on_notify(self, _s, data: bytearray):
        data = bytes(data)
        if self.buf is None:
            if len(data) < 2 or data[0] != 0x44 or data[1] != 0x47:
                return
            if data[6] != 0:
                if len(data) == 9:  # ack for a sent command
                    self.last_data = b""
                    self.done.set()
                    return
                length = data[11] | (data[12] << 8)
                self.total = length + 15
                self.buf = bytearray(self.total)
                self.got = 0
            else:
                if len(data) == 9:
                    self.last_data = None
                    self.done.set()
                return
        take = min(len(data), self.total - self.got)
        self.buf[self.got:self.got + take] = data[:take]
        self.got += take
        if self.got >= self.total:
            frame = bytes(self.buf)
            self.buf = None
            # verify checksum like checkRecevieBytes()
            s = sum(frame[2:-2]) & 0xFFFF
            ok = (s & 0xFF) == frame[-2] and ((s >> 8) & 0xFF) == frame[-1]
            if not ok:
                print("  ! bad checksum, ignoring frame")
                self.done.set()
                return
            length = frame[11] | (frame[12] << 8)
            self.last_data = frame[13:13 + length]
            self.done.set()


async def main() -> None:
    out = sys.argv[1] if len(sys.argv) > 1 else r"D:\voxx-watch\mcu_dump\app_region.bin"
    start_off = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x40000
    blocks = int(sys.argv[3]) if len(sys.argv) > 3 else BLOCKS
    os.makedirs(os.path.dirname(out), exist_ok=True)

    dev = await BleakScanner.find_device_by_address(ADDR, timeout=40.0)
    if not dev:
        raise SystemExit("ble_dfu device not found")
    print("found:", dev, f"| range 0x{start_off:X} + {blocks} KB")

    image = bytearray(b"\xff" * (blocks * BLOCK_SIZE))
    ok = bytearray(blocks)
    async with BleakClient(dev, timeout=25.0) as client:
        print("connected, MTU", client.mtu_size)
        reader = Reader()
        await client.start_notify(NTFY, reader.on_notify)

        for idx in range(blocks):
            for attempt in range(3):
                reader.done.clear()
                reader.last_data = None
                await client.write_gatt_char(WRITE, read_cmd(idx, start_off), response=False)
                try:
                    await asyncio.wait_for(reader.done.wait(), timeout=4.0)
                except asyncio.TimeoutError:
                    continue
                if reader.last_data is None:
                    continue
                data = reader.last_data
                image[idx * BLOCK_SIZE:idx * BLOCK_SIZE + len(data)] = data
                ok[idx] = 1
                break
            if idx % 64 == 0:
                print(f"  ... {idx}/{blocks} KB", flush=True)

        await client.stop_notify(NTFY)
        open(out, "wb").write(image)
        good = sum(ok)
        print(f"saved {out}: {len(image)} bytes, {good}/{blocks} blocks read")
        if good < blocks:
            missing = [i for i in range(blocks) if not ok[i]]
            print(f"  unreadable blocks: {len(missing)} (first: {missing[:5]})")

    flag = b"ble_app_band"
    pos = image.find(flag)
    print("boot flag:", flag, "at flash", hex(start_off + pos) if pos >= 0 else "NOT FOUND")
    nz = sum(1 for b in image if b)
    print(f"non-zero bytes: {nz}/{len(image)}")


if __name__ == "__main__":
    asyncio.run(main())
