# Fastrack Voxx 2.0 (FT_Vox2_F668) — Bluetooth Name Change & Modding Guide

A complete, human- and agent-readable guide for changing the watch's Bluetooth name to **"Auro's Vox"** (the shorter fallback; "Auro's Fastrack" is the longer preferred alternative), plus an inventory of other possible modifications. It covers: device identification, all sources found, current state, a step-by-step process, extra precautions (no-brick + revert), and the locations of all tools.

---

## 1. Device identification

- Vendor: VID_4C4A = Zhuhai JieLi Technology Co., Ltd. (USB vendor "JieLi").
- Watch model: Fastrack Voxx 2.0 (FT_Vox2_F668); chip family: JieLi BR23 (AC695N / AC635N series).
- Normal (UDISK/PC) mode: USB\VID_4C4A&PID_4155 ("BR23 UDISK USB Device"), disk "BR23 UDISK", volume `E:` (FAT16, ~480 MB).
- Boot-ROM download (UBOOT1.00) mode: USB\VID_4C4A&PID_2342 ("BR23 UBOOT1.00").
- The watch's PC-mode (UDISK) firmware does not answer the JieLi loader upgrade protocol directly; a probe switches it into UBOOT1.00 mode.

## 2. Sources (all researched, all verified reachable)

- jielie docs home: https://kagaimiq.github.io/jielie/
- Data formats overview (sdfile, BANKCB, Tone index, SDK config, BR17 firmware, New Firmware Format): https://kagaimiq.github.io/jielie/datafmt/
- SDK config format (bt_cfg.bin): https://kagaimiq.github.io/jielie/datafmt/sdkcfg.html
  - bt_cfg.bin layout: `2: CRC16 of the rest`, `2: Size of the file (including this field and the CRC16 field before)` (should be 0x2B0 = 688 for AC690N), `1: Count of the device names` (range 1~20), then count × 32-byte device name fields (so a name can hold up to 31 chars; AC692N name fields carry a CRC16 of the remaining bytes).
- BR17 firmware format: https://kagaimiq.github.io/jielie/datafmt/br17-fw.html
- New firmware format: https://kagaimiq.github.io/jielie/datafmt/newfw.html
- BR23 chip docs: https://kagaimiq.github.io/jielie/chips/br23/
- jl-uboot-tool repo (README lists BR23 as "Working"): https://github.com/kagaimiq/jl-uboot-tool
- jl-misctools repo: https://github.com/kagaimiq/jl-misctools
- JieLi firmware upgrade doc (PC mode device-name config, UDISK/BR23 mentions): https://doc.zh-jieli.com/Tools/zh-cn/firmware_tools/download/firmware_upgrade/detail.html
- JL Studio docs (cfg_tool.bin etc.): https://doc.zh-jieli.com/JLStudio/zh-cn/master/index.html
- JieLi package manager: https://pkgman.jieliapp.com

## 3. Tool locations

- jl-uboot-tool install (extracted): `C:\Users\bapum\AppData\Local\Temp\opencode\jl-uboot-tool-main`
  - `jluboottool.py` — CLI / interactive shell (`read`, `write`, `reset`, `exit`, ...)
  - `jldevfind.py` — enumerate JieLi devices
  - `jltech/` — loader protocol, flash I/O, cipher helpers
  - `scsiio/` — Windows SCSI passthrough (IOCTL_SCSI_PASS_THROUGH)
  - `data/` — chips.yaml, usb-loaders.yaml, uart-loaders.yaml, loader blobs (under `data\loaderblobs`)
