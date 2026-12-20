# Fastrack Reflex Vox 2.0 — Main MCU (`GR551x` / `ble_app_band`) Static RE Map

Clean baseline established from [full_flash_1M.bin](file:///D:/voxx-watch/mcu_dump/full_flash_1M.bin) (SHA-256 `c610c2caac0d25851469539da0b79a49b5e1eaaa6bcfb2f492cc7d54167b12e5`) and extracted into `D:\voxx-watch\mcu_re\`:
- `mcu_re\ble_app_band.bin`: **409,136 B** (`0x01002000–0x01065E2F`, byte sum `0x028b4331`, SHA-256 prefix `3b74804a80340101`)
- `mcu_re\img_info.bin`: **40 B** (`0x01000040–0x01000067`)

---

## 1. Two-Flash Hardware Layout

### Internal Flash (`0x01000000–0x010FFFFF`, 1 MB)
| Address Range | Size | Contents |
|---|---|---|
| `0x01000000–0x01000017` | 24 B | `boot_info_t` (`bin_size=0x063E30`, `check_sum=0x028b4331`, `load_addr=0x01002000`, `run_addr=0x01002000`, `xqspi_xip_cmd=3`, `flags=0x0744`). ROM bootloader jumps to `0x01002000` only when valid; erased/invalid forces ROM `ble_dfu`. |
| `0x01000040–0x01000067` | 40 B | `img_info_t` (`44 47 01 00` + `boot_info_t` + `"ble_app_band"`). Duplicated at end of firmware `0x01065E30–0x01065E57`. |
| `0x01002000–0x01065E2F` | 409,136 B | `ble_app_band` OS (vector table `SP=0x00840000`, `Reset_Handler=0x01002375`, scatter-copied RAM code at `0x0083xxxx`, FreeRTOS/BLE stack, UI engine, drivers, `2048 Game`). |
| `0x01065E58–0x010FFFFF` | ~616 KB | Erased `0xFF`, except `0x0107E000` (`GDX_NVDS` 8 B header). |

### Unified 8 MB XQSPI Flash (`0x01000000–0x017FFFFF`)
Disassembly of `spi_flash_read` (`0x00835b5e` in SRAM) and `font_init` (`0x0100952c`) confirms there is **one unified 8 MB XIP SPI NOR flash** attached to handle `0x00801f64` (address range checked as `0x01000000 <= addr` and `addr + len <= 0x01000000 + [0x00801f64 + 0x10]`), directly readable by CPU loads (`ldr`) and `spi_flash_read`:
- **`0x01082000–0x01101FFF`**: App OTA staging bank B (written by `0x010194c4` via `spi_flash_write` `0x0101da54` / `spi_flash_erase` `0x0101d9b4`).
- **`0x01102000–0x0110CFFF`**: Watchface custom upload slot 7.
- **`0x0110D000, 0x01117000, 0x01118000, 0x01122000, 0x0117C000, 0x0117F000, 0x012DB000`**: Font partitions (`0x01122000` external font header; `0x0117C000`/`0x0117F000` built-in fallback font).
- **`0x01300000–0x0162BF0C`**: **287+ UI graphic/icon/animation assets** (`0x2108` RLE or raw RGB565BE), used directly by `0x01019774`, `0x0100ea50`, `0x0100f2f2`, and the `0x0104A000` UI view tables.
- **`0x01746000–0x01780000`**: Persistent user/contacts/music/recorder storage (`0x01780000` tail referenced by `0x0100fe62`).

---

## 2. Boot, DFU Entry & Recovery Safety

- **`ble_dfu` lives in GR551x ROM** (not in flash); app code calls ROM helpers directly (`0x6fb68` register DFU command, `0x6faec` send DFU frame, `0x7bf6c`/`0x7bbf4`, etc.).
- **How `feea20066300` entered `ble_dfu`:**
  - `app_cmd_proc_task` (`0x0100825c`) dispatches `0xFEEA` opcodes via high-nibble TBB `@ 0x010192e0`.
  - `0x6X` handler (`0x0103ab44`) routes `0x63` (`0x0103ab74`) into the upload state machine `0x01008cf8` with `type = 1` (OTA firmware).
  - With payload `00` (`size = 0`), `0x01008b64` jumps to `write_boot_and_reset` (`0x01029fe4`), which erases sector `0x01000000`, leaves `boot_info_t` at `0x01000000` as `0xFF`, preserves `0x01000040`, and triggers `NVIC_SystemReset` (`0x835220`) — causing ROM to boot into `ble_dfu`.
- **DFU recovery (`0x44 0x47` frames):**
  - `0x21`: Read internal flash (`0x01000000+`).
  - `0x26`: Read-modify-erase-write SCA/boot header (`[0x00] + addr_le + len_le + data`). Writing the valid 24-byte `boot_info_t` to `0x01000000` restores booting.
  - `0x02`: Shutdown / reboot (`44 47 02 00 00 00 02 00`).
  - Firmware integrity check in `img_info`: plain 32-bit byte sum (`sum(app_bytes) & 0xFFFFFFFF == 0x028b4331`), no cryptographic signature.
- **Safety gate before flashing any OS modification:** Because button hold does not force ROM `ble_dfu`, any crash before BLE initialization would lock out software recovery (requiring battery drain or SWD teardown). Never flash untested early-boot patches without a verified fallback.

---

## 3. UI, Font & Firmware Architecture (`ble_app_band.bin`)

| Address | Module / Role | Notes |
|---|---|---|
| `0x01002374` | `Reset_Handler` | Calls `0x0103a060` (`SystemInit`), `0x01012358` (`__main` scatter copy to `0x0083xxxx` SRAM), `0x01025828` (`main`). |
| `0x0100825c` | `app_cmd_proc_task` | BLE `0xFEEA` command loop (`0x010192d4` high-nibble TBB -> per-group TBBs like `0x0103ab44`, `0x0103c4cc`, `0x01039cc4`). |
| `0x01019484` | DFU callback init | Registers `0x25` (`0x01026dd1`), `0x01` (`0x0101ca95`), `0x02` (`0x0103c0fd`), `0x27` (`0x010260e1`) via `ROM 0x6fb68`. |
| `0x0101b274` | QSPI tag reader | Reads 8-byte `(tag, len)` headers via `spi_flash_read` (`0x0101da34` -> SRAM `0x835b5e`). |
| `0x01041fc8` | `app_drv_tft.c` | TFT `240 × 286` (`480` B/line) scanline blitter via SRAM `0x83356e`, `0x8336b4`, `0x8337d2`, `0x833934`. |
| `0x01042418` | Text/font renderer | 140 callers; calls UTF-8 decoder `0x01041440`, glyph shaper `0x01010940`, font descriptor `0x01036d40`. |
| `0x0104A000–0x0104DFFF` | `app_view` UI tables | Screen descriptors with widget rectangles, QSPI icon pointers (`0x0148xxxx`), draw (`0x01028xxx`) and touch (`0x01035xxx`/`0x01036xxx`) callbacks. |
| `0x0104E000–0x0105BFFF` | Multi-language strings | Menu titles, alerts, `2048 Game` UI strings (`0x01053244`). |

---

## 4. Decoded UI Graphic, Font & Screen Engine Formats

### A. QSPI Graphic / Icon Format (`sram_code_00832678.bin`: `0x008334ec–0x00833934`)
Implemented in [asset_codec.py](file:///D:/voxx-watch/mcu_re/asset_codec.py):
- **RGB565 Byte Order:** Framebuffer & QSPI store **big-endian RGB565** (`0x00833962` executes `rev16` on the C color-key argument before comparing pixels).
- **Raw Uncompressed (`w < 30` or header `!= 0x2108`):** Plain row-major `uint16_be` pixels (`w * h * 2` bytes).
- **RLE Compressed (`uint16_le[0] == 0x2108`, checked at `0x00833552`):**
  - `[0x00..0x01]`: `0x2108` magic (`08 21`).
  - `[0x02..0x02 + 2*H - 1]`: `H` `uint16_le` end-of-line offsets relative to image start (`0x00833530` uses `start[0] = 2 + 2*H` cached in `0x008047c4`, then `start[y] = line_end[y-1]`).
  - Payload per row: sequence of 3-byte runs `(uint16_le raw_rgb565be, uint8_t repeat_count)`, decoded into `28px` (`0x1c`) TFT slices (`0x008336b4`) or full rects (`0x008337d2` / `0x00833934`).

### B. Anti-Aliased 2-bpp Font Format (`0x0100952c`, `0x01040b94`, `0x0101353c`, `0x01025208`)
- **Font Header (`0x01122000`, big-endian):**
  - `+0x00` (`u16 BE`): `hdr_size` (`<= 0x30`; if `0`, falls back to built-in font at `0x0117c000` / `0x0117f000`). Metric table starts at `0x01122000 + hdr_size`.
  - `+0x02..+0x03`: `font_type`, `font_height` (`20`, `28`, `30`, or `32`).
  - `+0x04..+0x0F`: `num_ranges`, `line_height`, `baseline`, `max_advance`, `unk_0c`, `max_glyph_bytes` (copied up to `0x248` = 584 B into `0x00827558 + 0x28`).
  - `+0x10..+0x1F`: 4 `u32 BE` offsets relative to `0x01118000` (`+0x14` -> 2-bpp glyph bitmap blob).
- **Unicode Mapping (`0x01040b94`):** ASCII `0x20..0x80` maps directly to `cp - 0x20 + 1`; higher codepoints binary-search the 6-byte `(start_cp, count, base_glyph)` range table at `0x010482e4`.
- **11-Byte Metric Entry (`0x0101353c`) & 2-bpp Decoder (`0x01025208`):** 24-bit BE bitmap offset (`+0..2`), 16-bit BE field (`+3..4`), `w` (`+5`), `h` (`+6`), `int8 x_off` (`+7`), `advance/bearing` (`+8..10`). Two bits per pixel (MSB first) index the 4-byte alpha LUT `[0x00, 0x55, 0xAA, 0xFF]` at `0x010482d8` before alpha blending (`0x01025050`).

### C. `app_view` Screen & Widget Architecture (`0x0081b46c` & `0x0104A000–0x0104DFFF`)
- **`g_views[]` (`0x0081b46c`):** Master screen registry (populated across `0x0100a61c–0x0100b8b0`), **20-byte (`0x14`) stride** (`104` active view slots decoded up to index `131`):
  - `+0x00 (u16)` `view_id`, `+0x02 (u16)` `timeout/flags`, `+0x04 (u32)` `handler_block*`, `+0x08 (u32)` `enter_fn`, `+0x0c (u32)` `draw_fn` (invoked per `28px` slice by `screen_redraw` `0x0104358c`), `+0x10..0x11` state/dirty flags.
- **Selected Mapped Screens (`g_views`):** `[0]` Weather, `[1]` Watchface (`0x01032aa5`), `[2]` Fitness/Steps/Calories, `[3]` Sleep, `[13]` Breathe, `[14]/[24]` Scan to pair, `[15]` Alarm, `[16]/[27]` Timer, `[17]` Stopwatch, `[18]/[43]` 2048 Game, `[19]` AI Voice, `[22]` Brightness, `[25]` Reset, `[26]` Power Off, `[29]/[120]` Theater Mode, `[37]` Contacts, `[39]` DND, `[41]` Recent Calls, `[51]` Find Phone, `[57]/[58]/[63]` Sports, `[74]/[77]` Music/Playlist, `[81..86]` Voice Recorder, `[115]` Firmware Updating, `[129]` Charging.
- **40-byte View Handler Blocks (`0x0104A000–0x0104DFFF`):** 10 function-pointer slots (`[0]` sub-draw, `[2..5]` touch/gesture/swipe callbacks) typically preceded by `(int16 x, y, w, h)` widget rectangles. Followed by 14 multi-language UTF-8 pointer arrays (`0x0104b490–0x0104dff0`).

### Verified Full 7 MB QSPI Backup (Session 24)
Full external QSPI dump saved at [qspi_flash_7M.bin](file:///D:/voxx-watch/mcu_dump/qspi_flash_7M.bin) (**7,340,032 B**, SHA-256 `6bedbf634005a72d3871c18c882cbeb287b771ad3a21fb1f64030cd3df995fcc`; watch rebooted cleanly back to `FT_Vox2_F668`):
- **Occupancy map:** `0x01100000–0x0111FFFF` (config/watchface slot/headers, ~20% used), `0x01120000–0x012DFFFF` (main font tables & bitmaps, 86–99% used), `0x012E0000–0x016FFFFF` (UI sprites/icons/animations/digit fonts, 51–99% used), **`0x01700000–0x0173FFFF` (256 KB completely empty `0xFF`)**, `0x01740000–0x017FFFFF` (user/storage/animated watchface area).
- **Main 2-bpp UI Text Font (0 bad entries!):**
  - **Metrics table:** `0x01122000–0x0117801E` (`32,026` glyphs = `0x7d1a × 11 B` = `352,286 B`, `valid_nonempty = 31,992`, `bad = 0`).
  - **Glyph bitmaps:** `0x0117F000–0x012DAA75` (`1,423,989 B`, 2-bpp MSB-first tightly packed; **ASCII `'!'..'~'` = only `2,843 B`** (`0x000000–0x000B1B`)).
  - Decoded sample sheet: [stock_font_ascii.png](file:///D:/voxx-watch/mcu_re/decoded/stock_font_ascii.png).
  - Secondary 9-byte table at `0x012DB000` (41+ entries).
- **UI Graphics (`0x012DC000–0x016FFFFF`):**
  - **528 decoded `0x2108` RLE icons/animations** referenced from `ble_app_band.bin` (sample contact sheet: [icons_sample_sheet.png](file:///D:/voxx-watch/mcu_re/decoded/icons_sample_sheet.png)).
  - **25+ uniform-stride raw RGB565BE bitmap digit font tables** (`0x0104952c–0x0104ac44`, 10-entry `0..9` arrays: `126, 234, 252, 260, 300, 320, 336, 432, 442, 520, 600, 980, 1080, 2392 B/digit`) used for large watchface/HR/Steps/Timer/Stopwatch readouts.

---

## 5. Clean Roadmap & Safe QSPI Read-Only Dump Plan
1. **Full 8 MB Factory Backup:** DONE (`full_flash_1M.bin` + `qspi_flash_7M.bin`).
2. **All-DM-Sans Replacement Pipeline (next):**
   - Source `DMSans-Regular.ttf` / `DMSans-Medium.ttf` / `DMSans-Bold.ttf` into `D:\voxx-watch\fonts\`.
   - Build offline **2-bpp DM Sans generator** (ASCII + Latin-1 + punctuation, fitting cleanly within the `0x000000–0x000B1B` / `0x0117F000` budget and matching baseline/line-height) and **raw RGB565BE digit sprite generator** for the 25+ `0..9` tables; preview all PNG contact sheets side-by-side first.
   - Verify the safe QSPI write path in `ble_dfu` using the empty 256 KB scratch region **`0x01700000`** before patching any live font sector (`0x01122000` / `0x0117F000` / digit tables).
2. **Text & UI String Skinning (lowest-risk OS patch):** edit/re-map strings in `0x0104E000–0x0105BFFF`, recompute the 32-bit byte sum in `img_info`.
3. **UI Layout, Icons & Fonts Skinning:** update `0x0104A000` widget rects/colors or QSPI `0x2108` icons / 2-bpp glyphs once dumped cleanly.
4. **Flashing Pipeline Verification:** verify `0x23` (`Program Start`) → `0x24` (`Program Flash`) → `0x25` (`Program End`) against a 100% unmodified `ble_app_band.bin` before ever flashing any custom OS build.
