"""Offline DM Sans generator & preview for Vox 2.0 raw RGB565BE digit sprite tables.

Zero flash writes: detects each table's exact background (preserving chroma-key
colors like magenta/purple/blue/black) and dominant foreground tint, then renders
digits 0..9 in DM Sans (Bold/Medium) at identical byte-for-byte stride.
"""

import struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

QBASE = 0x01100000
FONT_BOLD = r"D:\voxx-watch\fonts\DMSans-Bold.ttf"
FONT_MED = r"D:\voxx-watch\fonts\DMSans-Medium.ttf"

# Key distinct digit tables verified visually in stock_digit_tables.png:
# (data_addr, w, h, font_path, label, transparent_bg_key_rgb565_or_None)
TABLES = [
    (0x01397d59, 23, 52, FONT_MED,  "Big Clock/Timer 23x52"),
    (0x0134cfb9, 14, 35, FONT_MED,  "HR/Alarm White 14x35"),
    (0x01350b9b, 14, 35, FONT_MED,  "HR/Alarm Red 14x35"),
    (0x014f38c6, 20, 27, FONT_BOLD, "Stat Bold White 20x27"),
    (0x014f6a8e, 20, 27, FONT_BOLD, "Stat Bold Keyed 20x27"),
    (0x014efabe, 15, 20, FONT_BOLD, "Med Bold White 15x20"),
    (0x014ee606, 13, 17, FONT_BOLD, "Sm Bold White 13x17"),
    (0x0134b9fd, 10, 26, FONT_MED,  "Tall Narrow 10x26"),
    (0x01567f4f, 12, 18, FONT_MED,  "UI Readout 12x18"),
    (0x0139f088, 10, 15, FONT_MED,  "Sub Readout 10x15"),
    (0x01356dd3,  8, 20, FONT_MED,  "Narrow 8x20"),
    (0x01501743,  9, 13, FONT_MED,  "Tiny 9x13"),
]


def rgb565_to_rgb(c: int) -> tuple[int, int, int]:
    return (((c >> 11) & 31) * 255 // 31, ((c >> 5) & 63) * 255 // 63, (c & 31) * 255 // 31)


def rgb_to_rgb565(r: int, g: int, b: int) -> int:
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)


