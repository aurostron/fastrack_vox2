# Hardware overview

The watch is two independent computers plus a big external flash.

```
                 USB (data + charge)
                        |
                 +------+-------+
                 |  AC6956A     |   JieLi BR23
                 |  audio SoC   |   512 KB flash
                 |  BT calls,   |   Classic BT: FT_Vox2_07DC
                 |  MP3, tones  |
                 +------+-------+
                        | UART
                 +------+-------+
                 |  GR551x      |   Goodix, ARM Cortex-M4F
                 |  main MCU    |   1 MB internal flash
                 |  OS, UI, BLE |   8 MB external QSPI
                 +------+-------+
                        |
                 display, touch, sensors, motor
```

## Main MCU - Goodix GR551x

- ARM Cortex-M4F with the Goodix BLE stack.
- Internal flash holds the bootloader, app info and the watch OS.
- External QSPI NOR flash holds UI assets, fonts, watchface slots and user data.
- Identified from the Goodix OTA service `a6ed0401-d344-460a-8075-b9e8ec90d71b`
  and Goodix BLE-stack strings inside the firmware.

### Internal flash layout (1 MB)

| Range | Content |
| --- | --- |
| `0x00000-0x0003F` | padding (`FF`) |
| `0x00040-0x0005B` | app info (`img_info`, 40 B) |
| `0x0005C` | `ble_app_band` boot flag |
| `0x00060-0x65E2F` | application code and data |
| `0x65E30-0x65E4B` | image info copy |
| `0x65E4C` | `ble_app_band` boot flag copy |
| `0x70000-0xFFFFF` | erased (`FF`) |

The application image (`ble_app_band.bin`) is 409,136 bytes with
`check_sum = 0x028B4331`.

### External QSPI (8 MB, memory-mapped at `0x01000000`)

| Area | Content |
| --- | --- |
| `0x01102000` | watchface slot 7 + device config (screen bounds, BLE name, version, partition table) |
| `0x01122000` | font metrics table (11-byte big-endian glyph entries) |
| `0x0117F000` | 2-bpp font bitmaps (ASCII starts here) |
| `0x012Dxxxx` | font table end |
| `0x01300000-0x015FFFFF` | UI graphics, icons and animations (`0x2108` RLE) |
| `0x01700000-0x0173FFFF` | empty scratch area |

The full partition table sits in the device config at `0x01102104` and the
complete dump is `firmware/main-mcu/qspi_flash_7M.bin`.

## Audio SoC - JieLi AC6956A (BR23)

- Handles Bluetooth audio, phone calls and local MP3 playback.
- Its own 512 KB flash is exposed over USB as a mass-storage device
  (`USB\VID_4C4A&PID_4155`, "BR23 UDISK USB Device") and has a UBOOT mode.
- Contains the Bluetooth stack, audio codecs and the tone/WAV resources.
- Talks to the main MCU over UART (`app_drv_AC6956_rcv.c` in the MCU firmware).

## BLE services seen on the main MCU

| Service | Notes |
| --- | --- |
| `0x1800` GAP | device name `FT_Vox2_F668` |
| `0x180A` Device Info | `2A27` = `GR240DHL1.9`, `2A28` = `MOY-HEO5-1.1.4`, `2A29` = `MOYOUNG-V2` |
| `0x180F` Battery | `2A19` battery level |
| `0x180D` Heart Rate | `2A37` notify |
| `0xFEEA` MoYoung control | `FEE1..FEE6` (ctrl write, notify, bulk data) |
| `0xFEE7` WeChat / Tencent | `FEC9`, `FEA1`, `FEA2` |

The DFU bootloader exposes a different GATT: `ble_dfu` with the Goodix OTA
service `a6ed0401-...` (notify `a6ed0402`, write `a6ed0403`, control `a6ed0404`).

## Addresses

| Thing | Value |
| --- | --- |
| BLE MAC | `F6:68:60:26:19:32` |
| Classic BT MAC | `5B:19:36:D8:07:DC` |