- Probe script: `C:\Users\bapum\AppData\Local\Temp\opencode\jl_probe.py` (sends INQUIRY, then GET_ONLINE_DEVICE opcode 0xFC0A via SCSI passthrough on `\\.\E:`; switches UDISK → UBOOT1.00)
- Other temp helper scripts: `ble_scan.py`, `ble_scan2.py`, `classic_scan.ps1`, `analyze_fw.py`, `analyze_fw2.py`, `analyze_fw3.py`, `analyze_fw4.py`, `analyze_fw5.py`, `raw_open_test.py`, `scsi_open_test.py`, `linkcheck.ps1`
- Tool zip (if reinstall needed): `C:\Users\bapum\AppData\Local\Temp\opencode\jl-uboot-tool.zip`
- Project folder: `D:\voxx-watch\` (firmware_full_512K.bin, walkthrough.md, MODING_GUIDE.md)

## 4. Current state (as of 2026-12-19, post-patch)

- **Bluetooth name patch APPLIED and CONFIRMED**: Classic BT (`5B:19:36:D8:07:DC`) now advertises as **`Auro's Fastrack`** (15 chars, confirmed via Windows Classic BT scan).
- Watch was reset from UBOOT1.00 back to normal application mode (`reset 1` timed out with WinError 121 as expected; replug to re-enumerate as UDISK).
- UDISK → UBOOT1.00 entry verified repeatable (the probe re-enters UBOOT1.00 reliably).
- Full 512 KB flash backup saved: `D:\voxx-watch\firmware_full_512K.bin`
  (SHA-256 `B3E6824F474509EFEAAFB27CAACA38C0CBB0E6EC9D4F499A44D0DFD3843710D5`).
- Live pre-patch backups saved: `D:\voxx-watch\sector_74000_orig.bin` (4 KB) and `D:\voxx-watch\vm_72000_live_16K.bin` (16 KB).
- Patched & verified sector saved: `D:\voxx-watch\patch_sector_74000.bin` and `D:\voxx-watch\verify_sector_74000.bin` (SHA-256 `2F728ED49AEBB0B66CCEBBFA1EB6716F4FF28FBB918B6DBE5BD232BD2EDDFD91`, exact match).
- Chip info (via UBOOT): chip key `0xB165`; online device ID `0xCD6013`; type `0x03` (SPI NOR flash on SPI0); flash 512 KB (4 Mbit).
- **2026-12-20 EQ retune applied**: section 4 (`普通音频EQ`) of both `eq_cfg_hw.bin` and `eq_cfg_hw1.bin` replaced with a warm curve (global 0 dB, bass ~flat 63–250 Hz, treble cut; max −0.435 dB). See Section 10.
- **2026-12-20 BLE opcode map**: the full `0xFEEA` protocol opcode set (122 opcodes) was reconstructed from the official MoYoung SDK and documented in `D:\voxx-watch\BLE_OPCODES.md`. See Section 11.
- **Verified flash layout & decryption** (correction to earlier notes):
  - `0x00000–0x00FFF`: empty (`0xFF`).
  - `0x01000–0x02FFF`: `sdfile` root (`uboot.boot`, `isd_config.ini`), encrypted with `jl_enc_cipher(key=0xFFFF)`.
  - `0x03000–0x0311F`: `app_area_head`, SFC-encrypted with `chip_key = 0xB165` (`key = 0xB165 ^ ((off - 0x3000) >> 2)` per 32-byte aligned block).
  - `0x03120–0x06BA57`: `app.bin` (428,344 B, decrypted CRC `0x06E4` exact match) — `AC695N_soundbox` BT audio/calling/local-MP3 coprocessor firmware (no UI/display/font code).
  - `0x06BA58–0x06BDE7`: `cfg_tool.bin` (912 B, decrypted CRC `0x9A76` exact match, 13/13 records OK) — `id=0x65` holds SDK fallback `HNAUDIO` + `AC695X_2..20` in 32-byte slots; `id=0x66` is `FF..FF`.
  - `0x06BDE8–0x071FFF`: tone resources + playback EQ configs (`eq_cfg_hw.bin` @ `0x70988`, `eq_cfg_hw1.bin` @ `0x70CF8`; see Section 10).
  - `0x072000–0x07DFFF`: `VM` (48 KB append-only log, header `55 AA AA 55` at `0x72000`, contiguous across `0x73000` and `0x74000`, free `0xFF` tail after last record).
  - `0x07E000–0x07EFFF`: `BTIF` (`id=0x66`, len 6, CRC `0x33`, MAC `DC 07 D8 36 19 5B` = `5B:19:36:D8:07:DC`, matching `07DC` in the original name).
  - `0x07F000–0x07FFFF`: `key_mac` (empty).
