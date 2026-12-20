#!/usr/bin/env python3
"""
build_eq_patch.py - Build a warm/less-bright EQ curve for the Fastrack Voxx 2 (BR23 / AC695N).

Targets the "normal audio" EQ section (section 4, id 0x3004) in BOTH
mnt/sdfile/res/eq_cfg_hw.bin and mnt/sdfile/res/eq_cfg_hw1.bin.

New curve (global gain 0.0 dB, overall max < 0 dB => no EQ clipping):
  - bass region 63..250 Hz roughly flat (within ~1.6 dB), gentle HP at 28 Hz
  - smooth downward tilt through mids/treble: 1 kHz ~ -2.7 dB, 3.15 kHz ~ -4.4 dB,
    8 kHz ~ -6.6 dB, 12.5 kHz ~ -9.4 dB, LP at 16 kHz
Relative to the stock eq_cfg_hw.bin curve (+5.2 dB global, heavy bass cut, ~+8.8 dB peak
around 3 kHz) this raises bass by roughly +6..+10 dB and cuts the 1-8 kHz region by
roughly -7..-13 dB.

Writes:
  D:\\voxx-watch\\eq_patch\\eq_cfg_hw.bin
  D:\\voxx-watch\\eq_patch\\eq_cfg_hw1.bin
  D:\\voxx-watch\\eq_patch\\firmware_eq_patched_512K.bin
  D:\\voxx-watch\\eq_patch\\eq_design.json
  D:\\voxx-watch\\patch_sector_70000.bin   (full 4 KB sector for UBOOT write)
  D:\\voxx-watch\\patch_sector_71000.bin   (full 4 KB sector for UBOOT write)

Does not modify firmware_full_512K.bin or anything in the fw_unpack directory.
"""
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np

MISCTOOLS = Path(r"C:\Users\bapum\AppData\Local\Temp\opencode\misctools")
sys.path.insert(0, str(MISCTOOLS))
from jltech.crc import jl_crc16  # noqa: E402
from jltech.cipher import jl_sfc_cipher  # noqa: E402

WATCH_DIR = Path(r"D:\voxx-watch")
FW_PATH = WATCH_DIR / "firmware_full_512K.bin"
ORIG_FILES_DIR = WATCH_DIR / "fw_unpack" / "files"
OUT_DIR = WATCH_DIR / "eq_patch"
DEC_REF_PATH = WATCH_DIR / "fw_unpack" / "decrypted.bin"

BASE_OFFSET = 0x3000
CHIP_KEY = 0xB165
CIPHER_START = 0x70000
CIPHER_END = 0x71068  # 131 * 32-byte blocks, exact
CIPHER_LEN = CIPHER_END - CIPHER_START

# (name, JLFS entry header offset in decrypted image, data offset, data length)
EQ_ENTRIES = [
    ("eq_cfg_hw.bin", 0x70988, 0x709A8, 848),
    ("eq_cfg_hw1.bin", 0x70CF8, 0x70D18, 848),
]

# ---------------------------------------------------------------------------
# Target design (20 bands = 1 HP + 18 PE + 1 LP)
# gains in dB (Q20), Q values in linear (Q24)
# ---------------------------------------------------------------------------
GLOBAL_GAIN_DB = 0.0
HP = (0, 28, 0.0, 0.70710678)  # iir_type, freq, gain_db, q
PE_BANDS = [
    (32, -4.34, 1.0),
    (45, 0.0, 1.0),
    (63, 0.0, 1.0),
    (90, 0.0, 1.0),
    (125, 0.0, 1.0),
    (180, 0.0, 1.0),
    (260, 0.0, 1.0),
    (380, -0.63, 1.0),
    (550, -0.54, 1.0),
    (800, -0.73, 1.0),
    (1150, -0.90, 1.0),
    (1650, -0.98, 1.0),
    (2400, -1.10, 1.0),
    (3400, -1.49, 1.0),
    (4800, -1.20, 1.0),
    (6800, -2.42, 1.0),
    (9500, -1.95, 1.0),
    (13500, -7.89, 1.0),
]
LP = (1, 16000, 0.0, 0.70710678)

