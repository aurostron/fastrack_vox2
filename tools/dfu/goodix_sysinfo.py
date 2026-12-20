"""Read the Goodix System Configuration Area (0x01000000..0x01002000) over the DFU frame protocol.

Read-only. Frame (type 0x27): 44 47 27 00 <len LE> 00 <addr LE> <rdlen LE> <checksum LE>
Response: 44 47 27 00 <len LE> 01 <op> <addr LE> <rdlen LE> <data...> <checksum LE>
"""

import asyncio
import sys

from bleak import BleakClient, BleakScanner

ADDR = "F6:68:60:26:19:32"
NTFY = "a6ed0402-d344-460a-8075-b9e8ec90d71b"
WRITE = "a6ed0403-d344-460a-8075-b9e8ec90d71b"

BASE = 0x01000000
TOTAL = 0x2000
CHUNK = 0x400


def frame(ftype: int, data: bytes) -> bytes:
    body = bytes([ftype & 0xFF, ftype >> 8]) + len(data).to_bytes(2, "little") + data
    return b"\x44\x47" + body + (sum(body) & 0xFFFF).to_bytes(2, "little")


class Frames:
    def __init__(self):
        self.buf = None
        self.total = 0
        self.got = 0
        self.queue = asyncio.Queue()

    def on_notify(self, _s, data: bytearray):
        data = bytes(data)
        if self.buf is None:
            if len(data) < 6 or data[0] != 0x44 or data[1] != 0x47:
                return
            length = data[4] | (data[5] << 8)
            self.total = 6 + length + 2
            self.buf = bytearray(self.total)
            self.got = 0
        take = min(len(data), self.total - self.got)
        self.buf[self.got:self.got + take] = data[:take]
        self.got += take
        if self.got >= self.total:
            fr = bytes(self.buf)
            self.buf = None
            self.queue.put_nowait(fr)


async def main() -> None:
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=40.0)
    if not dev:
        raise SystemExit("ble_dfu device not found")
    print("found:", dev)

    out = bytearray()
    async with BleakClient(dev, timeout=25.0) as client:
        fr = Frames()
        await client.start_notify(NTFY, fr.on_notify)

        addr = BASE
        while addr < BASE + TOTAL:
            rd = min(CHUNK, BASE + TOTAL - addr)
            cmd = frame(0x27, b"\x00" + addr.to_bytes(4, "little") + rd.to_bytes(2, "little"))
            print(f"SEND read 0x{addr:08X} len 0x{rd:X}")
            await client.write_gatt_char(WRITE, cmd, response=False)
            try:
                reply = await asyncio.wait_for(fr.queue.get(), timeout=5.0)
            except asyncio.TimeoutError:
                print("  (no reply)")
                break
            data_len = reply[4] | (reply[5] << 8)
            payload = reply[6:6 + data_len]
            ok = payload[0] if payload else 0
            op = payload[1] if len(payload) > 1 else 0
            rlen = int.from_bytes(payload[6:8], "little") if len(payload) >= 8 else 0
            content = payload[8:8 + rlen]
            print(f"  <- resp={ok} op=0x{op:02X} len=0x{rlen:X} content={content[:32].hex()}{'...' if len(content) > 32 else ''}")
            out += content
            addr += rd
            if ok != 1:
                break

        await client.stop_notify(NTFY)

    path = r"D:\voxx-watch\mcu_dump\sys_config.bin"
    open(path, "wb").write(out)
    print("saved", path, len(out), "bytes")


if __name__ == "__main__":
    asyncio.run(main())
