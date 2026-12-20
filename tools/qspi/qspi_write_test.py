"""Safe QSPI write-path test on the verified-empty scratch sector 0x01700000.

Tests whether ble_dfu command 0x26 (read-modify-erase-write, verified working on
internal flash 0x01000000) also writes to upper QSPI flash (0x01700000), which is
completely empty (all 0xFF) in qspi_flash_7M.bin. Immediately restores 0x01700000
back to all 0xFF, restores boot_info_t, verifies, and reboots to normal OS.

Usage:
  python qspi_write_test.py
"""

import asyncio

from bleak import BleakClient

from goodix_dump import NTFY as DFU_NTFY, WRITE as DFU_WRITE, Reader
from goodix_restore import DUMP as FULL_1M, FLAG, checksum
from qspi_probe import ensure_dfu_device, read_block, restore_and_exit

SCRATCH_ADDR = 0x01700000
PATTERN = b"VOXX_DM_SANS_OK!"  # 16 bytes


def write_26_frame(abs_addr: int, data: bytes) -> bytes:
    """Build Goodix DFU 0x26 write frame for arbitrary address & payload."""
    pay_len = 7 + len(data)
    body = (
        bytearray([0x26, 0x00])
        + pay_len.to_bytes(2, "little")
        + b"\x00"
        + abs_addr.to_bytes(4, "little")
        + len(data).to_bytes(2, "little")
        + data
    )
    return b"\x44\x47" + bytes(body) + checksum(bytes(body))


async def send_26(client: BleakClient, reader: Reader, addr: int, data: bytes, label: str) -> bool:
    reader.done.clear()
    reader.last_data = None
    frame = write_26_frame(addr, data)
    print(f"SEND {label} ({addr:#010x}, {len(data)} B)...")
    await client.write_gatt_char(DFU_WRITE, frame, response=False)
    try:
        await asyncio.wait_for(reader.done.wait(), timeout=5.0)
    except asyncio.TimeoutError:
        print(f"  ! timeout on {label}")
        return False
    ok = reader.last_data is not None
    print(f"  ack {label}: {'OK' if ok else 'REJECTED'}")
    return ok


async def main() -> None:
    d = open(FULL_1M, "rb").read()
    pos = d.find(FLAG, 0x40000)
    img_info = d[pos - 28 : pos + 12]
    assert img_info[:2] == b"DG"

    dev = await ensure_dfu_device()
    async with BleakClient(
        dev, timeout=25.0, winrt={"use_cached_services": False}
    ) as client:
        reader = Reader()
        await client.start_notify(DFU_NTFY, reader.on_notify)
        try:
            # 1. Confirm scratch sector is currently all 0xFF
            before = await read_block(client, reader, SCRATCH_ADDR)
            if not before or before[:16] != b"\xff" * 16:
                print(f"ABORT: {SCRATCH_ADDR:#010x} is not erased: {before[:16].hex() if before else None}")
                return
            print(f"PRECHECK OK: {SCRATCH_ADDR:#010x} is all 0xFF.")

            # 2. Try writing 16-byte pattern
            if await send_26(client, reader, SCRATCH_ADDR, PATTERN, "pattern"):
                after = await read_block(client, reader, SCRATCH_ADDR)
                match = bool(after and after[:16] == PATTERN)
                print(f"VERIFY write: {'EXACT MATCH!' if match else 'MISMATCH'} -> {after[:16] if after else None}")
                # 3. Revert back to all 0xFF
                if await send_26(client, reader, SCRATCH_ADDR, b"\xff" * 16, "revert_ff"):
                    reverted = await read_block(client, reader, SCRATCH_ADDR)
                    print(f"VERIFY revert: {'ALL 0xFF OK' if reverted and reverted[:16] == b'\xff'*16 else 'CHECK!'}")
            else:
                print("0x26 rejected on upper QSPI -> we'll use 0x23/0x24/0x25 or OTA/app write path instead.")
        finally:
            await restore_and_exit(client, reader, img_info)
            try:
                await client.stop_notify(DFU_NTFY)
            except Exception:
                pass


if __name__ == "__main__":
    asyncio.run(main())
