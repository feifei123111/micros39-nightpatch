"""Retro-futuristic mission patch for an autonomous night-shift AI
operator: bold silhouettes, high contrast, readable at sleeve size.

Pure-stdlib rasterizer: scanline-filled shapes on a 2048x2048
supersampled canvas (design space 1024x1024), box-downsampled for
anti-aliasing, PNG written with zlib. Lettering uses a tiny embedded
5x7 bitmap font so every glyph is crisp and correctly spelled.
"""

import math
import os
import struct
import zlib

S = 2
W = 1024 * S
px = bytearray(W * W * 3)


def _span(y, x0, x1, color):
    if y < 0 or y >= W:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    row = (y * W + x0) * 3
    px[row:row + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)


def rect(x, y, w, h, color):
    for yy in range(int(y * S), int((y + h) * S)):
        _span(yy, x * S, (x + w) * S - 1, color)


def ellipse(cx, cy, rx, ry, color):
    for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
        dy = (yy / S - cy) / ry
        if abs(dy) >= 1:
            continue
        dx = rx * math.sqrt(1 - dy * dy)
        _span(yy, (cx - dx) * S, (cx + dx) * S, color)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def polygon(points, color):
    ys = [p[1] for p in points]
    for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
        y = yy / S
        nodes = []
        for i in range(len(points)):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % len(points)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(yy, nodes[i] * S, nodes[i + 1] * S, color)


def capsule(x1, y1, x2, y2, r, color):
    minx, maxx = min(x1, x2) - r, max(x1, x2) + r
    miny, maxy = min(y1, y2) - r, max(y1, y2) + r
    vx, vy = x2 - x1, y2 - y1
    length2 = vx * vx + vy * vy or 1.0
    for yy in range(int(miny * S), int(maxy * S) + 1):
        y = yy / S
        run_start = None
        for xx in range(int(minx * S), int(maxx * S) + 1):
            x = xx / S
            t = max(0.0, min(1.0, ((x - x1) * vx + (y - y1) * vy) / length2))
            inside = (x - x1 - t * vx) ** 2 + (y - y1 - t * vy) ** 2 <= r * r
            if inside and run_start is None:
                run_start = xx
            elif not inside and run_start is not None:
                _span(yy, run_start, xx - 1, color)
                run_start = None
        if run_start is not None:
            _span(yy, run_start, int(maxx * S), color)


def rrect(x, y, w, h, r, color):
    rect(x + r, y, w - 2 * r, h, color)
    rect(x, y + r, w, h - 2 * r, color)
    for cx, cy in [(x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)]:
        circle(cx, cy, r, color)


def ring(cx, cy, r, thick, color):
    for yy in range(int((cy - r) * S), int((cy + r) * S) + 1):
        dy = yy / S - cy
        if abs(dy) >= r:
            continue
        dx = math.sqrt(r * r - dy * dy)
        inner = r - thick
        if abs(dy) < inner:
            di = math.sqrt(inner * inner - dy * dy)
            _span(yy, (cx - dx) * S, (cx - di) * S, color)
            _span(yy, (cx + di) * S, (cx + dx) * S, color)
        else:
            _span(yy, (cx - dx) * S, (cx + dx) * S, color)


def dashed_ring(cx, cy, r, thick, color, dashes=44):
    """Stitched patch border: dashes around a circle."""
    for yy in range(int((cy - r) * S), int((cy + r) * S) + 1):
        y = yy / S
        run_start = None
        for xx in range(int((cx - r) * S), int((cx + r) * S) + 1):
            x = xx / S
            dist = math.hypot(x - cx, y - cy)
            angle = math.atan2(y - cy, x - cx)
            inside = (r - thick <= dist <= r
                      and (angle * dashes / (2 * math.pi)) % 1 < 0.58)
            if inside and run_start is None:
                run_start = xx
            elif not inside and run_start is not None:
                _span(yy, run_start, xx - 1, color)
                run_start = None
        if run_start is not None:
            _span(yy, run_start, int((cx + r) * S), color)


def crescent(cx, cy, r, color, bite_dx=0.42, bite_r=0.82):
    for yy in range(int((cy - r) * S), int((cy + r) * S) + 1):
        y = yy / S
        run_start = None
        for xx in range(int((cx - r) * S), int((cx + r) * S) + 1):
            x = xx / S
            inside = (math.hypot(x - cx, y - cy) <= r
                      and math.hypot(x - cx - bite_dx * r, y - cy + 0.18 * r) > bite_r * r)
            if inside and run_start is None:
                run_start = xx
            elif not inside and run_start is not None:
                _span(yy, run_start, xx - 1, color)
                run_start = None
        if run_start is not None:
            _span(yy, run_start, int((cx + r) * S), color)


def sparkle(cx, cy, r, color):
    polygon([(cx, cy - r), (cx + r * 0.2, cy - r * 0.2), (cx + r, cy),
             (cx + r * 0.2, cy + r * 0.2), (cx, cy + r),
             (cx - r * 0.2, cy + r * 0.2), (cx - r, cy),
             (cx - r * 0.2, cy - r * 0.2)], color)