EQ_IIR_TYPE = {"HP": 0, "LP": 1, "PE": 2, "HS": 3, "LS": 4}


def gain_q20(db: float) -> int:
    return int(round(db * (1 << 20)))


def q_q24(q: float) -> int:
    return int(round(q * (1 << 24)))


def build_new_records():
    recs = []
    idx = 0
    recs.append((idx, HP[0], int(HP[1]), gain_q20(HP[2]), q_q24(HP[3])))
    idx += 1
    for freq, gdb, q in PE_BANDS:
        recs.append((idx, EQ_IIR_TYPE["PE"], int(freq), gain_q20(gdb), q_q24(q)))
        idx += 1
    recs.append((idx, LP[0], int(LP[1]), gain_q20(LP[2]), q_q24(LP[3])))
    assert len(recs) == 20
    return recs


def parse_eq(eq: bytes):
    """Parse 848-byte JieLi EQ config. Returns (sections, records, global_gain)."""
    assert len(eq) == 848
    assert eq[:5] == bytes.fromhex("02 00 07 02 00"), eq[:5].hex(" ")
    off = 5
    sections = []
    for si in range(5):
        hdr = eq[off:off + 22]
        sid, length, crc, typ, mx, payload, ggain, nseg, enable = struct.unpack_from("<HHHBBHfII", hdr, 0)
        assert mx == 0x20
        recs = [struct.unpack_from("<HHiii", eq, off + 22 + j * 16) for j in range(nseg)]
        calc = jl_crc16(hdr[6:22] + eq[off + 22:off + 22 + nseg * 16])
        end = off + 4 + length
        assert end <= len(eq), (si, end)
        sections.append({
            "index": si, "off": off, "end": end, "hdr": hdr, "id": sid, "len": length,
            "crc": crc, "crc_ok": calc == crc, "type": typ, "payload": payload,
            "global_gain": ggain, "nseg": nseg, "enable": enable, "recs": recs,
        })
        off = end
    assert off == 0x2E9, hex(off)
    # section 4 has the 118-byte DRC block between records and section end
    s4 = sections[4]
    drc = eq[s4["off"] + 22 + s4["nseg"] * 16:s4["end"]]
    assert len(drc) == 118
    dcrc, did, dlen = struct.unpack_from("<HHH", drc, 0)
    assert jl_crc16(drc[2:]) == dcrc, "DRC block CRC mismatch"
    assert did == 0x2101 and dlen == 0x70
    return sections, off


def rbj_coeff(typ, fc, gdb, q, fs):
    A = 10.0 ** (gdb / 40.0)
    w0 = 2.0 * math.pi * fc / fs
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / (2.0 * q)
    if typ == 2:  # peaking
        a0 = 1 + alpha / A
        b0 = (1 + alpha * A) / a0
        b1 = (-2 * cw) / a0
        b2 = (1 - alpha * A) / a0
        a1 = (-2 * cw) / a0
        a2 = (1 - alpha / A) / a0
    elif typ == 0:  # high pass
        a0 = 1 + alpha
        b0 = (1 + cw) / 2 / a0
        b1 = -(1 + cw) / a0
        b2 = (1 + cw) / 2 / a0
        a1 = -2 * cw / a0
        a2 = (1 - alpha) / a0
    elif typ == 1:  # low pass
        a0 = 1 + alpha
        b0 = (1 - cw) / 2 / a0
        b1 = (1 - cw) / a0
        b2 = (1 - cw) / 2 / a0
        a1 = -2 * cw / a0
        a2 = (1 - alpha) / a0
    elif typ == 3:  # high shelf
        sqA = math.sqrt(A)
        a0 = (A + 1) - (A - 1) * cw + 2 * sqA * alpha
        b0 = A * ((A + 1) + (A - 1) * cw + 2 * sqA * alpha) / a0
        b1 = -2 * A * ((A - 1) + (A + 1) * cw) / a0
        b2 = A * ((A + 1) + (A - 1) * cw - 2 * sqA * alpha) / a0
        a1 = 2 * ((A - 1) - (A + 1) * cw) / a0
        a2 = ((A + 1) - (A - 1) * cw - 2 * sqA * alpha) / a0
    elif typ == 4:  # low shelf
        sqA = math.sqrt(A)
        a0 = (A + 1) + (A - 1) * cw + 2 * sqA * alpha
        b0 = A * ((A + 1) - (A - 1) * cw + 2 * sqA * alpha) / a0
        b1 = 2 * A * ((A - 1) - (A + 1) * cw) / a0
        b2 = A * ((A + 1) - (A - 1) * cw - 2 * sqA * alpha) / a0
        a1 = -2 * ((A - 1) + (A + 1) * cw) / a0
        a2 = ((A + 1) + (A - 1) * cw - 2 * sqA * alpha) / a0
    else:
        raise ValueError(typ)
    return b0, b1, b2, a1, a2


