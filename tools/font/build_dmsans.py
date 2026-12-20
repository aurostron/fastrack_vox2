"""Generate 2-bpp anti-aliased DM Sans ASCII font matching Vox 2.0 (GR551x) layout.

Zero flash writes: outputs binary patches and side-by-side PNG previews using the
exact firmware draw_text renderer rules (0x01042910 + 0x0101353c + 0x01025208):
  - baseline = 27 (0x1b)
  - draw_x   = cursor_x + xoff
  - draw_y   = cursor_y + baseline - h - yoff
  - advance  = w + xoff  (space <= 0x20 hardcoded to 8 px)
  - 2-bpp MSB-first packed pixels -> alpha LUT [0x00, 0x55, 0xAA, 0xFF]
  - in-place ASCII bitmap budget: 0x000B1B = 2,843 bytes (0x0117F000..0x0117FB1A)
"""

import os
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, r"D:\voxx-watch\mcu_re")
from asset_codec import ALPHA_LUT_2BPP, decode_glyph_2bpp

QBASE = 0x01100000
METRICS_OFF = 0x01122000 - QBASE
GLYPHS_OFF = 0x0117F000 - QBASE
STOCK_ASCII_END = 0x000B1B  # 2,843 bytes for glyphs 2..95 ('!'..'~')
BASELINE = 27
OUT_DIR = Path(r"D:\voxx-watch\mcu_re\decoded")


def quantize_2bpp(alpha_val: int) -> int:
    # Slightly crisp thresholds tuned for small TFT legibility
    if alpha_val < 42:
        return 0
    if alpha_val < 118:
        return 1
    if alpha_val < 196:
        return 2
    return 3


def pack_2bpp(levels: list[int]) -> bytes:
    n_bytes = (len(levels) * 2 + 7) // 8
    out = bytearray(n_bytes)
    for i, lv in enumerate(levels):
        byte_idx = (i * 2) >> 3
        shift = 6 - ((i * 2) & 7)
        out[byte_idx] |= (lv & 3) << shift
    return bytes(out)


def render_dmsans_ascii(ttf_path: str, pt_size: int, thresh_bias: int = 0):
    font = ImageFont.truetype(ttf_path, pt_size)
    metrics_buf = bytearray()
    bitmap_buf = bytearray()

    # Preserve glyph 0 (null) and glyph 1 (space, 0x20)
    q = Path(r"D:\voxx-watch\mcu_dump\qspi_flash_7M.bin").read_bytes()
    metrics_buf.extend(q[METRICS_OFF : METRICS_OFF + 22])

    # Measure baseline reference from 'H'
    canvas_w, canvas_h = 48, 48
    base_y = 32
    glyph_info = []

    for cp in range(0x21, 0x7F):
        ch = chr(cp)
        gi = cp - 0x20 + 1
        img = Image.new("L", (canvas_w, canvas_h), 0)
        d = ImageDraw.Draw(img)
        d.text((6, base_y), ch, fill=255, font=font, anchor="ls")
        # Threshold/quantize first so bbox matches actual visible 2-bpp pixels
        levels_full = []
        minx, miny, maxx, maxy = canvas_w, canvas_h, -1, -1
        for y in range(canvas_h):
            for x in range(canvas_w):
                a = img.getpixel((x, y))
                # Apply optional contrast bias
                a_adj = max(0, min(255, a + thresh_bias)) if a > 0 else 0
                lv = quantize_2bpp(a_adj)
                if lv > 0:
                    minx = min(minx, x)
                    miny = min(miny, y)
                    maxx = max(maxx, x)
                    maxy = max(maxy, y)
                levels_full.append(lv)

        if maxx < minx:
            w, h, xoff, yoff = 0, 0, 0, 0
            packed = b""
        else:
            w = maxx - minx + 1
            h = maxy - miny + 1
            # Keep natural left sidebearing relative to draw x=6 (clamped to int8)
            xoff = max(0, min(4, minx - 6))
            # If glyph sits right at edge, keep small xoff so w+xoff matches advance nicely
            adv_f = font.getlength(ch)
            # Match baseline: bottom pixel is at maxy; relative to base_y, yoff = base_y - (maxy + 1)
            # Wait: let's verify! In stock 'A', draw_y = cursor_y + 27 - h - yoff => bottom = cursor_y + 27 - yoff
            # In Pillow anchor='ls', baseline pixel sits right at base_y-1 (above baseline line)
            yoff = (base_y - 1) - maxy
            yoff = max(-10, min(16, yoff))

            cropped = []
            for y in range(miny, maxy + 1):
                for x in range(minx, maxx + 1):
                    cropped.append(levels_full[y * canvas_w + x])
            packed = pack_2bpp(cropped)

            # Check if we need slightly wider xoff or orig kern flags
            adv_raw = int(round(adv_f * 16))
        orig = q[METRICS_OFF + gi * 11 : METRICS_OFF + (gi + 1) * 11]
        off = len(bitmap_buf)
        if maxx < minx:
            adv_raw = 0
        # Preserve original trailing kerning/meta bytes (0 or small), cap advance safely
        entry = struct.pack(
            ">BBBHBbbbBB",
            (off >> 16) & 0xFF,
            (off >> 8) & 0xFF,
            off & 0xFF,
            adv_raw & 0xFFFF,
            w,
            h,
            xoff,
            yoff,
            orig[9],
            orig[10],
        )
        metrics_buf.extend(entry)
        bitmap_buf.extend(packed)
        glyph_info.append((ch, w, h, xoff, yoff, off, len(packed)))

    return bytes(metrics_buf), bytes(bitmap_buf), glyph_info


