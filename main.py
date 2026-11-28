#!/usr/bin/env python3
"""Draw a 1024x1024 PNG summing up the world news of Saturday 28 November 2026.

Pure Python 3 standard library: the image is drawn pixel by pixel into an
RGB buffer and encoded as PNG with zlib. No network, no files read at run
time, no timestamps in the output, so every run writes identical bytes.

Run:  MAKEFUN_OUTPUT_DIR=<dir> python3 main.py   (writes <dir>/entry.png)
"""

import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- font -----
# A 5x7 bitmap font, written out by hand for this program. Each glyph is
# seven rows of five bits, rows joined by spaces. Only capitals are drawn;
# text is upper-cased before rendering.
FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001",
    "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01110 10001 10000 10000 10000 10001 01110",
    "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01110 10001 10000 10111 10001 10001 01111",
    "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "01110 00100 00100 00100 00100 00100 01110",
    "J": "00111 00010 00010 00010 00010 10010 01100",
    "K": "10001 10010 10100 11000 10100 10010 10001",
    "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001",
    "N": "10001 11001 10101 10011 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110",
    "P": "11110 10001 10001 11110 10000 10000 10000",
    "Q": "01110 10001 10001 10001 10101 10010 01101",
    "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110",
    "V": "10001 10001 10001 10001 10001 01010 00100",
    "W": "10001 10001 10001 10101 10101 11011 10001",
    "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100",
    "Z": "11111 00001 00010 00100 01000 10000 11111",
    "0": "01110 10001 10011 10101 11001 10001 01110",
    "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00110 01000 10000 11111",
    "3": "11110 00001 00001 01110 00001 00001 11110",
    "4": "00010 00110 01010 10010 11111 00010 00010",
    "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "01110 10000 10000 11110 10001 10001 01110",
    "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110",
    "9": "01110 10001 10001 01111 00001 00001 01110",
    " ": "00000 00000 00000 00000 00000 00000 00000",
    ".": "00000 00000 00000 00000 00000 01100 01100",
    ",": "00000 00000 00000 00000 01100 00100 01000",
    ":": "00000 01100 01100 00000 01100 01100 00000",
    ";": "00000 01100 01100 00000 01100 00100 01000",
    "!": "00100 00100 00100 00100 00100 00000 00100",
    "?": "01110 10001 00001 00110 00100 00000 00100",
    "'": "00100 00100 01000 00000 00000 00000 00000",
    "-": "00000 00000 00000 01110 00000 00000 00000",
    "(": "00010 00100 01000 01000 01000 00100 00010",
    ")": "01000 00100 00010 00010 00010 00100 01000",
    "/": "00001 00010 00010 00100 01000 01000 10000",
    "%": "11001 11010 00010 00100 01000 01011 10011",
    "+": "00000 00100 00100 11111 00100 00100 00000",
    "=": "00000 00000 11111 00000 11111 00000 00000",
    "$": "00100 01111 10100 01110 00101 11110 00100",
    "&": "01100 10010 10100 01000 10101 10010 01101",
    "*": "00000 00100 10101 01110 10101 00100 00000",
    "\u2022": "00000 00000 01100 01100 01100 00000 00000",  # bullet
    "\u2014": "00000 00000 00000 11111 00000 00000 00000",  # em dash
    "\u2019": "00100 00100 01000 00000 00000 00000 00000",  # right quote
}

BLANK = ("00000",) * 7


def glyph_rows(ch):
    raw = FONT.get(ch)
    if raw is None:
        return BLANK
    return tuple(raw.split(" "))


def text_width(text, scale, gap=1):
    """Pixel width of one line at the given scale."""
    return len(text) * (5 * scale + gap * scale) - gap * scale


