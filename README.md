# Fastrack Vox 2 (FT_Vox2_F668) - Reverse Engineering Notes

```
        .-""""""""-.
      .'  .------.  '.
     /   /        \   \
    |   |  FT_Vox2 |   |
    |   |  _F668   |   |
     \   \        /   /
      '.  '------'  .'
        '-........-'
   MOYOUNG-V2 :: MOY-HEO5-1.1.4
```

A public, human-readable record of reverse engineering a Fastrack Vox 2 smartwatch:
the BLE protocol, the main MCU firmware, the external QSPI content, the audio SoC,
fonts, watchfaces, and the modding tooling around all of it.

Everything here was obtained from a device we own, mostly over standard,
read-only interfaces. The goal is documentation good enough that another person
(or agent) can pick this up without repeating the work.

## Device at a glance

| Item | Value |
| --- | --- |
| Product | Fastrack Vox 2 / Reflex Vox 2.0 |
| BLE name | `FT_Vox2_F668` |
| Manufacturer string | `MOYOUNG-V2` |
| Firmware | `MOY-HEO5-1.1.4` |
| UI / hardware string | `GR240DHL1.9` |
| Display | 240 x 286 TFT |
| Main MCU | Goodix GR551x (ARM Cortex-M4F), 1 MB internal flash + 8 MB external QSPI |
| Audio / BT SoC | JieLi AC6956A (BR23), 512 KB flash |
| BLE address | `F6:68:60:26:19:32` |
| Classic BT (audio) | `FT_Vox2_07DC` / `5B:19:36:D8:07:DC` |
| Companion app | Fastrack Smart World (`com.titan.fastrack.reflex`) |

The watch is really two computers: the Goodix MCU runs the OS, UI, sensors,
BLE and display; the JieLi AC6956A handles Bluetooth audio, calls and MP3
playback, and talks to the MCU over UART.

## Repository map

```
fastrack_vox2/
├── README.md                  this file (start here)
├── AGENTS.md                  orientation for AI agents
├── docs/
│   ├── hardware.md            the two SoCs, GATT layout, memory map
│   ├── ble_opcodes.md         122-opcode 0xFEEA protocol map
│   ├── os_architecture.md     main MCU OS internals (UI, fonts, storage)
│   ├── modding_guide.md       step-by-step modding guide (name, EQ, faces)
│   ├── recovery.md            DFU protocol + recovery reference
│   ├── history.md             project timeline, session by session
│   └── sources.md             every reference and link used
├── firmware/
│   ├── README.md              what each binary is + SHA-256
│   ├── main-mcu/              GR551x full flash, app image, QSPI backup
│   ├── audio-soc-ac6956/      BR23 dump, decrypted image, config, audio
│   └── eq/                   retuned EQ configs + design data
├── fonts/                     DM Sans TTFs + built 2-bpp glyph data
├── images/                    decoded fonts, icons, digit tables
└── tools/
    ├── ble/                   talk to the watch over BLE
    ├── dfu/                   Goodix DFU / flash read-write
    ├── qspi/                  QSPI dump / patch / write test
    ├── eq/                    EQ patch builder
    └── font/                  font format codec + DM Sans builders
```

## Progress

```
BLE protocol map          [██████████] 100%   122 opcodes, both directions
Main MCU firmware         [██████████] 100%   1 MB flash + 7 MB QSPI saved
QSPI asset dump           [██████████] 100%   7168/7168 KB verified
OS architecture           [███████░░░]  70%   UI, fonts, storage, BLE mapped
Font replacement          [████████░░]  85%   DM Sans built; magic-safe variant staged
Watchface format          [██████████] 100%   custom static, animated, tap faces
Audio SoC (BR23) RE       [███████░░░]  70%   decrypted, app + audio extracted
Audio EQ tuning           [██████████] 100%   retuned, flashed, verified
PC <-> watch tooling      [█████████░]  90%   sender, listener, PC control
Recovery tooling          [████████░░]  85%   DFU read/write/restore mapped
Modding guide             [██████████] 100%   documented end to end
```

## Documentation index (humans)

1. [docs/hardware.md](docs/hardware.md) - what is inside, how the pieces connect.
2. [docs/ble_opcodes.md](docs/ble_opcodes.md) - the complete BLE opcode map.
3. [docs/os_architecture.md](docs/os_architecture.md) - how the main MCU OS works.
4. [docs/modding_guide.md](docs/modding_guide.md) - what you can change and how.
5. [docs/recovery.md](docs/recovery.md) - DFU protocol and recovery reference.
6. [docs/history.md](docs/history.md) - how the project got here.
7. [docs/sources.md](docs/sources.md) - references and links.

Agents should read [AGENTS.md](AGENTS.md) first.

## Tooling

All tools are plain Python (3.10+) unless noted.

| Tool | What it does |
| --- | --- |
| `tools/ble/watch_send.py` | send named or raw commands to the watch |
| `tools/ble/watch_remote.py` | listen to watch events and decode them |
| `tools/ble/watch_pc_control.py` | map watch events to PC keys / mouse / media |
| `tools/ble/scan_feea.py` | safe read-only probe of known query opcodes |
| `tools/ble/set_display_time.py` / `sync_time.py` | simple settings helpers |
| `tools/dfu/goodix_dump.py` | read arbitrary flash ranges from the DFU bootloader |
| `tools/dfu/goodix_cmd.py` | send raw Goodix `DG` frames |
| `tools/dfu/goodix_restore.py` | restore boot info handshake |
| `tools/qspi/qspi_dump_batch.py` | dump the external QSPI flash |
| `tools/qspi/qspi_patch.py` | patch QSPI sectors with verification and revert |
| `tools/eq/build_eq_patch.py` | build and verify an EQ patch |
| `tools/font/asset_codec.py` | decode/encode `0x2108` RLE graphics and 2-bpp fonts |

## Method and provenance

- Firmware was read from the device over its own documented interfaces.
- The BLE protocol was mapped from the official MoYoung SDK (`crpblelib`) plus live probing.
- The main MCU OS was analysed statically (strings, disassembly, symbol reconstruction).
- Nothing in this repo was obtained from another person's device or from a paid service.

See [docs/history.md](docs/history.md) for details and [docs/sources.md](docs/sources.md) for the upstream material.

## Safety

Modding firmware can make a device stop booting. Keep a full backup before
writing anything, verify every write, and only patch regions you understand.
The recovery notes in [docs/recovery.md](docs/recovery.md) explain the DFU
protocol and how to restore a device.

## References

- MoYoung: <https://moyoung.com/>
- MoYoung BLE plugin (pub.dev): <https://pub.dev/packages/moyoung_ble_plugin>
- Gadgetbridge MoYoung protocol notes: <https://gadgetbridge.org/internals/specifics/moyoung-protocol>
- Goodix GR551x DFU documentation: <https://www.goodix.com/en/docview/GR551x%20DFU%20Application%20Note?objectId=62&objectType=document&version=228>
- JieLi UBOOT tool: <https://github.com/jielitech/jl-uboot-tool>

Full list in [docs/sources.md](docs/sources.md).
