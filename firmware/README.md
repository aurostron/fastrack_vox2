# Firmware images

All images were read from our own watch over its documented interfaces.
Verify any file with `Get-FileHash -Algorithm SHA256 <file>` (or `sha256sum`).

## main-mcu/ - Goodix GR551x

| File | Size | SHA-256 | What it is |
| --- | --- | --- | --- |
| `full_flash_1M.bin` | 1,048,576 | `c610c2caac0d25851469539da0b79a49b5e1eaaa6bcfb2f492cc7d54167b12e5` | complete internal flash (bootloader + app + info areas) |
| `ble_app_band.bin` | 409,136 | `3b74804a80340101fec194d2b345e4a6cb1700c80c9ac39ee9e1eae1c59d1480` | application image (`check_sum 0x028B4331`) |
| `qspi_flash_7M.bin` | 7,340,032 | `6bedbf634005a72d3871c18c882cbeb287b771ad3a21fb1f64030cd3df995fcc` | external QSPI (UI assets, fonts, watchfaces, config) |

Read with the DFU read-flash command (`0x21`, 1 KB blocks) - see `tools/dfu/`.

## audio-soc-ac6956/ - JieLi AC6956A (BR23)

| File | Size | SHA-256 | What it is |
| --- | --- | --- | --- |
| `firmware_512K.bin` | 524,288 | `b3e6824f474509efeaafb27caaca38c0cbb0e6ec9d4f499a44d0dfd3843710d5` | raw flash dump (from USB mass storage / UBOOT) |
| `decrypted_512K.bin` | 524,288 | `54df82e9d5ed5b2ad0fbebd53b4ffd48d3a3d7fcabfa2febe3e5af926e082cf8` | decrypted image (`chip_key 0xB165`, base `0x1000`) |
| `cfg_tool.bin` | 912 | `e4cc21de377330a660f0c068bb33f43e9a7cc3d0b3fa9f5f25771922ad9ea8db` | configuration area |
| `jlfw.yaml` | 253 | `889ddbb4aa8f565e4e0cfd26e2306b4fad7c0186578eb7e5d2eb5ad5dc6f1887` | unpacking description |
| `audio/*.wav` | - | - | decoded tones (alarm, call, find, message, mute, speaker) |

The raw dump is also the source of `app.bin` (428,344 B at `0x03120`).

## eq/ - audio EQ configs

| File | Size | SHA-256 | What it is |
| --- | --- | --- | --- |
| `eq_cfg_hw.bin` | 848 | `19efdc8c4484e034835eed2a160ac68138fc01bf1296252daa8bdb49d62a28e1` | retuned playback EQ (section 4) |
| `eq_cfg_hw1.bin` | 848 | same | second EQ file, same curve |
| `eq_design.json` | 3,728 | `9727af17a6e79b48c86844a279a3276abdb4c8c56f190e79ebf7fe0a1e4b6505` | designed bands, simulated response, stability data |

Rebuild with `tools/eq/build_eq_patch.py` (it verifies all CRCs).

## Legal note

These images contain third-party code from the manufacturer. They are published
for interoperability and research on a device we own. No license is granted.