- **VM record format (verified 295/295 pre-patch, 296/296 post-patch, 0 bad CRCs)**:
  - `[crc8:1][id:1][(len << 4) | flags:2 LE][payload:len]`, where `crc8 = jl_crc16(payload) & 0xFF` (CRC16-CCITT, poly `0x1021`, init `0x0000`).
  - Original `id=0x65` (`CFG_BT_NAME`) at `0x72398`: `81 65 C0 00` + `FT_Vox2_07DC` (len 12, no NUL, CRC `0x81`).
  - Note: after the Session 1 reboot, the watch had appended one record (`id=0x47`, 36 B at `0x74608..0x7462B`), moving the live VM tail to `0x7462C`.
  - Applied patch at `0x7462C..0x7463E`: `64 65 F0 00` + `Auro's Fastrack` (len 15, no NUL, CRC `0x64` from CRC16 `0x9164`).

## 5. Name decision (updated)

- Original name: `FT_Vox2_07DC` (12 chars) at `0x72398` (record payload at `0x7239C`).
- Requested: **`Auro's Fastrack`** (15 chars); shorter fallback: `Auro's Vox` (10 chars).
- Because `VM` is an append-only log with valid length + CRC headers (and free `0xFF` space after `0x7462C`), we were NOT restricted to the original 12-byte record.
- Decision applied (Option A): appended a new `id=0x65` record for **`Auro's Fastrack`** (15 bytes, CRC `0x64`) at the live VM tail `0x7462C` in sector `0x74000`, leaving `0x72398` untouched.
- Note: **never** edit VM payload bytes without updating byte `[0]` (`crc8 = jl_crc16(payload) & 0xFF`) — an invalid CRC causes the firmware to ignore the record and likely fall back to `HNAUDIO` from `cfg_tool.bin`.

## 6. Step-by-step process

Phase 0 — Safety prep (do this first)
1. Verify the backup:
   `Get-FileHash D:\voxx-watch\firmware_full_512K.bin -Algorithm SHA256`
   (expect `B3E6824F474509EFEAAFB27CAACA38C0CBB0E6EC9D4F499A44D0DFD3843710D5`).
2. Sector backup of the config area (if not already done), while in UBOOT mode:
   `cd C:\Users\bapum\AppData\Local\Temp\opencode\jl-uboot-tool-main`
   `python jluboottool.py --device '<volumepath>' "read 0x72000 0x1000 D:\voxx-watch\sector_72000_orig.bin"`
3. Note the current enumeration (Get-PnpDevice / Get-Volume).

Phase 1 — Enter UBOOT mode (if not already in it)
1. Ensure the watch is in UDISK mode: replug the USB cable if needed; check for "BR23 UDISK USB Device" (VID_4C4A&PID_4155) and the `E:` volume.
2. Run the probe (watch must be in UDISK mode):
   `python "C:\Users\bapum\AppData\Local\Temp\opencode\jl_probe.py"`
3. The watch switches to "BR23 UBOOT1.00" (VID_4C4A&PID_2342). Find the device path:
   `cd C:\Users\bapum\AppData\Local\Temp\opencode\jl-uboot-tool-main; python jldevfind.py`
   (e.g. `\\.\HardDiskVolume7` — the exact volume path may vary; use the printed path).

Phase 2 — Dump the flash (read-only)
```
cd C:\Users\bapum\AppData\Local\Temp\opencode\jl-uboot-tool-main
python jluboottool.py --device '<volumepath>' "read 0 0x80000 D:\voxx-watch\firmware_full_512K.bin"
```
- The loader auto-installs ("The Loader has been successfully installed"); the chip reports chip key `0xB165`, online device ID `0xCD6013`, type `0x03` (SPI NOR flash on SPI0).
- 512 KB dump produced. (Already done in the session.)