def eq_response_db(section, freqs, fs):
    freqs = np.asarray(freqs, dtype=float)
    z = np.exp(-2j * np.pi * freqs / fs)
    z2 = z * z
    H = np.ones_like(z, dtype=complex)
    for (_, typ, fc, gain_q20_i, q_q24_i) in section["recs"]:
        gdb = gain_q20_i / float(1 << 20)
        q = q_q24_i / float(1 << 24)
        # same guard as eq_seg_design: freq >= 0.9*Nyquist -> all-pass
        if fc >= (fs / 2.0 * 29491.0 / 32768.0):
            continue
        b0, b1, b2, a1, a2 = rbj_coeff(typ, fc, gdb, q, fs)
        H *= (b0 + b1 * z + b2 * z2) / (1.0 + a1 * z + a2 * z2)
    return 20.0 * np.log10(np.abs(H)) + section["global_gain"]


def build_new_eq(orig: bytes, recs) -> bytes:
    sections, tail_off = parse_eq(orig)
    s4 = sections[4]
    assert s4["off"] == 0x11D and s4["nseg"] == 20 and s4["id"] == 0x3004
    assert all(s["crc_ok"] for s in sections)
    new_hdr = bytearray(s4["hdr"])
    struct.pack_into("<f", new_hdr, 10, GLOBAL_GAIN_DB)
    recs_bytes = b"".join(struct.pack("<HHiii", *r) for r in recs)
    assert len(recs_bytes) == 320
    new_crc = jl_crc16(bytes(new_hdr[6:22]) + recs_bytes)
    struct.pack_into("<H", new_hdr, 4, new_crc)
    new_eq = orig[:s4["off"]] + bytes(new_hdr) + recs_bytes + orig[s4["off"] + 22 + 320:]
    assert len(new_eq) == len(orig) == 848
    # re-parse to validate
    new_sections, _ = parse_eq(new_eq)
    assert all(s["crc_ok"] for s in new_sections)
    assert new_sections[4]["global_gain"] == GLOBAL_GAIN_DB
    assert new_sections[4]["recs"] == list(recs)
    # sections 0-3 and DRC+tail unchanged
    assert new_eq[:s4["off"]] == orig[:s4["off"]]
    assert new_eq[s4["off"] + 22 + 320:] == orig[s4["off"] + 22 + 320:]
    return new_eq


def verify_stability(section, fs):
    for (idx, typ, fc, gq20, qq24) in section["recs"]:
        gdb = gq20 / float(1 << 20)
        q = qq24 / float(1 << 24)
        if fc >= (fs / 2.0 * 29491.0 / 32768.0):
            continue
        _, _, _, a1, a2 = rbj_coeff(typ, fc, gdb, q, fs)
        roots = np.roots([1.0, a1, a2])
        if max(abs(roots)) >= 1.0 - 1e-9:
            raise AssertionError(f"unstable band idx={idx} type={typ} fc={fc} roots={roots}")


