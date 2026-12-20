# AGENTS.md - working in this repository

Orientation for AI coding agents. Humans: see [README.md](README.md).

## What this repository is

A curated, public-safe snapshot of a Fastrack Vox 2 smartwatch reverse
engineering project. It contains documentation, extracted firmware images,
fonts and Python tooling - not the user's private workspace.

## Ground rules

1. **Read before writing.** Firmware writes can break the device. Every write
   path in `tools/` has a matching backup and verification step - keep it that way.
2. **Backups first.** The known-good images live in `firmware/`. Never modify
   them in place; work on copies.
3. **Verify every write.** Read back and compare, or do not claim success.
4. **Prefer read-only probing.** `0x21` (read flash) is safe; unknown opcodes are not.
5. **Do not add secrets, personal data or third-party app binaries.** `.gitignore`
   already excludes the usual offenders, but check.
6. **No license is granted for this repository.** Do not add a LICENSE file.
7. Documentation style: simple English, short sections, tables over prose,
   no emoji spam.

## Where things are

| You want | Go to |
| --- | --- |
| Device facts, GATT, memory map | `docs/hardware.md` |
| Every BLE opcode (both directions) | `docs/ble_opcodes.md` |
| OS internals: UI, fonts, storage | `docs/os_architecture.md` |
| How to mod safely | `docs/modding_guide.md` |
| DFU protocol / recovery | `docs/recovery.md` |
| What was already done | `docs/history.md` |
| Binary inventory + hashes | `firmware/README.md` |

## Key protocol facts

- Transport: BLE service `0xFEEA`; write `0xFEE2` / `0xFEE5` / `0xFEE6`, notify `0xFEE3`.
- Frame: `FE EA <flag> <len> <op> <payload...>`, where `len = payload + 5`,
  `flag = 0x20` normally (`0x10` at MTU 20, high length bits for long frames).
- Requests and responses share the opcode space.
- Device address: `F6:68:60:26:19:32` (see `tools/ble/*.py`).

## DFU protocol facts

- DFU device advertises as `ble_dfu` with service `a6ed0401-d344-460a-8075-b9e8ec90d71b`
  (Goodix GR551x OTA profile). Notify `a6ed0402`, write `a6ed0403`, control `a6ed0404`.
- Frame: `44 47 <type LE16> <len LE16> <data> <checksum LE16>` (sum of type, len, data).
- `0x21` = read flash (1 KB blocks); `0x26` = boot-info read/write; `0x02` = shutdown.
- The 16-bit sum and little-endian fields are implemented in `tools/dfu/*.py`.

## Common tasks

- **Rebuild the EQ patch**: `python tools/eq/build_eq_patch.py` (self-checks CRCs).
- **Dump QSPI**: `python tools/qspi/qspi_dump_batch.py`.
- **Decode a font/icon**: `python tools/font/asset_codec.py --help`.
- **Send a command**: `python tools/ble/watch_send.py list`.

## Environment

- Windows, Python 3.10+ with `bleak`, `crcmod`, `numpy`, `scipy`, `pillow`, `pyautogui`.
- The watch must be awake and not connected to a phone while the PC holds the BLE link.
- Set `$env:PYTHONIOENCODING='utf-8'` in PowerShell before running the tools.

## If you extend the BLE map

Document new opcodes in `docs/ble_opcodes.md` with: opcode, direction, payload
layout, response, meaning, source (SDK / probe) and verification status.