Phase 3 — Prepare the patched VM sector (ACTUAL APPLIED METHOD)
> **Warning:** Do NOT patch `0x7239C` without updating its CRC byte at `0x72398` (the earlier draft omitted this — invalid CRC falls back to `HNAUDIO`). Always read the **live** sector `0x74000` first because the watch appends VM records on boot.

1. Read live `0x74000` (4 KB) to `D:\voxx-watch\sector_74000_orig.bin` and find the first `0xFF` tail after parsing every VM record (`[crc8:1][id:1][(len<<4)|flags:2 LE][payload:len]`). In this session the live tail was `0x7462C` (one `id=0x47` record was appended at `0x74608` after Session 1).
2. Append `id=0x65` (`CFG_BT_NAME`) with `crc8 = jl_crc16(name) & 0xFF`:
```python
import struct, sys
sys.path.insert(0, r"C:\Users\bapum\AppData\Local\Temp\opencode\jl-uboot-tool-main")
from jltech.crc import jl_crc16

live = bytearray(open(r"D:\voxx-watch\sector_74000_orig.bin", "rb").read())
off = 0x62C  # live VM tail (0x7462C - 0x74000)
assert all(b == 0xFF for b in live[off:])
name = b"Auro's Fastrack"
rec = struct.pack("<BBH", jl_crc16(name) & 0xFF, 0x65, len(name) << 4) + name
live[off:off+len(rec)] = rec
open(r"D:\voxx-watch\patch_sector_74000.bin", "wb").write(live)
```
3. Verify offline: diff vs `sector_74000_orig.bin` must be strictly the 19 appended bytes (`0x62C..0x63E`), and re-parsing the full VM must report 0 CRC errors with the last `id=0x65` record = `b"Auro's Fastrack"`.

Phase 4 — Write the patched sector back to the watch
The tool's `write <address> <file>` **erases** `[address, address+len(file))` first, then writes the file. So the file must contain the complete 4 KB sector:
```
python jluboottool.py --device '<volumepath>' "write 0x74000 D:\voxx-watch\patch_sector_74000.bin"
```

Phase 5 — Verify the write
```
python jluboottool.py --device '<volumepath>' "read 0x74000 0x1000 D:\voxx-watch\verify_sector_74000.bin"
```
Compare `verify_sector_74000.bin` SHA-256 with `patch_sector_74000.bin` (matched: `2F728ED49AEBB0B66CCEBBFA1EB6716F4FF28FBB918B6DBE5BD232BD2EDDFD91`).

Phase 6 — Reset to application mode
```
cd C:\Users\bapum\AppData\Local\Temp\opencode\jl-uboot-tool-main
python jluboottool.py --device '<volumepath>' "reset 1"
```
- If the command times out, replug the watch (replug re-enumerates in application mode).
- The watch should reboot into the application (UDISK) mode.

Phase 7 — Verify the name
1. Replug / confirm enumeration back to "BR23 UDISK USB Device" and the `E:` volume.
2. Pair the watch with a phone (Windows "Add Bluetooth & other devices" or Android Bluetooth) and confirm the advertised Bluetooth name is `Auro's Vox`.
3. Alternatively run a BLE scan with the helper scripts (e.g. `ble_scan.py`) to observe the advertisement name.

### Revert procedure (if anything goes wrong)
1. Re-enter UBOOT mode via the probe (Phase 1).
2. Restore the full backup:
   `python jluboottool.py --device '<volumepath>' "write 0 D:\voxx-watch\firmware_full_512K.bin"`
3. `reset 1` (or replug), then replug.
4. Verify the name is back to `FT_Vox2_07DC`.

## 7. Precautions / anti-brick checklist

- Always keep the full backup `D:\voxx-watch\firmware_full_512K.bin` (verify its SHA-256 before use).
- Take a sector backup of `0x72000–0x72FFF` before writing (or rely on the full dump).
- The UDISK → UBOOT1.00 entry method was verified repeatable; keep the probe script for re-entry.
- Verify the patched dump offline (diff check) before any write to the watch.
- The tool's `write` erases the target range before writing; the file must contain the complete target range.
- `reset 1` may time out in the tool shell; if so, replug the watch.
- If the watch fails to boot or the name does not change: use the revert procedure (restore the backup via UBOOT write, then `reset 1`).
- Do not unplug the USB cable during a UBOOT write session.