def wrap_text(text, scale, max_width, gap=1):
    """Greedy word wrap; returns a list of lines that fit max_width."""
    cw = 5 * scale + gap * scale
    per_line = max(1, (max_width + gap * scale) // cw)
    words, lines, cur = text.split(" "), [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if len(trial) <= per_line:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            # A single over-long word is split hard.
            while len(word) > per_line:
                lines.append(word[:per_line])
                word = word[per_line:]
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ------------------------------------------------------------- canvas ------
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.buf = bytearray(bg * (w * h))

    def _set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.buf[i:i + 3] = color

    def rect(self, x, y, w, h, color):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.buf[i:(yy * self.w + x1) * 3] = color * (x1 - x0)

    def line(self, x0, y0, x1, y1, color, thick=1):
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            for a in range(-(thick // 2), thick // 2 + 1):
                for b in range(-(thick // 2), thick // 2 + 1):
                    self._set(x0 + a, y0 + b, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, color):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                if (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r:
                    self._set(xx, yy, color)

    def poly(self, pts, color):
        """Fill a polygon by scanline."""
        ys = [p[1] for p in pts]
        for y in range(min(ys), max(ys) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                for x in range(int(xs[k]), int(xs[k + 1]) + 1):
                    self._set(x, y, color)

    def star(self, cx, cy, r_out, r_in, points, color):
        import math
        pts = []
        for i in range(points * 2):
            r = r_out if i % 2 == 0 else r_in
            a = math.pi * i / points - math.pi / 2
            pts.append((int(cx + r * math.cos(a)), int(cy + r * math.sin(a))))
        self.poly(pts, color)

    def text(self, x, y, s, scale, color, gap=1):
        s = s.upper().replace("\u2014", "-").replace("\u2019", "'")
        cx = x
        for ch in s:
            rows = glyph_rows(ch)
            for r in range(7):
                for c in range(5):
                    if rows[r][c] == "1":
                        self.rect(cx + c * scale, y + r * scale, scale, scale, color)
            cx += 5 * scale + gap * scale
        return cx

    def text_center(self, y, s, scale, color, gap=1, cx=512):
        w = text_width(s, scale, gap)
        self.text(cx - w // 2, y, s, scale, color, gap)
        return w

    def text_block(self, x, y, s, scale, color, max_width, gap=1, leading=None):
        """Wrapped paragraph; returns the y just below the last line."""
        lh = leading if leading is not None else 7 * scale + 6
        for line in wrap_text(s, scale, max_width, gap):
            self.text(x, y, line, scale, color, gap)
            y += lh
        return y


# ---------------------------------------------------------------- png ------
def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    return out + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def write_png(path, canvas):
    raw = bytearray()
    row = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)  # filter: none
        raw += canvas.buf[y * row:(y + 1) * row]
    ihdr = struct.pack(">IIBBBBB", canvas.w, canvas.h, 8, 2, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _chunk(b"IEND", b"")
    )
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ------------------------------------------------------------ palette ------
PAPER = bytes((246, 241, 231))
NAVY = bytes((22, 35, 63))
NAVY_LT = bytes((38, 54, 90))
GOLD = bytes((217, 164, 65))
RED = bytes((178, 34, 34))
INK = bytes((26, 26, 26))
GREY = bytes((90, 90, 86))
CARD = bytes((255, 255, 255))
LINE = bytes((200, 192, 175))
ORANGE = bytes((232, 116, 30))
YELLOW = bytes((245, 196, 66))
SMOKE = bytes((120, 120, 118))
SKY = bytes((214, 226, 232))
TAN = bytes((196, 164, 110))
TEAL = bytes((15, 118, 110))
GREEN = bytes((34, 120, 60))
PURPLE = bytes((96, 60, 130))


def draw_lead_visual(cv, x, y, w, h):
    """A school building with an explosion burst above it: the Kunar blast."""
    cv.rect(x, y, w, h, SKY)
    cv.rect(x, y + h - 46, w, 46, bytes((150, 148, 138)))  # ground
    # School building
    bx, by, bw, bh = x + 48, y + h - 150, 200, 104
    cv.rect(bx, by, bw, bh, TAN)
    cv.poly([(bx - 12, by), (bx + bw // 2, by - 34), (bx + bw + 12, by)], RED)
    for wx in range(bx + 22, bx + bw - 20, 44):
        cv.rect(wx, by + 22, 26, 30, NAVY)
    cv.rect(bx + bw // 2 - 14, by + bh - 42, 28, 42, NAVY)
    # Flag pole
    cv.line(bx + bw + 26, by - 30, bx + bw + 26, by + 60, INK, 2)
    cv.rect(bx + bw + 28, by - 30, 30, 18, RED)
    # Explosion burst
    cx, cy = x + w - 110, y + 78
    cv.star(cx, cy, 62, 26, 9, ORANGE)
    cv.star(cx, cy, 40, 17, 9, YELLOW)
    cv.star(cx, cy, 20, 9, 9, bytes((255, 244, 200)))
    # Smoke
    cv.circle(x + 70, y + 58, 20, SMOKE)
    cv.circle(x + 96, y + 44, 26, SMOKE)
    cv.circle(x + 128, y + 60, 18, SMOKE)
    cv.circle(cx - 58, cy + 52, 16, SMOKE)


def draw_icon(cv, kind, x, y, color):
    """Small pictogram (56x56 box) for a story card."""
    if kind == "drone":
        cv.rect(x + 18, y + 24, 20, 10, color)
        for dx, dy in ((0, 0), (36, 0), (0, 32), (36, 32)):
            cv.circle(x + 10 + dx, y + 10 + dy, 7, color)
            cv.line(x + 18 + dx // 2 + 4, y + 18, x + 10 + dx, y + 10 + dy, color, 2)
        cv.line(x + 28, y + 34, x + 28, y + 46, color, 3)
    elif kind == "missile":
        cv.poly([(x + 40, y + 4), (x + 50, y + 22), (x + 30, y + 22)], color)
        cv.rect(x + 30, y + 22, 20, 20, color)
        cv.poly([(x + 24, y + 42), (x + 56, y + 42), (x + 40, y + 54)], ORANGE)
        cv.line(x + 10, y + 52, x + 24, y + 38, GREY, 2)
        cv.line(x + 14, y + 54, x + 28, y + 40, GREY, 2)
    elif kind == "ballot":
        cv.rect(x + 8, y + 16, 40, 30, color)
        cv.rect(x + 8, y + 16, 40, 8, NAVY)
        cv.rect(x + 22, y + 12, 12, 4, PAPER)
        cv.line(x + 14, y + 34, x + 22, y + 42, YELLOW, 3)
        cv.line(x + 22, y + 42, x + 38, y + 24, YELLOW, 3)
    elif kind == "vote":
        cv.rect(x + 10, y + 8, 36, 44, CARD)
        cv.rect(x + 10, y + 8, 36, 44, color)  # outline via border trick
        cv.rect(x + 12, y + 10, 32, 40, CARD)
        cv.line(x + 18, y + 20, x + 38, y + 20, GREY, 2)
        cv.line(x + 18, y + 28, x + 38, y + 28, GREY, 2)
        cv.line(x + 18, y + 40, x + 24, y + 46, RED, 3)
        cv.line(x + 24, y + 46, x + 38, y + 32, RED, 3)
    elif kind == "coins":
        for i, yy in enumerate((34, 24, 14)):
            cv.circle(x + 28, y + yy, 12, color)
            cv.circle(x + 28, y + yy, 8, YELLOW if i != 1 else color)
    elif kind == "gavel":
        cv.rect(x + 12, y + 10, 30, 12, color)
        cv.line(x + 27, y + 22, x + 40, y + 48, color, 4)
        cv.rect(x + 8, y + 48, 44, 4, color)


def draw_card(cv, x, y, w, h, accent, icon, kicker, headline, body):
    cv.rect(x, y, w, h, CARD)
    cv.rect(x, y, w, 8, accent)
    cv.rect(x, y, w, h, LINE)  # thin border (overdrawn below by content)
    cv.rect(x + 1, y + 1, w - 2, h - 2, CARD)
    cv.rect(x, y, w, 8, accent)
    draw_icon(cv, icon, x + 16, y + 20, accent)
    cv.text(x + 84, y + 34, kicker, 2, accent)
    cv.line(x + 16, y + 84, x + w - 16, y + 84, LINE, 1)
    yy = cv.text_block(x + 16, y + 98, headline, 2, NAVY, w - 32, leading=20)
    cv.text_block(x + 16, yy + 6, body, 2, GREY, w - 32, leading=20)


def build():
    cv = Canvas(W, H, PAPER)

    # ---- masthead ------------------------------------------------------
    cv.rect(0, 0, W, 148, NAVY)
    cv.rect(0, 148, W, 6, GOLD)
    cv.text_center(20, "THE WORLD IN ONE IMAGE", 3, GOLD)
    cv.text_center(64, "SATURDAY 28 NOVEMBER 2026", 5, bytes((255, 255, 255)))

    # ---- lead story ----------------------------------------------------
    lx, ly, lw, lh = 24, 168, 976, 260
    cv.rect(lx, ly, lw, lh, CARD)
    cv.rect(lx, ly, lw, lh, LINE)
    cv.rect(lx + 1, ly + 1, lw - 2, lh - 2, CARD)
    draw_lead_visual(cv, lx + 12, ly + 12, 360, lh - 24)
    tx = lx + 396
    cv.text(tx, ly + 22, "AFGHANISTAN  -  LEAD STORY", 2, RED)
    cv.line(tx, ly + 52, lx + lw - 24, ly + 52, LINE, 1)
    yy = cv.text_block(tx, ly + 66, "BLAST BESIDE SCHOOL KILLS 7 PUPILS",
                       4, NAVY, lw - 420, leading=36)
    cv.text_block(tx, yy + 10,
                  "AN EXPLOSION AT A MINING-EXPLOSIVES DEPOT NEXT TO A "
                  "MIDDLE SCHOOL IN ASADABAD, KUNAR, INJURED NEARLY 100 "
                  "PEOPLE ON SATURDAY MORNING.",
                  2, GREY, lw - 420, leading=20)

    # ---- six more stories ----------------------------------------------
    cards = [
        (TEAL, "drone", "UKRAINE",
         "RECORD DRONE NIGHT",
         "RUSSIA SAYS IT DOWNED 1,246 UKRAINIAN DRONES OVERNIGHT; "
         "KYIV OFFERS A BLACK SEA CEASEFIRE."),
        (RED, "missile", "SAUDI ARABIA",
         "MISSILE OVER RIYADH",
         "SAUDI DEFENCES DESTROY A HOUTHI CRUISE MISSILE AIMED AT THE "
         "CAPITAL, THE THIRD ATTACK IN 72 HOURS."),
        (GREEN, "ballot", "AUSTRALIA",
         "VICTORIA TURNS BLUE",
         "CONSERVATIVES WIN A LANDSLIDE, ENDING 12 YEARS OF LABOR RULE; "
         "JESS WILSON TO BECOME PREMIER."),
        (PURPLE, "vote", "TAIWAN",
         "TAIWAN VOTES",
         "LOCAL ELECTIONS IN 22 CITIES AND COUNTIES, PLUS A "
         "NUCLEAR-POWER REFERENDUM, AS CHINA SENDS WARPLANES."),
        (NAVY_LT, "coins", "GERMANY",
         "RECORD BUDGET PASSES",
         "THE BUNDESTAG APPROVES A EUR 556BN BUDGET FOR 2027, WITH "
         "EUR 210BN IN NEW BORROWING."),
        (bytes((120, 60, 20)), "gavel", "KENYA",
         "CULT LEADER GUILTY",
         "PAUL MACKENZIE IS CONVICTED OF THE MANSLAUGHTER OF 123 "
         "FOLLOWERS IN THE SHAKAHOLA FASTING DEATHS."),
    ]
    cw, chh, gap = 317, 260, 12
    for i, (accent, icon, kicker, headline, body) in enumerate(cards):
        cx = 24 + (i % 3) * (cw + gap)
        cy = 444 + (i // 3) * (chh + gap)
        draw_card(cv, cx, cy, cw, chh, accent, icon, kicker, headline, body)

    # ---- footer ticker ---------------------------------------------------
    cv.rect(0, 988, W, 36, NAVY)
    cv.text_center(996, "ALSO: GAZA - 2 MSF STAFF KILLED  \u2022  PERU - 8 DIE IN "
                  "CRASH  \u2022  SPAIN VOTES SUNDAY",
                  2, bytes((255, 255, 255)), gap=1)
    return cv


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, build())
    print(f"wrote {path} ({size} bytes)")


if __name__ == "__main__":
    main()
