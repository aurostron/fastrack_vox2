# Recovery reference

What to do if a firmware or asset write goes wrong and the watch stops booting.
Keep the backups in `firmware/` safe - they are the way back.

## 1. Recognise the state

| Symptom | Likely state | Channel |
| --- | --- | --- |
| Black screen, no BLE name, but `FT_Vox2_07DC` audio still connects | main MCU stuck / in DFU | BLE `ble_dfu` if advertised |
| Advertises `ble_dfu` on `F6:68:60:26:19:32` | Goodix DFU bootloader | BLE |
| No BLE at all, no USB device | MCU hung or powered off | hardware (SWD / UART) |
| USB shows "BR23 UDISK" | audio SoC only | UBOOT over USB |

## 2. Goodix DFU over BLE

The bootloader advertises `ble_dfu` with:

| Characteristic | UUID | Use |
| --- | --- | --- |
| OTA notify | `a6ed0402-d344-460a-8075-b9e8ec90d71b` | responses |
| OTA write | `a6ed0403-d344-460a-8075-b9e8ec90d71b` | commands |
| OTA control | `a6ed0404-d344-460a-8075-b9e8ec90d71b` | control |

Frame format (Goodix DFU, "DG"):

```
44 47 <type LE16> <data-length LE16> <data...> <checksum LE16>
```

`checksum` is the 16-bit sum of the type, length and data bytes.

| Type | Command | Notes |
| --- | --- | --- |
| `0x0001` | Get Info | chip, flash and RAM info |
| `0x0021` | Read Flash | 1 KB block; address `0x01000000 + offset` |
| `0x0023` | Program Start | image info + fast-mode flag |
| `0x0024` | Program Flash | write up to 1 KB to an address |
| `0x0025` | Program End | reset flag; runs the app after programming |
| `0x0026` | Boot info | read/write the 24-byte boot info |
| `0x0027` | System config | read/update the system configuration area |
| `0x0041` | DFU mode set | dual-bank or single-bank |
| `0x0042` | Firmware info get | app info area |

### Verified procedures

- **Full flash dump** (read-only): `python tools/dfu/goodix_dump.py out.bin <start_offset> <blocks>`
- **Boot info restore** (when the boot info at `0x01000000` is missing, the ROM
  bootloader stays in `ble_dfu`): `python tools/dfu/goodix_restore.py`.
  The image info is the 40 bytes at `[boot_flag - 28 : boot_flag + 12]`.
- **Leave DFU after restoring**: `python tools/dfu/goodix_exit.py`
  (sends `44 47 02 00 00 00 02 00`; the device acknowledges and reboots).

## 3. Repairing the QSPI content over BLE

Once the watch runs `ble_dfu`, the whole 8 MB QSPI flash is reachable through
the same `0x21`/`0x26` commands. `tools/qspi/qspi_patch.py` writes with full
4 KB sector verification and supports a one-line revert:

```
python tools/qspi/qspi_patch.py revert 0x01122000:1056 0x0117F000:2843
```

## 4. Hardware recovery (when BLE is not available)

The GR551x exposes SWD on `GPIO_0` (`SWCLK`) and `GPIO_1` (`SWDIO`), and the ROM
bootloader also supports UART download on the same pins (`TX = GPIO_1`,
`RX = GPIO_0`, `RTS = CHIP_EN`). Both need the watch opened.

- Use **3.3 V logic only**. Never connect 5 V or the adapter's VCC to the watch.
- **GProgrammer** (Windows) supports SWD with a J-Link and UART with a
  USB-to-TTL adapter.
- Connect, then reset the chip (pull `CHIP_EN` low, or power-cycle) to catch the
  ROM bootloader.
- Erasing the sector at `0x01000000` (boot info) makes the ROM bootloader stay
  in `ble_dfu`, after which the BLE tools above work again.
- Alternatively, write the stock font magic at QSPI `0x0117F000`:
  `3c 3c 3c 3c 3c 3c 3c 3c 3c 2c 00 28 7d 3c`.

## 5. Safety rules

1. Back up before writing (both `full_flash_1M.bin` and `qspi_flash_7M.bin`).
2. Read back and compare every write.
3. Patch only regions you understand.
4. Keep the stock `'!'` glyph header intact when replacing fonts - the firmware
   checks it during `font_init()`.
