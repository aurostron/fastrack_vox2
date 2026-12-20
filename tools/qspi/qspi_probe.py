"""Safe read-only QSPI probe & dumper for Fastrack Reflex Vox 2.0 (GR551x).

Sequence:
  1. Connect to FT_Vox2_F668 (or ble_dfu if already in DFU) over BLE.
  2. If in normal OS (0xFEE2 present), send 0x63 00 to enter ROM ble_dfu.
  3. Run read-only 0x21 flash reads on requested QSPI addresses (e.g.,
     0x01102000 Watchface slot 7, 0x01122000 Font header, 0x01481900 Icon).
  4. In finally: ALWAYS restore the verified 24-byte boot_info_t at 0x01000000
     from full_flash_1M.bin, verify via 0x21, and send 0x02 Shutdown to reboot
     back into normal OS.

Usage:
  python qspi_probe.py --probe
  python qspi_probe.py --dump 0x01300000 512 mcu_re/qspi_icons_0x130.bin
"""

import argparse
import asyncio
import os
import struct
import sys

from bleak import BleakClient, BleakScanner

from goodix_dump import NTFY as DFU_NTFY, WRITE as DFU_WRITE, Reader
from goodix_restore import (
    ADDR,
    DUMP as FULL_1M,
    FLAG,
    SHUTDOWN,
    boot_info_frame,
    checksum,
)
from watch_send import CTRL as OS_CTRL, NTFY as OS_NTFY

DFU_SVC = "a6ed0401-d344-460a-8075-b9e8ec90d71b"
OS_SVC = "0000feea-0000-1000-8000-00805f9b34fb"
ENTER_DFU_CMD = bytes.fromhex("feea20066300")


def dfu_read_cmd(abs_addr: int, length: int = 1024) -> bytes:
    """Build 0x21 Read Flash frame for absolute XIP address (e.g. 0x01122000)."""
    body = (
        bytearray([0x21, 0x00, 0x07, 0x00, 0x00])
        + abs_addr.to_bytes(4, "little")
        + length.to_bytes(2, "little")
    )
    return b"\x44\x47" + bytes(body) + checksum(bytes(body))


async def ensure_dfu_device() -> object:
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=20.0)
    if not dev:
        raise SystemExit(
            f"Watch {ADDR} not found over BLE. Turn off phone Bluetooth and wake the watch."
        )

    async with BleakClient(
        dev, timeout=20.0, winrt={"use_cached_services": False}
    ) as client:
        uuids = {s.uuid.lower() for s in client.services}
        if DFU_SVC in uuids:
            print("Watch already in ble_dfu.")
            return dev
        if OS_SVC not in uuids:
            raise SystemExit(f"Unexpected GATT services: {sorted(uuids)}")
        print("Watch in normal OS -> sending feea20066300 to enter ble_dfu...")
        try:
            await client.start_notify(OS_NTFY, lambda *_: None)
            await client.write_gatt_char(OS_CTRL, ENTER_DFU_CMD, response=False)
        except Exception as e:
            print("  (write/disconnect notice:", e, ")")
        await asyncio.sleep(2.5)

    print("Scanning for ble_dfu...")
    dfu_dev = await BleakScanner.find_device_by_address(ADDR, timeout=30.0)
    if not dfu_dev:
        raise SystemExit("ble_dfu did not appear after 0x63 00!")
    return dfu_dev


async def read_block(client: BleakClient, reader: Reader, abs_addr: int) -> bytes | None:
    for _ in range(3):
        reader.done.clear()
        reader.last_data = None
        await client.write_gatt_char(DFU_WRITE, dfu_read_cmd(abs_addr, 1024), response=False)
        try:
            await asyncio.wait_for(reader.done.wait(), timeout=4.0)
        except asyncio.TimeoutError:
            continue
        if reader.last_data is not None and len(reader.last_data) > 0:
            return reader.last_data
        if reader.last_data == b"":
            # ACK/NACK with 0 payload
            return None
    return None