def update_jlfs_entry(dec: bytearray, entry_off: int, data_off: int, data: bytes):
    hcrc, hdr = struct.unpack_from("<H30s", dec, entry_off)
    assert jl_crc16(hdr) == hcrc, f"orig entry header CRC mismatch @0x{entry_off:x}"
    dcrc, eoff, esize, flags, resvd, eindex, ename = struct.unpack_from("<HIIBBH16s", hdr, 0)
    assert flags == 0x82 and eoff == 0x20 and esize == 32 + len(data), (hex(flags), hex(eoff), hex(esize))
    old_data = bytes(dec[data_off:data_off + len(data)])
    assert jl_crc16(old_data) == dcrc, f"orig entry data CRC mismatch @0x{entry_off:x}"
    # write new data, recompute data CRC then header CRC
    dec[data_off:data_off + len(data)] = data
    struct.pack_into("<H", dec, entry_off + 2, jl_crc16(data))
    new_hdr = bytes(dec[entry_off + 2:entry_off + 32])
    struct.pack_into("<H", dec, entry_off, jl_crc16(new_hdr))
    # verify
    hcrc2, hdr2 = struct.unpack_from("<H30s", dec, entry_off)
    assert jl_crc16(hdr2) == hcrc2
    dcrc2 = struct.unpack_from("<H", dec, entry_off + 2)[0]
    assert jl_crc16(bytes(dec[data_off:data_off + len(data)])) == dcrc2
    return old_data