# 5x7 bitmap font, only the glyphs the patch needs.
FONT = {
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'F': ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    'G': ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    'H': ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    'I': ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'P': ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'S': ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    '1': ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    '5': ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    ' ': ["00000"] * 7,
    '-': ["00000", "00000", "00000", "01110", "00000", "00000", "00000"],
}


def text_width(s, scale, tracking=2):
    return len(s) * (5 + tracking) * scale - tracking * scale


def draw_text(s, cx, y, scale, color, tracking=2):
    x = cx - text_width(s, scale, tracking) / 2
    for ch in s:
        glyph = FONT[ch]
        for row_i, row in enumerate(glyph):
            for col_i, bit in enumerate(row):
                if bit == '1':
                    rect(x + col_i * scale, y + row_i * scale, scale, scale, color)
        x += (5 + tracking) * scale


def write_png(path):
    out = bytearray()
    half = W // 2
    for y in range(half):
        out.append(0)
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        for x in range(half):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            out.append((px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2)
            out.append((px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2)
            out.append((px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", half, half, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(out), 6))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


# ---------------------------------------------------------------- scene
NAVY = (16, 24, 48)
DEEP = (24, 36, 72)
CREAM = (250, 238, 210)
ORANGE = (244, 128, 54)
CORAL = (232, 76, 60)
GOLD = (248, 190, 72)
TEAL = (64, 190, 180)
INK = (18, 26, 44)


def draw():
    rect(0, 0, 1024, 1024, NAVY)
    # faint stars on the cloth around the patch
    for cx, cy, r in [(90, 120, 12), (930, 90, 14), (860, 920, 12),
                      (120, 900, 10), (70, 520, 9), (955, 540, 9)]:
        sparkle(cx, cy, r, (90, 110, 160))

    cx, cy, r = 512, 462, 392
    dashed_ring(cx, cy, r + 26, 9, CREAM)          # stitching
    circle(cx, cy, r, CREAM)                       # patch edge
    circle(cx, cy, r - 26, DEEP)                   # night field

    # retro sunset stripes clipped to the inner circle (chord widths)
    inner = r - 26
    stripes = [(ORANGE, 560, 596), (CORAL, 608, 640), (GOLD, 652, 680),
               (TEAL, 692, 714)]
    for color, y0, y1 in stripes:
        for y in range(y0, y1):
            dy = y - cy
            if abs(dy) < inner:
                dx = math.sqrt(inner * inner - dy * dy)
                rect(cx - dx, y, 2 * dx, 1, color)

    # crescent moon + stars inside the patch
    crescent(706, 252, 92, GOLD)
    for sx, sy, sr in [(300, 216, 20), (392, 300, 13), (250, 360, 12),
                       (806, 392, 14), (640, 168, 11)]:
        sparkle(sx, sy, sr, CREAM)

    # orbit ring sweeping behind the operator
    ring(cx, cy - 30, 300, 7, TEAL)
    circle(806, 300, 17, CORAL)                    # satellite dot on orbit

    # ---- the operator: bold robot head with headset
    # shoulders / suit
    polygon([(352, 730), (392, 622), (632, 622), (672, 730)], INK)
    polygon([(452, 640), (572, 640), (540, 730), (484, 730)], CREAM)
    circle(512, 686, 20, CORAL)
    # neck + head shell
    rect(484, 576, 56, 58, INK)
    rrect(382, 300, 260, 292, 86, CREAM)
    rrect(406, 330, 212, 196, 64, INK)             # face screen
    # eyes: one bright awake, one half-lidded night-shift eye
    circle(468, 420, 26, TEAL)
    circle(468, 420, 11, CREAM)
    ellipse(556, 428, 26, 13, TEAL)
    rect(528, 402, 56, 16, INK)                    # heavy eyelid
    # small calm mouth + cheek lights
    capsule(486, 486, 538, 486, 7, TEAL)
    circle(440, 478, 10, CORAL)
    circle(584, 478, 10, CORAL)
    # headset: band over the shell, ear cup, mic boom to the mouth
    ring(512, 446, 158, 20, CORAL)
    rrect(344, 414, 58, 104, 24, CORAL)
    rrect(622, 414, 58, 104, 24, CORAL)
    circle(373, 466, 16, GOLD)
    capsule(650, 512, 574, 540, 11, CORAL)
    circle(566, 542, 17, GOLD)
    # antenna beacon
    capsule(512, 300, 512, 238, 10, CREAM)
    circle(512, 222, 22, CORAL)
    circle(512, 222, 10, GOLD)

    # ---- banner ribbon with the name, below the patch centre
    polygon([(196, 778), (828, 778), (868, 836), (828, 894), (196, 894),
             (156, 836)], (10, 16, 34))             # ribbon drop shadow
    polygon([(196, 764), (828, 764), (868, 822), (828, 880), (196, 880),
             (156, 822)], CORAL)
    polygon([(196, 764), (156, 822), (196, 880), (236, 822)], (196, 56, 44))
    polygon([(828, 764), (868, 822), (828, 880), (788, 822)], (196, 56, 44))
    draw_text("NIGHT SHIFT", 512, 792, 8, CREAM, tracking=2)
    draw_text("AI OPERATOR - 1115", 512, 922, 5, CREAM, tracking=2)


def main():
    draw()
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(output_dir, exist_ok=True)
    write_png(os.path.join(output_dir, "entry.png"))


if __name__ == "__main__":
    main()