async def restore_and_exit(client: BleakClient, reader: Reader, img_info: bytes) -> None:
    """Restore verified 24-byte boot_info_t at 0x01000000, verify, and reboot."""
    boot24 = img_info[4:28]
    reader.done.clear()
    reader.last_data = None
    print("Restoring boot_info_t to 0x01000000...")
    await client.write_gatt_char(DFU_WRITE, boot_info_frame(img_info), response=False)
    try:
        await asyncio.wait_for(reader.done.wait(), timeout=5.0)
    except asyncio.TimeoutError:
        print("  ! timeout waiting for boot_info ack")
        return
    if reader.last_data is None:
        print("  ! boot_info ack returned FAIL! Not sending shutdown.")
        return

    verify = await read_block(client, reader, 0x01000000)
    if not verify or verify[:24] != boot24 or verify[0x40:0x68] != img_info:
        print("  ! boot_info verification FAILED! Not sending shutdown.")
        return
    print("  boot_info_t verified byte-for-byte! Sending Shutdown (0x02)...")
    await client.write_gatt_char(DFU_WRITE, SHUTDOWN, response=False)
    await asyncio.sleep(2.5)
    print("  Shutdown sent; watch should now boot back into normal OS.")


async def run_probe() -> None:
    d = open(FULL_1M, "rb").read()
    pos = d.find(FLAG, 0x40000)
    img_info = d[pos - 28 : pos + 12]
    assert img_info[:2] == b"DG"

    dev = await ensure_dfu_device()
    os.makedirs(r"D:\voxx-watch\mcu_re", exist_ok=True)
    async with BleakClient(
        dev, timeout=25.0, winrt={"use_cached_services": False}
    ) as client:
        reader = Reader()
        await client.start_notify(DFU_NTFY, reader.on_notify)
        try:
            targets = [
                (0x01102000, "watchface_slot7"),
                (0x01122000, "font_header"),
                (0x01481900, "weather_icon_page"),
            ]
            for addr, label in targets:
                blk = await read_block(client, reader, addr)
                if blk is None:
                    print(f"PROBE {label} ({addr:#010x}): REJECTED / EMPTY")
                else:
                    out = rf"D:\voxx-watch\mcu_re\probe_{addr:08x}.bin"
                    open(out, "wb").write(blk)
                    ff_cnt = blk.count(0xFF)
                    print(
                        f"PROBE {label} ({addr:#010x}): OK {len(blk)} B "
                        f"(0xFF={ff_cnt}) head={blk[:24].hex()}"
                    )
                    if addr == 0x01481900 and len(blk) >= 0x88:
                        magic = struct.unpack_from("<H", blk, 0x7E)[0]
                        print(
                            f"  -> offset +0x7e (0x0148197e): magic={magic:#06x} "
                            f"bytes={blk[0x7e:0x96].hex()}"
                        )
        finally:
            await restore_and_exit(client, reader, img_info)
            try:
                await client.stop_notify(DFU_NTFY)
            except Exception:
                pass


async def run_dump(start_addr: int, kb: int, outfile: str) -> None:
    d = open(FULL_1M, "rb").read()
    pos = d.find(FLAG, 0x40000)
    img_info = d[pos - 28 : pos + 12]
    assert img_info[:2] == b"DG"

    dev = await ensure_dfu_device()
    os.makedirs(os.path.dirname(os.path.abspath(outfile)), exist_ok=True)
    buf = bytearray(b"\xff" * (kb * 1024))
    good = 0
    async with BleakClient(
        dev, timeout=25.0, winrt={"use_cached_services": False}
    ) as client:
        reader = Reader()
        await client.start_notify(DFU_NTFY, reader.on_notify)
        try:
            for idx in range(kb):
                blk = await read_block(client, reader, start_addr + idx * 1024)
                if blk is not None:
                    buf[idx * 1024 : idx * 1024 + len(blk)] = blk
                    good += 1
                if idx % 64 == 0:
                    print(f"  ... {idx}/{kb} KB", flush=True)
            open(outfile, "wb").write(buf)
            print(f"Saved {outfile}: {good}/{kb} KB read.")
        finally:
            await restore_and_exit(client, reader, img_info)
            try:
                await client.stop_notify(DFU_NTFY)
            except Exception:
                pass


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true", help="Read 3 QSPI sample blocks and exit")
    ap.add_argument("--dump", nargs=3, metavar=("HEX_ADDR", "KB", "OUTFILE"))
    args = ap.parse_args()
    if args.dump:
        asyncio.run(run_dump(int(args.dump[0], 0), int(args.dump[1]), args.dump[2]))
    else:
        asyncio.run(run_probe())


if __name__ == "__main__":
    main()