def main():
    OUT_DIR.mkdir(exist_ok=True)
    recs = build_new_records()

    raw = FW_PATH.read_bytes()
    assert len(raw) == 0x80000
    print(f"raw firmware: {len(raw)} B  sha256={hashlib.sha256(raw).hexdigest()}")

    # Decrypt the resource region exactly as the bootloader/firmware does.
    dec_orig = bytearray(raw)
    jl_sfc_cipher(dec_orig, CIPHER_START, CIPHER_LEN, BASE_OFFSET, CHIP_KEY)
    if DEC_REF_PATH.exists():
        ref = DEC_REF_PATH.read_bytes()
        assert bytes(dec_orig[CIPHER_START:CIPHER_END]) == ref[CIPHER_START:CIPHER_END], \
            "decrypted region does not match fw_unpack/decrypted.bin"
        print("decrypt check: region matches fw_unpack/decrypted.bin")

    # Check original files match extracted files.
    orig_eqs = {}
    for name, entry_off, data_off, dlen in EQ_ENTRIES:
        orig_file = (ORIG_FILES_DIR / name).read_bytes()
        assert bytes(dec_orig[data_off:data_off + dlen]) == orig_file, name
        orig_eqs[name] = orig_file

    # Build new EQ files and simulate.
    new_eqs = {}
    freqs = np.geomspace(10, 22000, 4000)
    std_freqs = [20, 25, 31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800,
                 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500, 16000, 20000]
    for name in ("eq_cfg_hw.bin", "eq_cfg_hw1.bin"):
        orig = orig_eqs[name]
        new_eq = build_new_eq(orig, recs)
        new_eqs[name] = new_eq
        secs_new, _ = parse_eq(new_eq)
        for fs in (44100.0, 48000.0):
            verify_stability(secs_new[4], fs)
            r_new = eq_response_db(secs_new[4], freqs, fs)
            mx = float(r_new.max())
            fmax = float(freqs[int(r_new.argmax())])
            print(f"{name} new curve fs={fs:.0f}: max={mx:+.3f} dB @ {fmax:.1f} Hz")
            assert mx <= 0.0, f"new curve exceeds 0 dB at {fs}: {mx}"

    # print comparison table at 44.1k
    print("\nResponse comparison @44.1 kHz (dB):")
    print(f"{'Hz':>7} {'orig_hw':>8} {'new_hw':>8} {'delta_hw':>9} {'orig_hw1':>9} {'new_hw1':>8}")
    secs_hw_orig, _ = parse_eq(orig_eqs["eq_cfg_hw.bin"])
    secs_hw_new, _ = parse_eq(new_eqs["eq_cfg_hw.bin"])
    secs_hw1_orig, _ = parse_eq(orig_eqs["eq_cfg_hw1.bin"])
    secs_hw1_new, _ = parse_eq(new_eqs["eq_cfg_hw1.bin"])
    for f in std_freqs:
        a = float(eq_response_db(secs_hw_orig[4], [f], 44100.0)[0])
        b = float(eq_response_db(secs_hw_new[4], [f], 44100.0)[0])
        c = float(eq_response_db(secs_hw1_orig[4], [f], 44100.0)[0])
        d = float(eq_response_db(secs_hw1_new[4], [f], 44100.0)[0])
        print(f"{f:7g} {a:+8.1f} {b:+8.1f} {b-a:+9.1f} {c:+9.1f} {d:+8.1f}")

    # Patch decrypted image.
    dec_patched = bytearray(dec_orig)
    for name, entry_off, data_off, dlen in EQ_ENTRIES:
        old_data = update_jlfs_entry(dec_patched, entry_off, data_off, new_eqs[name])
        assert old_data == orig_eqs[name]
    # Only EQ entries should have changed.
    diff_positions = [i for i in range(len(dec_patched)) if dec_patched[i] != dec_orig[i]]
    assert diff_positions
    assert min(diff_positions) >= 0x70988 and max(diff_positions) < 0x71068, \
        (hex(min(diff_positions)), hex(max(diff_positions)))
    print(f"\nchanged decrypted bytes: {len(diff_positions)} (range 0x{min(diff_positions):x}..0x{max(diff_positions):x})")

    # Re-encrypt patched region into raw image.
    patched_raw = bytearray(raw)
    jl_sfc_cipher(patched_raw, CIPHER_START, CIPHER_LEN, BASE_OFFSET, CHIP_KEY)
    assert bytes(patched_raw[CIPHER_START:CIPHER_END]) == bytes(dec_orig[CIPHER_START:CIPHER_END])
    patched_raw[CIPHER_START:CIPHER_END] = dec_patched[CIPHER_START:CIPHER_END]
    jl_sfc_cipher(patched_raw, CIPHER_START, CIPHER_LEN, BASE_OFFSET, CHIP_KEY)
    # round-trip verify
    rt = bytearray(patched_raw)
    jl_sfc_cipher(rt, CIPHER_START, CIPHER_LEN, BASE_OFFSET, CHIP_KEY)
    assert bytes(rt[CIPHER_START:CIPHER_END]) == bytes(dec_patched[CIPHER_START:CIPHER_END])
    # outside region identical
    assert bytes(patched_raw[:CIPHER_START]) == raw[:CIPHER_START]
    assert bytes(patched_raw[CIPHER_END:]) == raw[CIPHER_END:]
    raw_diffs = [i for i in range(len(raw)) if patched_raw[i] != raw[i]]
    print(f"changed raw bytes: {len(raw_diffs)} (range 0x{min(raw_diffs):x}..0x{max(raw_diffs):x})")
    # raw changes must lie within the entry ranges
    assert min(raw_diffs) >= 0x70988 and max(raw_diffs) < 0x71068

    # Write artifacts.
    for name in ("eq_cfg_hw.bin", "eq_cfg_hw1.bin"):
        (OUT_DIR / name).write_bytes(new_eqs[name])
    (OUT_DIR / "firmware_eq_patched_512K.bin").write_bytes(bytes(patched_raw))
    design_doc = {
        "description": "Warm/less-bright EQ for section 4 (normal audio) of eq_cfg_hw.bin and eq_cfg_hw1.bin",
        "global_gain_db": GLOBAL_GAIN_DB,
        "bands": [
            {"index": r[0], "iir_type": r[1], "freq": r[2], "gain_q20": r[3], "gain_db": r[3] / (1 << 20), "q_q24": r[4], "q": r[4] / (1 << 24)}
            for r in recs
        ],
    }
    (OUT_DIR / "eq_design.json").write_text(json.dumps(design_doc, indent=2), encoding="utf-8")

    sec70000 = bytes(patched_raw[0x70000:0x71000])
    sec71000 = bytes(patched_raw[0x71000:0x72000])
    (WATCH_DIR / "patch_sector_70000.bin").write_bytes(sec70000)
    (WATCH_DIR / "patch_sector_71000.bin").write_bytes(sec71000)

    print("\nArtifacts:")
    for p in [OUT_DIR / "eq_cfg_hw.bin", OUT_DIR / "eq_cfg_hw1.bin", OUT_DIR / "firmware_eq_patched_512K.bin",
              WATCH_DIR / "patch_sector_70000.bin", WATCH_DIR / "patch_sector_71000.bin"]:
        b = p.read_bytes()
        print(f"  {p}  {len(b)} B  sha256={hashlib.sha256(b).hexdigest()}")
    print("\nOK")


if __name__ == "__main__":
    main()