def decode_tile(raw: bytes, w: int, h: int) -> Image.Image:
    im = Image.new("RGB", (w, h))
    for i in range(w * h):
        im.putpixel((i % w, i // w), rgb565_to_rgb(struct.unpack_from(">H", raw, i * 2)[0]))
    return im


def detect_colors(q: bytes, first: int, w: int, h: int):
    stride = w * h * 2
    d8 = q[first + 8 * stride - QBASE : first + 9 * stride - QBASE]
    # Background = most common corner pixel across '0' and '8'
    corners = []
    for dig in (0, 8):
        buf = q[first + dig * stride - QBASE : first + (dig + 1) * stride - QBASE]
        for idx in (0, w - 1, (h - 1) * w, h * w - 1):
            corners.append(struct.unpack_from(">H", buf, idx * 2)[0])
    bg565 = max(set(corners), key=corners.count)
    # Foreground = brightest/most-frequent non-bg color on digit '8'
    cnt = {}
    for i in range(w * h):
        c = struct.unpack_from(">H", d8, i * 2)[0]
        if c != bg565:
            cnt[c] = cnt.get(c, 0) + 1
    fg565 = max(cnt, key=cnt.get) if cnt else 0xFFFF
    return bg565, fg565


def render_dmsans_digit(dig: str, w: int, h: int, font_path: str, bg565: int, fg565: int) -> Image.Image:
    # Render on 4x supersampled canvas; gently condense tall narrow slots (w/h < 0.65)
    # so DM Sans matches the full vertical stature of stock condensed clock/timer digits.
    scale = 4
    bg_rgb = rgb565_to_rgb(bg565)
    fg_rgb = rgb565_to_rgb(fg565)
    is_chroma = (bg565 != 0x0000)

    target_h = int(h * scale * 0.90)
    # Pick font size matching target_h using '0'
    chosen_pt = target_h
    for pt in range(target_h * 2, 12, -1):
        f = ImageFont.truetype(font_path, pt)
        bb0 = f.getbbox("0")
        if bb0[3] - bb0[1] <= target_h:
            chosen_pt = pt
            break
    f_hi = ImageFont.truetype(font_path, chosen_pt)
    bb0 = f_hi.getbbox("0")
    bb8 = f_hi.getbbox("8")
    bb = f_hi.getbbox(dig)
    # Render wide enough for natural glyph width, then fit into w*scale if wider
    nat_w = max(w * scale, bb8[2] - bb8[0] + scale * 2)
    mask_wide = Image.new("L", (nat_w, h * scale), 0)
    d = ImageDraw.Draw(mask_wide)
    tx = (nat_w - (bb[2] - bb[0])) // 2 - bb[0]
    ty = (h * scale - (bb0[3] - bb0[1])) // 2 - bb0[1]
    d.text((tx, ty), dig, fill=255, font=f_hi)
    # Condense horizontally only if natural width exceeds slot width
    max_nat = bb8[2] - bb8[0]
    if max_nat > (w - 1) * scale:
        crop_pad = max(0, (nat_w - (max_nat + scale)) // 2)
        cropped = mask_wide.crop((crop_pad, 0, nat_w - crop_pad, h * scale))
        mask_lo = cropped.resize((w, h), Image.Resampling.LANCZOS)
    else:
        crop_l = (nat_w - w * scale) // 2
        mask_lo = mask_wide.crop((crop_l, 0, crop_l + w * scale, h * scale)).resize((w, h), Image.Resampling.LANCZOS)

    out = Image.new("RGB", (w, h), bg_rgb)
    for y in range(h):
        for x in range(w):
            a = mask_lo.getpixel((x, y))
            if is_chroma:
                if a >= 110:
                    out.putpixel((x, y), fg_rgb)
            else:
                if a > 20:
                    r = (fg_rgb[0] * a + bg_rgb[0] * (255 - a)) // 255
                    g = (fg_rgb[1] * a + bg_rgb[1] * (255 - a)) // 255
                    b = (fg_rgb[2] * a + bg_rgb[2] * (255 - a)) // 255
                    out.putpixel((x, y), (r, g, b))
    return out


def main():
    q = Path(r"D:\voxx-watch\mcu_dump\qspi_flash_7M.bin").read_bytes()
    total_h = sum(max(24, t[2] + 10) for t in TABLES) + 34
    sheet = Image.new("RGB", (680, total_h), (12, 14, 18))
    dr = ImageDraw.Draw(sheet)
    dr.text((170, 8), "STOCK", fill=(255, 190, 120))
    dr.text((420, 8), "DM SANS (MATCHED SIZE & COLOR)", fill=(120, 240, 180))

    yy = 28
    for first, w, h, fpath, label in TABLES:
        bg565, fg565 = detect_colors(q, first, w, h)
        stride = w * h * 2
        dr.text((8, yy + max(0, h // 2 - 6)), label, fill=(170, 205, 255))

        xx_s = 170
        xx_d = 420
        for dig in (0, 1, 2, 3, 8, 9):
            raw = q[first + dig * stride - QBASE : first + (dig + 1) * stride - QBASE]
            sheet.paste(decode_tile(raw, w, h), (xx_s, yy))
            sheet.paste(render_dmsans_digit(str(dig), w, h, fpath, bg565, fg565), (xx_d, yy))
            xx_s += w + 4
            xx_d += w + 4
        yy += max(24, h + 10)

    out_p = Path(r"D:\voxx-watch\mcu_re\decoded\stock_vs_dmsans_digits.png")
    sheet.save(out_p)
    print(f"Saved digit comparison -> {out_p}")


if __name__ == "__main__":
    main()
