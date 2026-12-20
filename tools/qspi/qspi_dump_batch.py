"""Safe multi-range read-only QSPI dumper for Fastrack Reflex Vox 2.0 (GR551x).

Connects once (entering ble_dfu via feea20066300 if needed), dumps one or more
(addr, kb, outfile) ranges via 0x21 Read Flash with live throughput metrics,
and in finally: ALWAYS restores the verified 24-byte boot_info_t at 0x01000000
and sends 0x02 Shutdown to reboot cleanly back into normal OS.

Usage:
  python qspi_dump_batch.py ADDR:KB:OUTFILE [ADDR:KB:OUTFILE ...]
Example:
  python qspi_dump_batch.py 0x01102000:4:mcu_re/qspi_cfg_01102000.bin
"""

import asyncio
import os
import sys
import time

from bleak import BleakClient

from goodix_dump import NTFY as DFU_NTFY, WRITE as DFU_WRITE, Reader
from goodix_restore import DUMP as FULL_1M, FLAG
from qspi_probe import ensure_dfu_device, read_block, restore_and_exit


async def dump_ranges(specs: list[tuple[int, int, str]]) -> None:
    d = open(FULL_1M, "rb").read()
    pos = d.find(FLAG, 0x40000)
    img_info = d[pos - 28 : pos + 12]
    assert img_info[:2] == b"DG"

    total_kb = sum(kb for _, kb, _ in specs)
    print(f"Planned read-only dump: {len(specs)} range(s), {total_kb} KB total.")

    dev = await ensure_dfu_device()
    async with BleakClient(
        dev, timeout=25.0, winrt={"use_cached_services": False}
    ) as client:
        reader = Reader()
        await client.start_notify(DFU_NTFY, reader.on_notify)
        t0 = time.monotonic()
        done_kb = 0
        try:
            for start_addr, kb, outfile in specs:
                os.makedirs(os.path.dirname(os.path.abspath(outfile)), exist_ok=True)
                buf = bytearray(b"\xff" * (kb * 1024))
                good = 0
                rt0 = time.monotonic()
                for idx in range(kb):
                    blk = await read_block(client, reader, start_addr + idx * 1024)
                    if blk is not None:
                        buf[idx * 1024 : idx * 1024 + len(blk)] = blk
                        good += 1
                    done_kb += 1
                    if (idx + 1) % 16 == 0 or (idx + 1) == kb:
                        dt = max(0.001, time.monotonic() - t0)
                        rate = done_kb / dt
                        eta = (total_kb - done_kb) / max(0.01, rate)
                        print(
                            f"  [{outfile}] {idx+1}/{kb} KB "
                            f"(global {done_kb}/{total_kb} KB, {rate:.1f} KB/s, ETA {eta:.0f}s)",
                            flush=True,
                        )
                with open(outfile, "wb") as f:
                    f.write(buf)
                print(
                    f"SAVED {outfile}: {good}/{kb} KB OK "
                    f"in {time.monotonic() - rt0:.1f}s",
                    flush=True,
                )
        finally:
            await restore_and_exit(client, reader, img_info)
            try:
                await client.stop_notify(DFU_NTFY)
            except Exception:
                pass


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    specs = []
    for arg in sys.argv[1:]:
        addr_s, kb_s, out = arg.split(":", 2)
        specs.append((int(addr_s, 0), int(kb_s), out))
    asyncio.run(dump_ranges(specs))


if __name__ == "__main__":
    main()