def draw_watch_text(img: Image.Image, text: str, x: int, y: int, color: tuple, metrics: bytes, bitmaps: bytes):
    cx = x
    for ch in text:
        cp = ord(ch)
        if cp <= 0x20:
            cx += 8
            continue
        if cp > 0x7E:
            cx += 6
            continue
        gi = cp - 0x20 + 1
        e = metrics[gi * 11 : (gi + 1) * 11]
        off = (e[0] << 16) | (e[1] << 8) | e[2]
        w, h = e[5], e[6]
        xoff = struct.unpack("b", e[7:8])[0]
        yoff = struct.unpack("b", e[8:9])[0]
        if w > 0 and h > 0:
            need = (w * h * 2 + 7) // 8
            alphas = decode_glyph_2bpp(bitmaps[off : off + need], w, h)
            dx = cx + xoff
            dy = y + BASELINE - h - yoff
            for yy in range(h):
                for xx in range(w):
                    a = alphas[yy * w + xx]
                    if a == 0:
                        continue
                    px, py = dx + xx, dy + yy
                    if 0 <= px < img.width and 0 <= py < img.height:
                        br, bg, bb = img.getpixel((px, py))
                        nr = (color[0] * a + br * (255 - a)) // 255
                        ng = (color[1] * a + bg * (255 - a)) // 255
                        nb = (color[2] * a + bb * (255 - a)) // 255
                        img.putpixel((px, py), (nr, ng, nb))
        cx += w + xoff


def render_glyph_sheet(metrics: bytes, bitmaps: bytes, title: str) -> Image.Image:
    cell_w, cell_h, cols, rows = 30, 34, 16, 6
    sheet = Image.new("RGB", (cell_w * cols, cell_h * rows + 28), (12, 12, 16))
    d = ImageDraw.Draw(sheet)
    d.text((8, 6), title, fill=(140, 220, 255))
    for gi in range(2, 96):
        e = metrics[gi * 11 : (gi + 1) * 11]
        off = (e[0] << 16) | (e[1] << 8) | e[2]
        w, h = e[5], e[6]
        if w == 0 or h == 0:
            continue
        need = (w * h * 2 + 7) // 8
        alphas = decode_glyph_2bpp(bitmaps[off : off + need], w, h)
        col, row = (gi - 2) % cols, (gi - 2) // cols
        ox = col * cell_w + (cell_w - w) // 2
        oy = 28 + row * cell_h + (cell_h - h) // 2
        for yy in range(h):
            for xx in range(w):
                a = alphas[yy * w + xx]
                if a:
                    sheet.putpixel((ox + xx, oy + yy), (a, a, a))
    return sheet


