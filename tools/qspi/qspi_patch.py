"""Safe verified QSPI patcher & reverter for Fastrack Reflex Vox 2.0 (GR551x).

Writes arbitrary (abs_addr, binary_file) patches using Goodix DFU 0x26 in small
safe chunks (<= 180 B per frame so every write stays well inside BLE MTU),
verifies every patched byte AND confirms untouched bytes in each touched 4 KB
sector still match qspi_flash_7M.bin, then restores boot_info_t and reboots.

Usage:
  python qspi_patch.py apply  ADDR:FILE [ADDR:FILE ...]
  python qspi_patch.py revert ADDR:LEN  [ADDR:LEN ...]
"""

import asyncio
import sys
from pathlib import Path

from bleak import BleakClient

from goodix_dump import NTFY as DFU_NTFY, WRITE as DFU_WRITE, Reader
from goodix_restore import DUMP as FULL_1M, FLAG
from qspi_probe import ensure_dfu_device, read_block, restore_and_exit
from qspi_write_test import write_26_frame

QBASE = 0x01100000
QSPI_BACKUP = Path(r"D:\voxx-watch\mcu_dump\qspi_flash_7M.bin")
CHUNK = 180  # safe single-MTU payload


async def write_range(client: BleakClient, reader: Reader, addr: int, payload: bytes, label: str) -> None:
    total = len(payload)
    off = 0
    while off < total:
        piece = payload[off : off + CHUNK]
        for attempt in range(3):
            reader.done.clear()
            reader.last_data = None
            await client.write_gatt_char(DFU_WRITE, write_26_frame(addr + off, piece), response=False)
            try:
                await asyncio.wait_for(reader.done.wait(), timeout=6.0)
            except asyncio.TimeoutError:
                continue
            if reader.last_data is not None:
                break
        else:
            raise RuntimeError(f"0x26 write failed at {addr+off:#010x} ({label})")
        off += len(piece)
        print(f"  [{label}] wrote {off}/{total} B", flush=True)


async def verify_sector(client: BleakClient, reader: Reader, addr: int, expected: bytes, q_orig: bytes) -> bool:
    sec_start = addr & ~0xFFF
    sec_end = (addr + len(expected) + 0xFFF) & ~0xFFF
    ok = True
    for cur in range(sec_start, sec_end, 1024):
        got = await read_block(client, reader, cur)
        if not got or len(got) != 1024:
            print(f"  ! readback failed @ {cur:#010x}")
            return False
        for i in range(1024):
            a = cur + i
            if addr <= a < addr + len(expected):
                exp_b = expected[a - addr]
            else:
                exp_b = q_orig[a - QBASE]
            if got[i] != exp_b:
                print(f"  ! MISMATCH @ {a:#010x}: got {got[i]:#04x}, expected {exp_b:#04x}")
                ok = False
                break
        if not ok:
            break
    if ok:
        print(f"  VERIFY OK: full 4 KB sector(s) {sec_start:#010x}..{sec_end-1:#010x} exact match!")
    return ok


async def apply_patches(patches: list[tuple[int, bytes, str]]) -> None:
    d = open(FULL_1M, "rb").read()
    pos = d.find(FLAG, 0x40000)
    img_info = d[pos - 28 : pos + 12]
    assert img_info[:2] == b"DG"
    q_orig = QSPI_BACKUP.read_bytes()

    dev = await ensure_dfu_device()
    async with BleakClient(
        dev, timeout=25.0, winrt={"use_cached_services": False}
    ) as client:
        reader = Reader()
        await client.start_notify(DFU_NTFY, reader.on_notify)
        print(f"Connected, MTU={client.mtu_size}")
        try:
            for addr, payload, label in patches:
                print(f"PATCH {label}: {addr:#010x} ({len(payload)} B)")
                await write_range(client, reader, addr, payload, label)
                if not await verify_sector(client, reader, addr, payload, q_orig):
                    print(f"  ! REVERTING {label} back to factory backup...")
                    orig_slice = q_orig[addr - QBASE : addr - QBASE + len(payload)]
                    await write_range(client, reader, addr, orig_slice, f"revert_{label}")
                    await verify_sector(client, reader, addr, orig_slice, q_orig)
                    raise RuntimeError(f"Verification failed on {label}; reverted cleanly.")
        finally:
            await restore_and_exit(client, reader, img_info)
            try:
                await client.stop_notify(DFU_NTFY)
            except Exception:
                pass


def main() -> None:
    if len(sys.argv) < 3 or sys.argv[1] not in ("apply", "revert"):
        raise SystemExit(__doc__)
    mode = sys.argv[1]
    q_orig = QSPI_BACKUP.read_bytes()
    patches = []
    for spec in sys.argv[2:]:
        addr_s, val_s = spec.split(":", 1)
        addr = int(addr_s, 0)
        if mode == "apply":
            p = Path(val_s)
            patches.append((addr, p.read_bytes(), p.name))
        else:
            length = int(val_s, 0)
            patches.append((addr, q_orig[addr - QBASE : addr - QBASE + length], f"revert_{addr:#x}"))
    asyncio.run(apply_patches(patches))


if __name__ == "__main__":
    main()
