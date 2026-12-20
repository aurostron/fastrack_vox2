"""Offline codec & parser for Fastrack Reflex Vox 2.0 (GR551x) QSPI UI assets.

Formats reverse-engineered directly from:
  - sram_code_00832678.bin: 0x008334ec (RLE decode), 0x00833530 (slice draw),
    0x00833552 (0x2108 magic check), 0x008336b4 / 0x008337d2 / 0x00833934 (blitters)
  - ble_app_band.bin: 0x0100952c (font header init @ 0x01122000),
    0x01040b94 (Unicode range binary search @ 0x010482e4),
    0x0101353c (11-byte BE glyph entry unpack),
    0x01025208 (2-bpp glyph unpack with alpha LUT @ 0x010482d8),
    0x01025050 (alpha blend onto RGB565BE framebuffer)
"""

import struct
from typing import Dict, List, Tuple

RLE_MAGIC = 0x2108
ALPHA_LUT_2BPP = (0x00, 0x55, 0xAA, 0xFF)


def decode_rle_2108(data: bytes, width: int, height: int, swap_be: bool = True) -> bytes:
    """Decode a 0x2108 RGB565 RLE graphic blob into raw RGB565 bytes.

    On-flash layout verified from SRAM 0x008334ec..0x0083356c:
      - uint16_le magic == 0x2108 at offset 0
      - uint16_le line_end[0..height-1] at offset 2..(2 + 2*height - 1),
        where line 0 payload starts at offset (2 + 2*height) and line y payload
        occupies [line_start[y], line_end[y]) (always a multiple of 3 bytes).
      - Each 3-byte run is (uint16_le raw_rgb565, uint8_t repeat_count).
        Note: framebuffer/QSPI stores big-endian RGB565 words (verified via
        `rev16` on color key in 0x00833962); set swap_be=True to return RGB565 LE
        or swap_be=False for raw watch framebuffer bytes.
    """
    if len(data) < 2 + 2 * height:
        raise ValueError("Truncated 0x2108 header")
    magic = struct.unpack_from("<H", data, 0)[0]
    if magic != RLE_MAGIC:
        raise ValueError(f"Bad RLE magic {magic:#06x}, expected {RLE_MAGIC:#06x}")

    line_ends = struct.unpack_from(f"<{height}H", data, 2)
    out = bytearray()
    prev_off = 2 + 2 * height
    for y, end_off in enumerate(line_ends):
        if end_off < prev_off or (end_off - prev_off) % 3 != 0 or end_off > len(data):
            raise ValueError(f"Corrupt line {y} offset range [{prev_off}, {end_off})")
        row_pixels = 0
        pos = prev_off
        while pos < end_off:
            px_raw = struct.unpack_from("<H", data, pos)[0]
            cnt = data[pos + 2]
            pos += 3
            if swap_be:
                px = ((px_raw & 0xFF) << 8) | (px_raw >> 8)
            else:
                px = px_raw
            out.extend(struct.pack("<H", px) * cnt)
            row_pixels += cnt
        if row_pixels != width:
            raise ValueError(f"Row {y} decoded {row_pixels} px, expected {width}")
        prev_off = end_off
    return bytes(out)


def encode_rle_2108(rgb565_le_pixels: bytes, width: int, height: int, swap_to_be: bool = True) -> bytes:
    """Encode raw RGB565 pixels (width*height*2 bytes) into 0x2108 RLE format."""
    if len(rgb565_le_pixels) != width * height * 2:
        raise ValueError("Pixel buffer size does not match width*height*2")
    hdr = bytearray(struct.pack("<H", RLE_MAGIC))
    offsets: List[int] = []
    payload = bytearray()
    base_off = 2 + 2 * height

    for y in range(height):
        row_start = y * width * 2
        runs: List[Tuple[int, int]] = []
        cur_px = None
        cur_cnt = 0
        for x in range(width):
            px = struct.unpack_from("<H", rgb565_le_pixels, row_start + x * 2)[0]
            if swap_to_be:
                px = ((px & 0xFF) << 8) | (px >> 8)
            if px == cur_px and cur_cnt < 255:
                cur_cnt += 1
            else:
                if cur_px is not None:
                    runs.append((cur_px, cur_cnt))
                cur_px = px
                cur_cnt = 1
        if cur_px is not None:
            runs.append((cur_px, cur_cnt))
        for px, cnt in runs:
            payload.extend(struct.pack("<HB", px, cnt))
        offsets.append(base_off + len(payload))

    for off in offsets:
        hdr.extend(struct.pack("<H", off))
    return bytes(hdr) + bytes(payload)


def parse_font_header(hdr_bytes: bytes) -> Dict[str, int]:
    """Parse big-endian QSPI external font header from 0x01122000 (0x0100952c)."""
    if len(hdr_bytes) < 0x20:
        raise ValueError("Font header must be at least 32 bytes")
    hdr_size = struct.unpack_from(">H", hdr_bytes, 0)[0]
    font_type, font_height = hdr_bytes[2], hdr_bytes[3]
    (
        num_ranges,
        line_height,
        baseline,
        max_advance,
        unk_0c,
        max_glyph_bytes,
        off_10,
        off_glyphs,
        off_18,
        off_1c,
    ) = struct.unpack_from(">HHHHHHIIII", hdr_bytes, 4)
    return {
        "hdr_size": hdr_size,
        "font_type": font_type,
        "font_height": font_height,
        "num_ranges": num_ranges,
        "line_height": line_height,
        "baseline": baseline,
        "max_advance": max_advance,
        "unk_0c": unk_0c,
        "max_glyph_bytes": max_glyph_bytes,
        "index_addr": 0x01122000 + hdr_size,
        "off_10_addr": 0x01118000 + off_10,
        "glyph_blob_addr": 0x01118000 + off_glyphs,
        "ext_table_addr": 0x01118000 + off_18,
        "end_addr": 0x01118000 + off_1c,
    }


def decode_glyph_2bpp(glyph_bytes: bytes, width: int, height: int) -> List[int]:
    """Decode a 2-bpp MSB-first packed font glyph into 8-bit alpha values (0x01025208)."""
    out: List[int] = []
    bit_pos = 0
    total_px = width * height
    for _ in range(total_px):
        byte_idx = bit_pos >> 3
        shift = 6 - (bit_pos & 7)
        val2 = (glyph_bytes[byte_idx] >> shift) & 0x3
        out.append(ALPHA_LUT_2BPP[val2])
        bit_pos += 2
    return out


if __name__ == "__main__":
    # Self-test RLE encode/decode round-trip + 2-bpp glyph decode
    w, h = 12, 6
    sample = bytearray()
    for y in range(h):
        for x in range(w):
            px = 0xF800 if (x + y) % 3 == 0 else (0x07E0 if y < 3 else 0x001F)
            sample.extend(struct.pack("<H", px))
    blob = encode_rle_2108(bytes(sample), w, h)
    decoded = decode_rle_2108(blob, w, h)
    assert decoded == bytes(sample), "RLE round-trip mismatch!"
    assert struct.unpack_from("<H", blob, 0)[0] == 0x2108

    # Test 2-bpp glyph: 0b11_10_01_00 = 0xE4 -> [0xFF, 0xAA, 0x55, 0x00]
    alphas = decode_glyph_2bpp(b"\xE4", 2, 2)
    assert alphas == [0xFF, 0xAA, 0x55, 0x00], f"Unexpected alpha {alphas}"
    print(f"asset_codec.py self-test OK (RLE blob={len(blob)} B vs raw={len(sample)} B)")