def render_ui_mock(metrics: bytes, bitmaps: bytes, label: str) -> Image.Image:
    img = Image.new("RGB", (240, 286), (0, 0, 0))
    d = ImageDraw.Draw(img)
    # Top status header
    d.rectangle([0, 0, 240, 34], fill=(16, 20, 26))
    draw_watch_text(img, label, 12, -2, (0, 220, 160), metrics, bitmaps)
    # Simulated menu list
    items = [
        ("My Fitness", (255, 255, 255)),
        ("Heart Rate", (255, 95, 95)),
        ("Steps 6,420", (90, 220, 255)),
        ("Weather 28 C", (255, 210, 70)),
        ("Settings", (200, 200, 210)),
        ("09:45 AM  Mon 20", (170, 175, 190)),
    ]
    yy = 38
    for text, col in items:
        d.rounded_rectangle([8, yy + 4, 232, yy + 38], radius=10, fill=(22, 24, 30))
        draw_watch_text(img, text, 18, yy - 2, col, metrics, bitmaps)
        yy += 40
    return img


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    q = Path(r"D:\voxx-watch\mcu_dump\qspi_flash_7M.bin").read_bytes()
    stock_met = q[METRICS_OFF : METRICS_OFF + 96 * 11]
    stock_bmp = q[GLYPHS_OFF : GLYPHS_OFF + STOCK_ASCII_END]

    # Try DM Sans Regular & Medium at sizes that match stock 14px cap height AND fit in 2,843 B!
    configs = [
        ("Regular_19", r"D:\voxx-watch\fonts\DMSans-Regular.ttf", 19, 0),
        ("Regular_18", r"D:\voxx-watch\fonts\DMSans-Regular.ttf", 18, 0),
        ("Medium_18", r"D:\voxx-watch\fonts\DMSans-Medium.ttf", 18, 0),
        ("Medium_17", r"D:\voxx-watch\fonts\DMSans-Medium.ttf", 17, 0),
        ("Bold_17", r"D:\voxx-watch\fonts\DMSans-Bold.ttf", 17, 0),
    ]
    results = {}
    print(f"Stock ASCII bitmap size: {STOCK_ASCII_END} B (budget ceiling for in-place patch)")
    for name, path, sz, bias in configs:
        m, b, info = render_dmsans_ascii(path, sz, bias)
        cap_h = next(x[2] for x in info if x[0] == "H")
        x_h = next(x[2] for x in info if x[0] == "x")
        fits = "FITS!" if len(b) <= STOCK_ASCII_END else f"+{len(b)-STOCK_ASCII_END} B over"
        print(f"  {name:12s}: {len(b):4d} B ({fits:12s}) | H_h={cap_h:2d}px, x_h={x_h:2d}px")
        results[name] = (m, b)

    # Pick the best fitting DM Sans Regular & Medium for side-by-side preview
    best_reg = next((k for k in ("Regular_19", "Regular_18") if len(results[k][1]) <= STOCK_ASCII_END), "Regular_18")
    best_med = next((k for k in ("Medium_18", "Medium_17") if len(results[k][1]) <= STOCK_ASCII_END), "Medium_17")

    # Save 3-way watch UI mockup: Stock | DM Sans Regular | DM Sans Medium
    m_stock = render_ui_mock(stock_met, stock_bmp, "Stock Font")
    m_reg = render_ui_mock(*results[best_reg], f"DM Sans {best_reg}")
    m_med = render_ui_mock(*results[best_med], f"DM Sans {best_med}")
    combo = Image.new("RGB", (240 * 3 + 16, 286), (40, 44, 52))
    combo.paste(m_stock, (0, 0))
    combo.paste(m_reg, (248, 0))
    combo.paste(m_med, (496, 0))
    ui_path = OUT_DIR / "stock_vs_dmsans_ui.png"
    combo.save(ui_path)

    # Save glyph-sheet comparison (Stock vs best_med)
    s1 = render_glyph_sheet(stock_met, stock_bmp, f"STOCK ASCII ({STOCK_ASCII_END} B)")
    s2 = render_glyph_sheet(*results[best_med], f"DM SANS {best_med} ({len(results[best_med][1])} B)")
    gs = Image.new("RGB", (s1.width * 2 + 12, s1.height), (40, 44, 52))
    gs.paste(s1, (0, 0))
    gs.paste(s2, (s1.width + 12, 0))
    gs_path = OUT_DIR / "stock_vs_dmsans_glyphs.png"
    gs.save(gs_path)

    # Save candidate binary patch files (not flashed!)
    out_m = Path(r"D:\voxx-watch\mcu_re\dmsans_ascii_metrics.bin")
    out_b = Path(r"D:\voxx-watch\mcu_re\dmsans_ascii_bitmaps.bin")
    out_m.write_bytes(results[best_med][0])
    out_b.write_bytes(results[best_med][1])
    print(f"Saved previews: {ui_path}, {gs_path}")
    print(f"Selected candidate: {best_med} ({len(results[best_med][1])} B / {STOCK_ASCII_END} B budget)")


if __name__ == "__main__":
    main()