## 8. What else might be possible

- Rename the USB drive label (trivial; UDISK mode).
- Custom wallpapers/watchfaces: the official Fastrack app supports 1 custom watchface from a gallery; the `Pictures` folder on the `E:` drive might also feed a gallery (untested).
- Custom media on the watch: music, videos, ringtones, alarms, notifications by dropping files in the right folders on `E:`.
- Other plaintext config items in the region around `0x72100–0x72400` (the `b4 xx 00 02` markers) if their format can be decoded.
- Alternative flashing path via UART loaders (uart-loaders in the tool's `data` folder, e.g. `br23loader.uart`) with a serial console tool.
- Full BR23 firmware modification IS possible (decrypted with `chip_key = 0xB165` via `jl_enc_cipher`), though note that BR23 runs only the **BT audio/calling/local-MP3 coprocessor** (`AC695N_soundbox`, connected to the main watch MCU over UART).
- Screen timeout / Always-On Display (5–10 min) and UI font customization live on the **separate main smartwatch MCU**, not on the BR23 (and not exposed over USB UDISK/UBOOT). Reaching them would require either capturing/reversing a BLE OTA update or a hardware teardown to access the main MCU's flash/debug pads.

## 9. Open questions

- Whether the watch exposes a separate **BLE** app-sync name (e.g. `FT_Vox2_F668`) on the main smartwatch MCU.
- Which exact main smartwatch MCU sits next to the BR23 (accessible only via BLE OTA analysis or hardware teardown).
- Whether the `Pictures` folder on the FAT volume drives a gallery/watchface on the watch.


## 10. Audio EQ tuning (`eq_cfg_hw.bin` / `eq_cfg_hw1.bin`) — 2026-12-20

The BR23 coprocessor's playback EQ lives in two plaintext 848-byte JLFS resource files inside the SFC-encrypted resource area:
- `mnt/sdfile/res/eq_cfg_hw.bin`: JLFS entry header @ flash `0x70988`, 848-B data @ `0x709A8`.
- `mnt/sdfile/res/eq_cfg_hw1.bin`: JLFS entry header @ `0x70CF8`, 848-B data @ `0x70D18` (ends `0x71068`).

Both paths are referenced in `app.bin`; exact selection logic between `eq_cfg_hw.bin` and `eq_cfg_hw1.bin` is not fully resolved, so both were patched identically. The EQ files are decrypted by `fwunpack_newfw.py` (base `0x1000`, chip key `0xB165`).

### EQ file format (AC695N/BR23, verified against SDK)
- 5-byte file header `02 00 07 02 00` (`02` + `audio_eq_ver={0,7,2,0}`).
- 5 sections, each: 22-byte header + N × 16-byte `eq_seg_info` records; sections 0–3 are 3-band call EQs (`id 0x3000..0x3003`), section 4 (`id 0x3004`, `普通音频EQ`, 20 bands) is the normal/BT/music playback EQ. Section 4 is followed by a 118-byte DRC/limiter block (`crc 0x302d`, id `0x2101`, len `0x70`, 112-byte all-zero payload = inactive) and the file tail with the 5 Chinese section names.
- Section header (22 B): `[0:2] id`, `[2:4] len` (bytes from offset 4 to section end), `[4:6] CRC16`, `[6] type` (1=song, 2=DL call, 3=UL call), `[7] 0x20`, `[8:10] payload_size`, `[10:14] float global_gain (dB)`, `[14:18] u32 seg_num`, `[18:22] u32 enable_mask`.
- CRC: `jl_crc16(section_hdr[6:22] + records)` (does NOT include the DRC block).
- Record (16 B): `<u16 index, u16 iir_type, s32 freq, s32 gain, s32 q>`; `gain` = dB × 2^20 (Q20), `q` = Q × 2^24 (Q24). `iir_type`: 0=HP, 1=LP, 2=PE (band-pass/peaking), 3=HS, 4=LS. HP/LP ignore `gain` (confirmed in AC79 `apps_common_audio_music_eq_config.c`: `design_hp/lp(freq, fs, q)`; PE uses `gain`+`q`). Bands with `freq >= 0.9*Nyquist` become all-pass; unstable bands fall back to all-pass.
- JLFS entry header: 32 B `<H hcrc, H data_crc, I offset=0x20, I size=0x370, B flags=0x82, B resvd, H index, 16s name>`; `data_crc = jl_crc16(848 data bytes)`, `hcrc = jl_crc16(hdr[2:32])`. Both CRCs are over the *decrypted* bytes.
- SFC cipher: `jl_sfc_cipher(buf, off, size, base=0x3000, key=0xB165)` in 32-byte blocks (XOR, self-inverse); region `0x70000..0x71068` = 131 blocks decrypts exactly to `fw_unpack/decrypted.bin`.

### Stock curve vs applied warm curve
Stock `eq_cfg_hw.bin`: global +5.2 dB, heavy bass cut (63 Hz −11.7 dB, 100 Hz −7.4 dB) and a big presence/treble hump (1 kHz +4.4, 2.5 kHz +8.3, 3.15 kHz +8.8, 8 kHz +5.2 dB) — this is the "earphone-y"/thin-bright sound. Stock `eq_cfg_hw1.bin`: global −1.0 dB, near-flat −1 dB mids, bass cut below 100 Hz.

Applied curve (same to section 4 of BOTH files): global 0.0 dB, HP 28 Hz Q0.707, 18 PE bands Q1.0, LP 16 kHz Q0.707. Bass 63–250 Hz within ~1.6 dB of flat; smooth downward tilt: 1 kHz −2.7, 2.5 kHz −4.0, 3.15 kHz −4.4, 8 kHz −6.6, 12.5 kHz −9.4 dB. Max simulated response **−0.435 dB @ 149.7 Hz (44.1 kHz)** / −0.436 dB (48 kHz) → no EQ clipping; stable at both rates. Deltas vs stock `eq_cfg_hw.bin`: +10.1 dB @63 Hz, +8.5 @80 Hz, +6.8 @100 Hz, +3.4 @160 Hz, −3.7 @500 Hz, −7.1 @1 kHz, −13.2 @3.15 kHz, −11.7 @8 kHz. Because the stock +8.8 dB treble peak is removed and global gain drops 5.2 dB, the watch may sound quieter at the same volume — raise the volume as needed.

### Applied patch artifacts
- Build script: `D:\voxx-watch\build_eq_patch.py` (rebuilds, simulates, verifies stability/CRCs/cipher round-trip, writes artifacts).
- Patched EQ files: `D:\voxx-watch\eq_patch\eq_cfg_hw.bin`, `eq_cfg_hw1.bin` (identical, 848 B, SHA-256 `19efdc8c4484e034835eed2a160ac68138fc01bf1296252daa8bdb49d62a28e1`), `eq_design.json`, `firmware_eq_patched_512K.bin`.
- New section-4 CRC `0xfa2d`; JLFS `data_crc` `0x8926` (both), header CRCs `0x47ed` (hw) / `0x55fa` (hw1).
- Only 369 bytes changed, all within `0x70988..0x70F89` (sector `0x70000`). Sector `0x71000` is unchanged.
- Live backups: `sector_70000_orig.bin`, `sector_71000_orig.bin` (both matched the dump). Write artifact: `D:\voxx-watch\patch_sector_70000.bin` (SHA-256 `bdaa4617cd9773dd148a6efb8c0b5324919e2a3fd7a7c1810d19ceeacfc19700`); readback `verify_sector_70000.bin` exact match; `verify_sector_71000.bin` = original. Live decrypted files both equal patched files.
- Applied via UBOOT (`\\.\HardDiskVolume7`) `write 0x70000 ...`, readback, `reset 1` (WinError 121 expected), watch rebooted. Listen test pending.

### Revert EQ only
1. Enter UBOOT mode via `jl_probe.py` (watch in UDISK mode) and `jldevfind.py` to get the volume path.
2. Restore sector `0x70000`: `python jluboottool.py --device '<volumepath>' "write 0x70000 D:\voxx-watch\sector_70000_orig.bin"`, then `reset 1` / replug. (Sector `0x71000` was never modified.) Or restore the full backup `firmware_full_512K.bin`.

### Sources
- AC695N SDK: `cpu/br23/audio_effect/eq_config.c`, `include_lib/media/media_develop/media/application/eq_config.h`, `.../cpu/br23/asm/hw_eq.h`, `audio_eq.h`, `audio_drc.h`.
- AC79 SDK: `apps/common/audio_music/eq_config.c`, `apps_common_audio_music_eq_config.c` (`eq_seg_design` confirms HP/LP ignore gain; PE uses gain+Q; 0.9*Nyquist guard; `eq_stable_check`).
- JieLi EffectTool EQ docs (普通音频EQ = BT/music/linein/FM/PC playback, section index 4; EQ gain > 0 dB clipping warning; AC695N EQ tool 0.7.2.0).

---

Previous session documentation: `D:\voxx-watch\walkthrough.md`

## 11. BLE protocol opcode map (`0xFEEA`) - 2026-12-20

### Deliverable
`D:\voxx-watch\BLE_OPCODES.md` - master table of **122 opcodes** (107 command + 80 response/event, union) for the `MOYOUNG-V2` / `MOY-HEO5-1.1.4` firmware, with frame format, per-opcode command builders, response handlers and callback semantics.

### Sources
- Official SDK: `moyoung_ble_plugin` 1.2.22 (pub.dev) → `crpblelib-1.8.3-0321.aar` → `classes.jar` (1,372 classes), decompiled with CFR 0.152; `com.crrepa.m.a` re-decompiled with jadx 1.5.5.
- Fastrack app APK pulled from the connected phone (`SM-A507FN`) via `adb`.
- Live read-only probe results from Session 9 (24 opcodes answered).

### Frame format (confirmed in `com.crrepa.f.u1`)
```
FE EA <flag> <len> <op> <payload...>
```
- `flag`: `0x20` normal; `0x10` when MTU is 20; high length bits included for frames > 255 bytes.
- `len`: total frame length = payload + 5.
- Control writes to `0xFEE2` (write-no-response), bulk data on `0xFEE6`, responses/events notify on `0xFEE3`.
- Requests and responses share the opcode space (a query `0x29` is answered with `0x29` + payload).

### Highlights
- Device settings: `0x31` sync time, `0x32` sleep sync (the old "heartbeat" `feea200532`), `0x7D`/`0x8D` display time, `0x7F` brightness, `0x94`/`0xA4` battery saving, `0x29` active watchface, `0x39` layout, `0x84` supported watchfaces, `0xF1` BT MAC.
- Watch-originated events: `0x35`/`0x62`/`0x81`/`0x82` find phone, `0x65` call number, `0x67` phone/music keys, `0xB5` SOS, `0xF4` A2DP state.
- `0xBB` is the SDK's generic file-transfer opcode; the watch's watchface upload uses `0x74` + data on `0xFEE6` + `0x19`/`0x29`.
- `0x22` and `0x86` answer on-device but are absent from this SDK version (newer firmware additions).

### Tooling
- `D:\voxx-watch\watch_remote.py` was updated: `ACTION_MAP` is now opcode-keyed and pre-filled with the known events, plus `FRAME_MAP` for exact-frame overrides.
- RE workspace (temporary): `%TEMP%\opencode\watch_ble_re\` with the decompiled SDK, parser scripts (`parse_builders2.py`, `parse_dispatch_sem.py`, `gen_opcode_doc.py`) and the APK.
- D:\voxx-watch\watch_send.py sends commands PC → watch (find, brightness, display time, watchface, camera remote, sync time, raw frames...); see the preset table in BLE_OPCODES.md.
