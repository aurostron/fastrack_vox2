# Project history

Session-by-session record of the work, in order. Newer sessions at the bottom.

## Phase 1 - audio SoC and first BLE work

**Session 1 - identification and firmware dump**
The watch enumerated over USB as a JieLi mass-storage device (`BR23 UDISK`).
Explored the FAT volume and dumped the full 512 KB flash.

**Session 2 - name-change plan**
Verified the JieLi tooling and documentation, confirmed how `write` erases
before writing, and wrote the first version of the modding guide.

**Session 3 - decryption and Bluetooth-name patch**
Decrypted the `sdfile` root (`key = 0xFFFF`) and the app area (`chip_key = 0xB165`),
validated all CRCs, patched the Classic BT name, flashed it and verified.

**Session 4 - audio extraction, main MCU identified**
Extracted all tone/WAV resources with exact CRCs. Found that the BLE side is a
separate `MOYOUNG-V2` device - the main smartwatch MCU - not the audio SoC.

**Session 5 - OTA API and display-time discovery**
Probed the MoYoung OTA endpoints (read-only) and found the display-time opcode
(`0x7D` set, `0x8D` query).

**Session 6 - first live setting write**
`setDisplayTime(180)` succeeded over BLE. Pulled the companion APK over Wi-Fi ADB.

**Session 7 - post-reset recovery**
After a factory reset, re-entered the audio SoC UBOOT, read the live VM area, and
re-applied the Bluetooth name.

**Session 8 - custom watchfaces**
Built and uploaded animated (`0xF7`) and tap-to-change (`0xF6`) watchfaces with
ACK-paced BLE transfers.

**Session 9 - `0xFEEA` protocol and GATT RE**
Inventoried the GATT services and probed a curated list of read-only query
opcodes; 24 answered. Uploaded a custom analog-veil watchface.

## Phase 2 - audio SoC analysis

**Session 10 - BR23 app strings**
Decrypted `app.bin` and `cfg_tool.bin` in memory and mined capability strings.

**Session 11 - structured BR23 OS RE**
Extracted clean, CRC-verified analysis copies and began structured static RE.

**Session 12 - playback EQ retune**
Located both 848-byte EQ configs, redesigned the playback EQ (less treble, more
bass), simulated the response, patched, flashed sector `0x70000` and verified by
read-back.

## Phase 3 - protocol and main MCU

**Session 13 - full opcode map from the official SDK**
Decompiled `crpblelib` from `moyoung_ble_plugin` and mapped 107 command opcodes
plus 80 response/event opcodes.

**Session 14 - PC to watch sender**
`watch_send.py` with named presets and raw frames; verified with a live MAC query.

**Session 15 - watch as a PC input**
Captured watch button events (`0x62`, payload `00`/`ff` = press/release) and built
a PC controller with a remappable action map.

**Session 16 - OS RE feasibility research**
Checked the OTA API, the phone app cache and BLE read paths.

**Session 17 - wide research, platform ID**
Read the `0x5A` version strings: platform `MOYOUNG-V2`, firmware `MOY-HEO5-1.1.4`,
UI/hardware `GR240DHL1.9`, FS `V1.1`. Confirmed the installed app is the correct
Fastrack Smart World app.

**Session 18 - main MCU identified, full flash dumped**
The watch entered the Goodix DFU mode (`ble_dfu`, OTA service `a6ed0401-...`).
Found the SDK's read-flash command and dumped the full 1 MB internal flash.

**Session 19 - flash layout and DFU protocol experiments**
Mapped the layout (`0x0-0x70000` used), tested Get Info, Program End, system
config read and the restore handshake.

**Session 20 - static RE recovery**
Disassembled the bootloader, located the DFU callback table, and fixed the
boot-info offsets. Restoring the 24-byte boot info at `0x01000000` let the device
reboot back to the application.

**Session 21 - clean RE architecture**
Extracted `ble_app_band.bin` (409,136 B) plus image info, mapped the command
dispatcher (`0x63`), the QSPI pointers and the `app_view` widget tables.

**Session 22 - QSPI formats and UI directory**
Decoded the `0x2108` RLE format, the anti-aliased 2-bpp font engine, the `g_views`
screen table, and confirmed the unified 8 MB XIP flash.

**Session 23 - live QSPI probe**
Read three QSPI regions over the DFU read command and confirmed the layout.

**Session 24 - full 7 MB QSPI dump**
Backed up all 7,168 KB and decoded 528 RLE icons, 94 ASCII glyphs, 32,026 font
glyphs and 25+ digit sprite tables.

**Session 25 - DM Sans font build**
Built DM Sans Regular/Medium replacements matching the firmware renderer, with
side-by-side previews. No flash writes.

**Session 26 - verified QSPI writes and a live font flash**
Proved the QSPI write path on an empty scratch sector, then flashed
`DM Sans Bold_19`. Follow-up analysis showed `font_init()` validates the stock
`'!'` glyph magic at `0x0117F000`, so that header must be preserved; a
magic-safe build was prepared.

## Current state

| Area | Status |
| --- | --- |
| BLE protocol | complete map, both directions |
| Main MCU firmware | full 1 MB + 7 MB QSPI backups saved |
| OS architecture | UI, fonts, storage, BLE and command paths mapped |
| Fonts | DM Sans pipeline working; magic-safe variant staged |
| Audio SoC | decrypted, app and audio resources extracted |
| EQ | retuned and verified |

See [recovery.md](recovery.md) for the DFU and hardware recovery reference.
