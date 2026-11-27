#!/usr/bin/env python3
"""news-image-20261127 v1 — MID-DAY edition. Emerald Ledger theme.
Python 3.13 stdlib only. No network. Deterministic output.
Reads atlas.png + metrics.json from its own directory, writes entry.png
to $MAKEFUN_OUTPUT_DIR (fallback /output).
Text is rendered from a real-TTF glyph atlas (Liberation Sans Bold,
OFL — see OFL.txt). All strings are measured from the atlas metrics.
"""
import json
import math
import os
import struct
import sys
import zlib

W, H = 1024, 1024

# ---- theme: Emerald Ledger ----
PAPER = (246, 244, 236)
GREEN = (14, 59, 46)
GREEN_D = (9, 43, 33)
GREEN_M = (27, 84, 63)
BRASS = (176, 141, 60)
BRASS_L = (203, 172, 96)
SAGE = (223, 232, 221)
SAGE_D = (168, 196, 172)
BURG = (122, 31, 43)
BURG_L = (150, 48, 60)
# ---- improvement pass (colour system): one accent per category, used
# consistently in kicker chips, headlines, stat numbers, timeline times
# and map pins. Greens stay dominant; accents are the supporting cast.
SLATE = (43, 74, 122)      # markets / economy
TEAL = (14, 95, 92)        # other (disaster, trial, trade, election-adjacent)
AMBER = (199, 125, 10)     # energy (bright, decoration only)
AMBER_D = (158, 98, 8)     # energy (dark enough for text / pins / chips)
OCEAN = (213, 232, 236)    # map ocean wash
LANDG = (110, 168, 132)    # map land dots, soft emerald
GRIDLN = (178, 198, 200)   # map dotted lat/lon grid
TINT_GREEN = (226, 238, 228)
TINT_SLATE = (221, 231, 241)
TINT_BURG = (241, 223, 225)
TINT_AMBER = (248, 236, 206)
TINT_TEAL = (220, 237, 235)
# category -> display colour (text / chip / pin fill)
CAT_COL = {"POL": GREEN, "MKT": SLATE, "WAR": BURG, "NRG": AMBER_D, "OTH": TEAL}
CAT_TINT = {"POL": TINT_GREEN, "MKT": TINT_SLATE, "WAR": TINT_BURG,
            "NRG": TINT_AMBER, "OTH": TINT_TEAL}
CREAM = (246, 244, 236)
INK = (26, 28, 26)
MUT = (92, 94, 84)
CARD = (255, 253, 245)
RED = (163, 31, 45)
WHITE = (255, 255, 255)

HERE = os.path.dirname(os.path.abspath(__file__))


# ---------- PNG decode (atlas, RGBA/RGB 8-bit) ----------
def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_png(path):
    with open(path, "rb") as f:
        data = f.read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos, w, h, bitd, ctype = 8, 0, 0, 0, 0
    idat = bytearray()
    plte = None
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            w, h, bitd, ctype = struct.unpack(">IIBB", chunk[:10])
        elif typ == b"PLTE":
            plte = chunk
        elif typ == b"IDAT":
            idat += chunk
        elif typ == b"IEND":
            break
        pos += 12 + ln
    assert bitd == 8
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    raw = zlib.decompress(bytes(idat))
    stride = w * ch
    px = bytearray(w * h * 4)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        ft = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if ft == 1:
            for i in range(ch, stride):
                line[i] = (line[i] + line[i - ch]) & 255
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ft == 3:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                a = line[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                line[i] = (line[i] + _paeth(a, b, c)) & 255
        for x in range(w):
            o = (y * w + x) * 4
            s = x * ch
            if ctype == 6:
                px[o:o + 4] = line[s:s + 4]
            elif ctype == 2:
                px[o:o + 3] = line[s:s + 3]
                px[o + 3] = 255
            elif ctype == 0:
                px[o] = px[o + 1] = px[o + 2] = line[s]
                px[o + 3] = 255
            elif ctype == 4:
                px[o] = px[o + 1] = px[o + 2] = line[s]
                px[o + 3] = line[s + 1]
            elif ctype == 3:
                r, g, b = plte[s * 3:s * 3 + 3]
                px[o], px[o + 1], px[o + 2], px[o + 3] = r, g, b, 255
        prev = line
    return w, h, px


def encode_png(w, h, rgb):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(typ, payload):
        c = struct.pack(">I", len(payload)) + typ + payload
        return c + struct.pack(">I", zlib.crc32(typ + payload) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


# ---------- canvas ----------
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)
        for i in range(0, len(self.px), 3):
            self.px[i], self.px[i + 1], self.px[i + 2] = bg

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            o = (y * self.w + x) * 3
            self.px[o], self.px[o + 1], self.px[o + 2] = c

    def blend(self, x, y, c, a):
        if 0 <= x < self.w and 0 <= y < self.h and a > 0:
            o = (y * self.w + x) * 3
            ia = 255 - a
            self.px[o] = (c[0] * a + self.px[o] * ia) // 255
            self.px[o + 1] = (c[1] * a + self.px[o + 1] * ia) // 255
            self.px[o + 2] = (c[2] * a + self.px[o + 2] * ia) // 255

    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        for yy in range(y0, y1):
            o = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                self.px[o], self.px[o + 1], self.px[o + 2] = c
                o += 3

    def hline(self, x, y, w, c, t=1):
        self.rect(x, y, w, t, c)

    def vline(self, x, y, h, c, t=1):
        self.rect(x, y, t, h, c)

    def frame(self, x, y, w, h, c, t=1):
        self.hline(x, y, w, c, t)
        self.hline(x, y + h - t, w, c, t)
        self.vline(x, y, h, c, t)
        self.vline(x + w - t, y, h, c, t)

    def line(self, x0, y0, x1, y1, c, t=1):
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        while True:
            for a in range(t):
                for b in range(t):
                    self.set(x0 + a - t // 2, y0 + b - t // 2, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, c, fill=True):
        for y in range(cy - r, cy + r + 1):
            for x in range(cx - r, cx + r + 1):
                d = (x - cx) ** 2 + (y - cy) ** 2
                if fill:
                    if d <= r * r:
                        self.set(x, y, c)
                else:
                    if abs(math.sqrt(d) - r) < 0.9:
                        self.set(x, y, c)

    def poly(self, pts, c):
        # scanline fill
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                for x in range(int(math.ceil(xs[i])), int(xs[i + 1]) + 1):
                    self.set(x, y, c)


# ---------- atlas text ----------
class Atlas:
    def __init__(self, path, metrics_path):
        self.aw, self.ah, self.px = decode_png(path)
        with open(metrics_path, "r", encoding="utf-8") as f:
            self.m = json.load(f)
        self.g = self.m["glyphs"]

    def glyph(self, size, ch):
        g = self.g.get("%d:%d" % (size, ord(ch)))
        if g is None:
            g = self.g.get("%d:63" % size)  # '?'
        return g

    def width(self, size, text):
        return sum(self.glyph(size, ch)[4] for ch in text)

    def draw(self, cv, x, y_base, size, text, color):
        cx = x
        for ch in text:
            g = self.glyph(size, ch)
            ax, ay, gw, gh, adv, dx, dy = g
            if gw > 0 and gh > 0:
                for yy in range(gh):
                    sy = y_base + dy + yy
                    if sy < 0 or sy >= cv.h:
                        continue
                    for xx in range(gw):
                        a = self.px[((ay + yy) * self.aw + ax + xx) * 4 + 3]
                        if a:
                            cv.blend(cx + dx + xx, sy, color, a)
            cx += adv
        return cx


def wrap(atlas, size, text, max_w):
    words = text.split(" ")
    lines, cur = [], ""
    for wd in words:
        trial = wd if not cur else cur + " " + wd
        if atlas.width(size, trial) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def draw_lines(cv, atlas, x, y, size, lines, color, lh):
    for i, ln in enumerate(lines):
        atlas.draw(cv, x, y + i * lh + size, size, ln, color)
    return y + len(lines) * lh

# ---------- content ----------
STATS = [
    ("$96.19", "BRENT CRUDE", "01:40 GMT -0.39% · SETTLE $96.57", AMBER_D),
    ("€45bn", "UKRAINE LOAN", "BACKED BY 24 · NOT APPROVED", GREEN),
    ("2.9%", "TOKYO CORE CPI", "NOV, HIGHEST SINCE JULY 2025", SLATE),
    ("57,747", "NIKKEI 225", "FRI, +0.43%", SLATE),
    ("7", "KILLED IN GAZA STRIKES", "INCL. DEPUTY MINISTER", BURG),
    ("24", "STATES BACK UKRAINE LOAN", "BULGARIA: NON-MILITARY ONLY", GREEN),
]

TIMELINE = [
    ("22:00 UTC 26 NOV", "Brent settles $96.57 (+$1.96), strongest since 6 Nov.", AMBER_D),
    ("~23:00 UTC 26 NOV", "EU summit ends early after 12h; no deal, day 2 off.", GREEN),
    ("23:30 UTC 26 NOV", "Tokyo core CPI 2.9% for Nov, highest since Jul 2025.", SLATE),
    ("00:00 UTC 27 NOV", "Asia opens higher; MSCI Asia Pacific +0.6%, day two.", SLATE),
    ("00:17 UTC 27 NOV", "Israeli drone strike kills 3 Palestinians in Gaza City.", BURG),
    ("01:40 UTC 27 NOV", "Brent $96.19 in Friday trading, near the month's high.", AMBER_D),
]

SUBDECK = [
    ("EU summit ends early with no deal — day two cancelled", GREEN),
    ("Brent holds near $96 after Thursday's $96.57 settle", AMBER_D),
    ("Gaza strikes kill 7, including deputy minister", BURG),
]

LEADS = [
    {
        "kicker": "BRUSSELS · EU SUMMIT",
        "headline": "EU summit ends early with no deal",
        "body": "Special European Council, Thu 26 Nov: after 12 hours leaders broke off late Thursday with NO deal on the €1.582tn 2028–2034 budget or the €45bn Ukraine loan for 2027; day two was CANCELLED. 24 states backed the loan; Bulgaria backs only the non-military part. Meloni: “We're light-years away.”",
        "source": "Sources: Euronews, Reuters",
        "tag": "CONFIRMED",
        "art": "summit",
        "cat": "POL",
    },
    {
        "kicker": "GULF · OIL",
        "headline": "Brent holds near $96 after Thursday's $96.57 settle",
        "body": "Brent $96.19 at 01:40 GMT Fri (-38¢, -0.39%), near the month's high, after settling Thu at $96.57 (+$1.96). Drivers: Houthi strikes on Saudi energy sites (Ras Tanura, Jazan, Riyadh) and an IRGC claim of 2 tankers hit by mines near Khasab port — CLAIM, NOT CONFIRMED. A Houthi rocket strike on a Saudi refinery killed 1.",
        "source": "Source: Reuters",
        "tag": "REPORTED",
        "art": "oil",
        "cat": "NRG",
    },
    {
        "kicker": "GAZA · WAR",
        "headline": "Israeli strikes kill 7 including deputy minister",
        "body": "Israeli strikes and artillery fire killed 7 Palestinians, including the deputy minister of education; an Israeli drone strike killed 3 in Gaza City overnight. Defence Minister Katz warned of a Gaza operation that may displace 1,000,000 Palestinians. Kushner urged Israel to abandon a “permanent war mindset”.",
        "source": "Sources: wire summaries",
        "tag": "REPORTED",
        "art": "gaza",
        "cat": "WAR",
    },
]

GRID = [
    ("SEOUL / TOKYO · MARKETS", "Asia extends rebound for a second day",
     "MSCI Asia Pacific +0.6%; Nikkei +0.43% to 57,747; Topix +0.85%; Kospi +0.67%; ASX +0.32%.",
     "Reuters", "CONFIRMED", "nikkei", "MKT"),
    ("TOKYO · ECONOMY", "Tokyo core CPI 2.9%, highest since July 2025",
     "Tokyo prices ex fresh food +2.9% y/y in Nov (from 2.6%), below 3.0% expected; core-core +2.5%.",
     "Ministry of Internal Affairs", "CONFIRMED", "cpi", "MKT"),
    ("KYIV · WAR", "Ukraine's deep strikes and Russia's answer",
     "Announced Wed 25 Nov: five warplanes damaged — three MiG-31s and two Su-34s — at Savasleyka base. NOT verified.",
     "Al Jazeera", "REPORTED", "jet", "WAR"),
    ("NEW YORK · MARKETS", "Black Friday as Wall Street reopens",
     "US markets reopen Fri for a shortened session; S&P/Nasdaq futures +1%. November discounts larger than last year.",
     "Reuters", "CONFIRMED", "bag", "MKT"),
    ("GOLD · MARKETS", "Gold steadies near $3,561 after Wednesday's plunge",
     "Gold ~$3,561 Fri morning, steady after Wed's crash below $3,500 (low $3,426.53). Silver ~$41.32; Bitcoin ~$60,600.",
     "FXStreet", "CONFIRMED", "gold", "NRG"),
    ("MANILA · VOLCANO", "Mayon stays at Alert Level 3; 1,400+ in shelters",
     "Mayon (Albay) at Alert Level 3 per PHIVOLCS; 1,400+ evacuated 1–2 Nov remain in shelters; six-km zone enforced.",
     "NDRRMC", "CONFIRMED", "volcano", "OTH"),
    ("HANOI · TRADE", "Vietnam rushes to close US trade deal as 35% tariff looms",
     "Vietnam hurries to close a US deal as the proposed 35% USTR tariff (25 Nov) threatens clothing and footwear exports.",
     "Wire summaries", "CONFIRMED", "trade", "OTH"),
    ("BELGRADE · ELECTION", "Serbia sets presidential election for 27 December",
     "Serbia declared a presidential election for 27 December after students won the parliamentary elections.",
     "Wire summary", "REPORTED", "ballot", "POL"),
    ("BAGHDAD · TRIAL", "Iraq sentences 8 French IS militants to life",
     "An Iraqi court sentenced eight French nationals to life for joining the Islamic State group; trials continue.",
     "Wire summary", "REPORTED", "court", "OTH"),
    ("BANGKOK · ACCIDENT", "Thai oil refinery blast injures 7, four seriously",
     "A blast at a Thai oil refinery injured seven people, four seriously.",
     "Wire summary", "REPORTED", "factory", "NRG"),
]

ALSO = [
    ("Washington", "Trump calls on Putin to end “military aggression” in Europe; Trump and NATO's chief talked Ukraine, Iran."),
    ("Brussels", "Parliament already rejected Costa's budget plan (0.97% of EU GNI); all 27 plus Parliament must agree."),
    ("Moscow", "Ukrainian intelligence: Kim suspends military aid for the Kremlin; Putin advocates broad AI in Russia."),
    ("Kyiv", "Latvia's Rinkēvičs: a pivotal change in the war could occur in 2027 if Ukraine endures through the winter."),
    ("Gaza", "Kushner urges Israel to abandon a “permanent war mindset”; calls Russia's war Europe's “indirect war”."),
    ("Gulf", "IRGC claim: two tankers hit mines near Khasab and caught fire (unverified); a third vessel was reportedly hit."),
    ("Kuwait", "Four injured in an Iranian attack on a critical site; two Italians killed as Iran ramps up attacks."),
    ("Paris", "France seeks independence in critical minerals; students plan nationwide protests over education reforms."),
    ("Berlin", "Audi reports a significant profit decline amid a weak China market."),
    ("Warsaw", "Poland to enforce an eastern flight ban by end-January; Czech president urges NATO to down Russian missiles."),
    ("Brasília", "Bradesco chairman Trabuco is set to become Brazil's finance minister."),
    ("Wellington", "Final New Zealand election results set to confirm the parliament make-up."),
    ("Yerevan", "Armenia plans a full exit of Russian military personnel from the border in the coming years, the PM said."),
    ("Vilnius", "Lithuania detained five people on suspicion of working with Russian state broadcaster VGTRK."),
    ("Geneva", "UN backs Palestinian financial recovery; world ocean trade to flatline in 2026, a UN agency expects."),
    ("Damascus", "US congratulates Syria on Captagon confiscations and the capture of Iranian arms."),
    ("Paris", "French national industrial producer prices rose 9.6% in October."),
    ("Conakry", "Guinea urges Conakry residents to clean up rubbish before the end of December."),
    ("Khartoum", "Sudan dismisses Addis Ababa's initiative to resolve its war."),
    ("Nairobi", "A Kenyan court stops construction of a US-backed Ebola isolation facility."),
    ("Singapore", "Singapore and French group CMA CGM explore a cleaner-fuel trial to test emissions savings."),
    ("Hong Kong", "Hong Kong marks the first anniversary of the devastating high-rise fire."),
    ("London", "UK to get “Swiss-like” consultative rights under EU deals; European states join to buy BAE vehicles."),
]

DATE_CHECK = ("Cut-off ~02:30 UTC, Friday 27 November 2026. MID-DAY: the EU summit ending early with no deal and day two cancelled, "
    "Brent holding near $96 after Thursday's $96.57 settle, Tokyo core CPI at 2.9%, Asia's second-day rebound, and the overnight Gaza strikes. "
    "LEFT OUT (covered in the 26 Nov editions): the Bank of Korea's hike to 3.25%, the nor'easter knocking out power for 250,000+ and moving the Macy's parade to Saturday, "
    "the Kyiv strike toll of 7, the full USTR tariff detail, gold near $3,580, the Egypt tanker fire (31 killed), the Netanyahu charges, Japan services PPI +4.2%, Australia CPI 3.8%, and Kim's tactical nuclear order. "
    "LEFT OUT (reported 25 Nov, not carried): Ukraine's Savasleyka air-base claim (five jets damaged — unverified), the Shenzhou-24 docking, the Cartagena hostage rescue, Dell's $132.3bn backlog, US Q3 GDP 4.3% and Oct core PCE 3.3%. "
    "STILL TO COME (after press time): the EU's next summit (17–18 Dec), the OPEC+ meeting (Sun 29 Nov), US markets reopening Friday (shortened session), the Macy's parade (Sat 28 Nov), Eurozone CPI and China PMI.")

SOURCES_LINE = "Sources: Reuters, Euronews, Al Jazeera, RTTNews, NDTV Profit, MoneyToday, MarketWatch. Cut-off ~02:30 UTC, Friday 27 November 2026."

PINS = [
    ("Brussels", 50.85, 4.35), ("Ras Tanura", 26.64, 50.06),
    ("Riyadh", 24.71, 46.68), ("Khasab (Hormuz)", 26.18, 56.24),
    ("Taipei", 25.03, 121.56), ("Seoul", 37.57, 126.98),
    ("Tokyo", 35.68, 139.69), ("New Delhi", 28.61, 77.21),
    ("Kyiv", 50.45, 30.52), ("Gaza", 31.50, 34.47),
    ("Mayon (Philippines)", 13.26, 123.69), ("Baghdad", 33.31, 44.36),
    ("Bangkok", 13.76, 100.50),
]

# pin category per PINS entry, in the same order — colours match the
# kicker-chip categories (POL politics, NRG energy, MKT markets,
# WAR war, OTH other). Lat/lon values above are NOT touched.
PIN_CAT = ["POL", "NRG", "NRG", "NRG", "MKT", "MKT", "MKT", "MKT",
           "WAR", "WAR", "OTH", "OTH", "NRG"]

# coarse continent polygons (lon, lat) — land mask for the dotted map
LAND = [
    [(-168, 66), (-165, 60), (-158, 58), (-152, 60), (-140, 60), (-135, 58), (-130, 54), (-125, 49), (-124, 42), (-120, 34), (-114, 29), (-110, 24), (-105, 20), (-97, 16), (-94, 17), (-90, 14), (-86, 12), (-83, 9), (-80, 8), (-79, 9), (-82, 13), (-84, 16), (-87, 21), (-90, 21), (-91, 19), (-97, 26), (-93, 30), (-89, 30), (-84, 30), (-81, 25), (-80, 32), (-76, 35), (-75, 39), (-74, 40), (-70, 42), (-68, 44), (-65, 44), (-60, 47), (-55, 52), (-60, 55), (-65, 60), (-68, 58), (-78, 62), (-85, 66), (-92, 66), (-95, 69), (-110, 68), (-125, 70), (-140, 70), (-155, 71), (-165, 68)],
    [(-58, 64), (-52, 60), (-43, 60), (-40, 64), (-32, 68), (-22, 70), (-20, 74), (-25, 78), (-35, 80), (-50, 80), (-58, 76), (-62, 70)],
    [(-80, 9), (-77, 4), (-80, -3), (-81, -6), (-77, -12), (-72, -18), (-70, -23), (-70, -30), (-72, -37), (-73, -44), (-74, -50), (-70, -54), (-66, -55), (-68, -50), (-65, -45), (-62, -40), (-58, -35), (-52, -32), (-48, -28), (-41, -23), (-39, -17), (-35, -9), (-35, -6), (-40, -3), (-44, -2), (-50, 0), (-53, 4), (-58, 6), (-62, 9), (-68, 11), (-72, 12), (-77, 8)],
    [(-6, 35), (-10, 31), (-15, 27), (-17, 21), (-17, 15), (-15, 11), (-12, 8), (-8, 5), (-4, 5), (0, 6), (6, 4), (9, 4), (9, -1), (12, -5), (13, -10), (12, -18), (14, -22), (16, -28), (19, -34), (26, -34), (32, -29), (35, -24), (40, -16), (40, -10), (42, -4), (46, -1), (51, 2), (51, 11), (48, 11), (44, 13), (43, 12), (40, 15), (38, 18), (37, 22), (35, 28), (34, 31), (32, 31), (30, 32), (25, 32), (20, 32), (15, 32), (11, 34), (10, 37), (6, 37)],
    [(44, -16), (47, -15), (50, -16), (49, -20), (45, -25), (43, -22)],
    [(-10, 36), (-9, 43), (-2, 44), (-1, 46), (-4, 48), (-1, 50), (2, 51), (4, 53), (8, 55), (8, 57), (10, 59), (6, 62), (12, 66), (18, 69), (25, 71), (30, 70), (35, 68), (40, 68), (45, 68), (55, 69), (65, 69), (70, 72), (75, 73), (80, 73), (85, 75), (95, 76), (105, 77), (110, 74), (115, 73), (125, 72), (135, 72), (145, 72), (155, 70), (162, 68), (170, 66), (178, 65), (178, 62), (170, 60), (162, 60), (158, 56), (156, 52), (150, 60), (142, 55), (140, 50), (135, 45), (130, 42), (127, 40), (126, 38), (122, 38), (120, 32), (122, 28), (118, 25), (112, 22), (108, 18), (106, 10), (104, 9), (101, 8), (100, 7), (98, 10), (97, 16), (94, 17), (92, 21), (89, 22), (86, 20), (83, 18), (80, 15), (80, 10), (77, 8), (76, 10), (73, 16), (70, 20), (68, 22), (66, 25), (62, 25), (58, 25), (56, 26), (54, 26), (52, 28), (50, 29), (48, 30), (48, 29), (50, 26), (52, 24), (54, 24), (56, 24), (57, 22), (59, 22), (58, 20), (55, 17), (52, 15), (48, 14), (44, 13), (42, 15), (40, 15), (39, 21), (38, 24), (36, 28), (35, 31), (36, 36), (34, 36), (30, 36), (27, 37), (26, 38), (23, 36), (22, 37), (20, 39), (19, 42), (18, 40), (15, 40), (13, 41), (12, 44), (10, 44), (8, 44), (7, 44), (3, 43), (0, 40), (-2, 37), (-6, 36), (-9, 37)],
    [(-5, 50), (-3, 53), (-5, 56), (-3, 58), (-1, 57), (0, 53), (1, 51)],
    [(130, 31), (132, 33), (134, 34), (136, 35), (138, 35), (140, 36), (141, 39), (141, 41), (142, 44), (143, 42), (141, 40), (139, 38), (137, 37), (135, 34), (133, 34), (131, 32)],
    [(109, 1), (110, -2), (113, -3), (117, -1), (119, 1), (117, 5), (115, 6), (111, 4)],
    [(95, 5), (98, 3), (100, 0), (102, -3), (104, -5), (106, -6), (104, -4), (101, 0), (97, 4)],
    [(105, -6), (108, -7), (112, -7), (114, -8), (110, -8), (106, -7)],
    [(131, -1), (135, -2), (138, -3), (141, -3), (144, -4), (147, -6), (150, -8), (146, -8), (142, -8), (138, -8), (134, -4)],
    [(113, -22), (114, -30), (115, -33), (118, -35), (124, -33), (129, -32), (132, -32), (135, -35), (138, -35), (140, -38), (145, -38), (150, -37), (153, -32), (153, -27), (150, -23), (146, -19), (142, -15), (142, -11), (137, -12), (135, -15), (132, -12), (130, -13), (126, -14), (122, -17), (118, -20)],
    [(167, -45), (170, -43), (173, -41), (175, -38), (178, -38), (176, -40), (174, -41), (172, -43), (168, -46)],
    [(-22, 64), (-18, 63), (-14, 64), (-15, 66), (-20, 66), (-24, 65)],
]


def on_land(lon, lat):
    inside = False
    for poly in LAND:
        n = len(poly)
        j = n - 1
        for i in range(n):
            xi, yi = poly[i]
            xj, yj = poly[j]
            if (yi > lat) != (yj > lat):
                x = xi + (lat - yi) * (xj - xi) / (yj - yi)
                if lon < x:
                    inside = not inside
            j = i
        if inside:
            return True
    return False

# ---------- illustrations ----------
def art_summit(cv, atlas, x, y, w, h):
    # Long council table, read as a summit table — NOT bars.
    # Nine flag poles behind the table, chairs seated behind it, a
    # wooden tabletop with legs, and the cancelled DAY 2 sign standing
    # on the table at the right.
    cv.rect(x, y, w, h, TINT_GREEN)
    cv.rect(x, y + h - 3, w, 3, (203, 196, 178))  # floor
    # flag poles + small coloured flags (varied heights, thin poles)
    flag_cols = [SLATE, BURG, AMBER, TEAL, GREEN, BURG, SLATE, AMBER, TEAL]
    for i in range(9):
        px = x + 18 + i * ((w - 36) // 9)
        top = y + 3 + (i % 3) * 2
        cv.vline(px, top, (y + 15) - top, (90, 90, 86), 1)
        cv.rect(px + 1, top, 8, 5, flag_cols[i])
    # chairs seated behind the table
    for i in range(9):
        cx = x + 14 + i * ((w - 36) // 9)
        cv.rect(cx, y + 16, 9, 7, GREEN_M)
        cv.rect(cx + 1, y + 14, 7, 2, GREEN_D)
    # wooden tabletop with brass edge + legs
    cv.rect(x + 6, y + 23, w - 12, 5, (138, 106, 59))
    cv.hline(x + 6, y + 23, w - 12, BRASS_L, 1)
    cv.rect(x + 12, y + 28, 4, h - 28 - 3, (110, 84, 46))
    cv.rect(x + w - 16, y + 28, 4, h - 28 - 3, (110, 84, 46))
    # DAY 2 sign standing on the table, cancelled with a red slash
    sx, sy = x + w - 66, y + 5
    cv.rect(sx, sy, 56, 15, WHITE)
    cv.frame(sx, sy, 56, 15, BURG, 1)
    atlas.draw(cv, sx + 5, sy + 11, 9, "DAY 2", BURG)
    cv.line(sx + 2, sy + 13, sx + 54, sy + 2, RED, 2)


def art_oil(cv, x, y, w, h):
    cv.rect(x, y, w, h, TINT_AMBER)
    # derrick
    bx, by = x + 12, y + h - 4
    cv.line(bx, by, bx + 9, y + 6, GREEN, 3)
    cv.line(bx + 18, by, bx + 9, y + 6, GREEN, 3)
    cv.line(bx + 3, by - 9, bx + 15, by - 9, GREEN, 2)
    cv.line(bx + 5, by - 16, bx + 13, by - 16, GREEN, 2)
    cv.circle(bx + 9, y + 3, 3, (176, 141, 60))
    # price line: rise then flat
    pts = [(x + 40, y + h - 8), (x + 80, y + h - 20), (x + 120, y + 14),
           (x + 160, y + 11), (x + 200, y + 11), (x + w - 10, y + 12)]
    for a, b in zip(pts, pts[1:]):
        cv.line(a[0], a[1], b[0], b[1], BURG, 2)
    cv.circle(pts[2][0], pts[2][1], 3, BURG)


def art_gaza(cv, x, y, w, h):
    cv.rect(x, y, w, h, TINT_BURG)
    # skyline silhouette
    base = y + h - 6
    for bx, bw, bh in [(10, 18, 20), (32, 14, 30), (50, 20, 16), (74, 12, 26),
                       (90, 18, 20), (112, 14, 28), (130, 20, 18)]:
        cv.rect(x + bx, base - bh, bw, bh, (60, 70, 66))
    # warning triangle
    tx, ty = x + w - 52, y + 6
    cv.poly([(tx, ty + 22), (tx + 22, ty + 22), (tx + 11, ty)], (176, 141, 60))
    cv.poly([(tx + 3, ty + 20), (tx + 19, ty + 20), (tx + 11, ty + 4)], (122, 31, 43))
    cv.rect(tx + 10, ty + 9, 2, 7, CREAM)
    cv.rect(tx + 10, ty + 17, 2, 2, CREAM)
    # displaced-people arrow
    cv.line(x + w - 110, y + h - 12, x + w - 70, y + h - 12, GREEN, 2)
    cv.line(x + w - 70, y + h - 12, x + w - 78, y + h - 17, GREEN, 2)
    cv.line(x + w - 70, y + h - 12, x + w - 78, y + h - 7, GREEN, 2)


def art_icon(cv, kind, x, y, w, h):
    tint = {"nikkei": TINT_SLATE, "cpi": TINT_SLATE, "jet": TINT_BURG,
            "bag": TINT_SLATE, "gold": TINT_AMBER, "volcano": TINT_TEAL,
            "trade": TINT_TEAL, "ballot": TINT_GREEN, "court": TINT_TEAL,
            "factory": TINT_AMBER}[kind]
    cv.rect(x, y, w, h, tint)
    mid = y + h // 2
    if kind == "nikkei":
        for i, bh in enumerate([5, 8, 11, 14]):
            cv.rect(x + 8 + i * 9, mid + 8 - bh, 6, bh, GREEN)
        cv.line(x + 6, mid - 6, x + 44, mid - 12, BURG, 2)
        cv.line(x + 44, mid - 12, x + 38, mid - 11, BURG, 2)
        cv.line(x + 44, mid - 12, x + 43, mid - 6, BURG, 2)
    elif kind == "cpi":
        cv.line(x + 8, mid + 4, x + 22, mid - 6, GREEN, 2)
        cv.line(x + 22, mid - 6, x + 40, mid + 2, GREEN, 2)
        cv.circle(x + 22, mid - 6, 2, BURG)
    elif kind == "jet":
        cv.poly([(x + 6, mid + 3), (x + 34, mid - 4), (x + 46, mid), (x + 34, mid + 5)], GREEN)
        cv.poly([(x + 20, mid - 2), (x + 26, mid - 9), (x + 30, mid - 2)], GREEN)
        cv.poly([(x + 20, mid + 3), (x + 26, mid + 9), (x + 30, mid + 3)], GREEN)
    elif kind == "bag":
        cv.rect(x + 14, mid - 4, 22, 14, BURG)
        cv.line(x + 19, mid - 4, x + 19, mid - 9, BURG, 2)
        cv.line(x + 31, mid - 4, x + 31, mid - 9, BURG, 2)
        cv.line(x + 19, mid - 9, x + 31, mid - 9, BURG, 2)
    elif kind == "gold":
        cv.poly([(x + 10, mid + 6), (x + 14, mid - 5), (x + 36, mid - 5), (x + 40, mid + 6)], BRASS)
        cv.hline(x + 12, mid + 1, 26, (122, 31, 43), 1)
    elif kind == "volcano":
        cv.poly([(x + 8, mid + 7), (x + 25, mid - 9), (x + 42, mid + 7)], (90, 90, 86))
        cv.poly([(x + 21, mid - 9), (x + 29, mid - 9), (x + 25, mid - 2)], (176, 141, 60))
        cv.rect(x + 8, mid + 7, 34, 2, GREEN)
    elif kind == "trade":
        cv.rect(x + 8, mid - 6, 18, 13, WHITE)
        cv.frame(x + 8, mid - 6, 18, 13, GREEN, 1)
        cv.hline(x + 11, mid - 2, 12, GREEN, 1)
        cv.hline(x + 11, mid + 2, 12, GREEN, 1)
        cv.line(x + 28, mid + 4, x + 34, mid - 2, BURG, 2)
        cv.line(x + 34, mid - 2, x + 44, mid - 8, BURG, 2)
    elif kind == "ballot":
        cv.rect(x + 12, mid - 2, 26, 11, GREEN)
        cv.rect(x + 16, mid - 6, 18, 5, BRASS)
        cv.hline(x + 20, mid - 4, 10, GREEN_D, 1)
    elif kind == "court":
        cv.poly([(x + 10, mid - 7), (x + 25, mid - 12), (x + 40, mid - 7)], BURG)
        for cx in (12, 20, 28, 36):
            cv.rect(x + cx, mid - 6, 3, 12, GREEN)
        cv.rect(x + 10, mid + 6, 30, 2, GREEN)
    elif kind == "factory":
        cv.rect(x + 10, mid - 2, 20, 10, GREEN)
        cv.rect(x + 32, mid - 8, 4, 16, GREEN)
        cv.poly([(x + 38, mid - 6), (x + 44, mid + 2), (x + 32, mid + 2)], BURG)
        cv.rect(x + 40, mid - 3, 2, 2, WHITE)


def tag(cv, atlas, x, y, text):
    bg = GREEN if text == "CONFIRMED" else BURG
    w = atlas.width(8, text) + 8
    cv.rect(x, y, w, 11, bg)
    atlas.draw(cv, x + 4, y + 8, 8, text, CREAM)
    return w


def kicker_chip(cv, atlas, x, y, text, color, size=8):
    """Filled category chip, white bold text. Returns chip width."""
    w = atlas.width(size, text) + 10
    cv.rect(x, y, w, size + 4, color)
    atlas.draw(cv, x + 5, y + size + 2, size, text, WHITE)
    return w


def section_header(cv, atlas, x, y, w, text, color=GREEN, rule=None):
    atlas.draw(cv, x, y + 11, 12, text, color)
    tw = atlas.width(12, text)
    cv.hline(x + tw + 10, y + 6, w - tw - 10, rule or color, 2)


# ---------- map ----------
def draw_map(cv, atlas, x, y, w, h):
    cv.rect(x, y, w, h, OCEAN)
    cv.frame(x, y, w, h, GREEN, 1)
    lon0, lon1, lat0, lat1 = -180.0, 180.0, 78.0, -56.0

    def proj(lon, lat):
        px = x + 4 + (lon - lon0) / (lon1 - lon0) * (w - 8)
        py = y + 4 + (lat0 - lat) / (lat0 - lat1) * (h - 8)
        return px, py

    # dotted lat/lon grid, light tone, every 30 degrees
    for glon in range(-150, 181, 30):
        gx, _ = proj(glon, 0)
        yy = y + 6
        while yy < y + h - 4:
            cv.circle(int(gx), yy, 1, GRIDLN)
            yy += 6
    for glat in range(-30, 61, 30):
        _, gy = proj(0, glat)
        xx = x + 6
        while xx < x + w - 4:
            cv.circle(xx, int(gy), 1, GRIDLN)
            xx += 6
    step = 5
    yy = y + 6
    while yy < y + h - 4:
        xx = x + 6
        while xx < x + w - 4:
            lon = lon0 + (xx - x - 4) / (w - 8) * (lon1 - lon0)
            lat = lat0 - (yy - y - 4) / (h - 8) * (lat0 - lat1)
            if on_land(lon, lat):
                cv.circle(int(xx), int(yy), 1, LANDG)
            xx += step
        yy += step
    # Two passes: all pin fills first, then all numbers on top, so no
    # number is ever painted over by a later pin's fill (the Gulf pins
    # sit only a few pixels apart at this scale). Positions unchanged.
    for i, (name, lat, lon) in enumerate(PINS, 1):
        px, py = proj(lon, lat)
        px, py = int(px), int(py)
        cv.circle(px, py, 7, CAT_COL[PIN_CAT[i - 1]])
        cv.circle(px, py, 7, WHITE, fill=False)
    for i, (name, lat, lon) in enumerate(PINS, 1):
        px, py = proj(lon, lat)
        px, py = int(px), int(py)
        num = str(i)
        nw = atlas.width(8, num)
        atlas.draw(cv, px - nw // 2, py + 3, 8, num, WHITE)
    return proj

# ---------- page ----------
def build():
    atlas = Atlas(os.path.join(HERE, "atlas.png"),
                  os.path.join(HERE, "metrics.json"))
    cv = Canvas(W, H, PAPER)
    X, R = 16, 1008  # left, right edges; content width 992

    # 1. top strip
    cv.rect(0, 0, W, 16, GREEN_D)
    atlas.draw(cv, X, 12, 9, "THE WORLD IN ONE DAY — MID-DAY EDITION", CREAM)
    rt = "36 STORIES · 7 REGIONS · FRIDAY 27 NOVEMBER 2026"
    atlas.draw(cv, R - atlas.width(9, rt), 12, 9, rt, BRASS_L)

    # 2. masthead band
    cv.rect(0, 16, W, 48, GREEN)
    cv.hline(0, 64, W, BRASS, 3)
    atlas.draw(cv, X, 50, 36, "Friday 27 November 2026", CREAM)
    ed = "MID-DAY EDITION · CUT-OFF ~02:30 UTC"
    atlas.draw(cv, R - atlas.width(11, ed), 50, 11, ed, BRASS_L)

    # 3. sub-deck: 3 top headlines, square + headline in story colour
    y = 68
    for s, col in SUBDECK:
        cv.rect(X, y + 3, 7, 7, col)
        atlas.draw(cv, X + 13, y + 12, 13, s, col)
        y += 14
    cv.hline(X, 112, R - X, BRASS, 1)

    # 4. stats strip — big number + label in the stat's category colour
    y = 116
    cw = (R - X) // 6
    for i, (num, lab, sub, col) in enumerate(STATS):
        cx = X + i * cw
        atlas.draw(cv, cx + 4, y + 16, 20, num, col)
        atlas.draw(cv, cx + 4, y + 27, 9, lab, col)
        for j, ln in enumerate(wrap(atlas, 8, sub, cw - 10)):
            atlas.draw(cv, cx + 4, y + 36 + j * 9, 8, ln, MUT)
        if i:
            cv.vline(cx, y + 2, 34, BRASS, 1)
    cv.hline(X, 154, R - X, BRASS, 2)

    # 5. UTC timeline strip
    cv.rect(X, 158, R - X, 44, SAGE)
    cv.frame(X, 158, R - X, 44, GREEN_M, 1)
    atlas.draw(cv, X + 6, 168, 9, "THE DAY IN UTC — OVERNIGHT TO 02:30 UTC", GREEN)
    tw = (R - X) // 6
    for i, (t, txt, col) in enumerate(TIMELINE):
        cx = X + i * tw
        atlas.draw(cv, cx + 6, 178, 9, t, col)
        lines = wrap(atlas, 9, txt, tw - 12)[:2]
        draw_lines(cv, atlas, cx + 6, 180, 9, lines, INK, 10)
        if i:
            cv.vline(cx, 161, 38, (190, 200, 188), 1)

    # 6. leads — category chip, coloured headline, coloured top bar
    section_header(cv, atlas, X, 208, R - X, "TOP STORIES")
    lw = (R - X - 20) // 3
    ly, lh = 224, 185
    for i, lead in enumerate(LEADS):
        lx = X + i * (lw + 10)
        col = CAT_COL[lead["cat"]]
        cv.rect(lx, ly, lw, lh, CARD)
        cv.frame(lx, ly, lw, lh, GREEN, 1)
        cv.rect(lx + 1, ly + 1, lw - 2, 3, col)
        if lead["art"] == "summit":
            art_summit(cv, atlas, lx + 6, ly + 6, lw - 12, 36)
        elif lead["art"] == "oil":
            art_oil(cv, lx + 6, ly + 6, lw - 12, 36)
        else:
            art_gaza(cv, lx + 6, ly + 6, lw - 12, 36)
        ty = ly + 48
        kicker_chip(cv, atlas, lx + 8, ty, lead["kicker"], col, size=9)
        twd = atlas.width(8, lead["tag"]) + 8
        tag(cv, atlas, lx + lw - twd - 8, ty, lead["tag"])
        ty += 13
        hl = wrap(atlas, 15, lead["headline"], lw - 16)[:2]
        ty = draw_lines(cv, atlas, lx + 8, ty, 15, hl, col, 17)
        ty += 3
        bl = wrap(atlas, 11, lead["body"], lw - 16)[:6]
        ty = draw_lines(cv, atlas, lx + 8, ty, 11, bl, INK, 12)
        atlas.draw(cv, lx + 8, ly + lh - 11, 8, lead["source"], MUT)

    # 7. grid — category chip, coloured headline, coloured top bar
    section_header(cv, atlas, X, 415, R - X, "MORE TOP STORIES", color=SLATE)
    gw = (R - X - 32) // 5
    gh = 104
    for r in range(2):
        for c in range(5):
            k, headline, body, src, tg, kind, cat = GRID[r * 5 + c]
            col = CAT_COL[cat]
            gx = X + c * (gw + 8)
            gy = 431 + r * (gh + 3)
            cv.rect(gx, gy, gw, gh, CARD)
            cv.frame(gx, gy, gw, gh, GREEN_M, 1)
            cv.rect(gx + 1, gy + 1, gw - 2, 3, col)
            art_icon(cv, kind, gx + 5, gy + 4, gw - 10, 16)
            yy = gy + 22
            kicker_chip(cv, atlas, gx + 6, yy, k, col)
            twd = atlas.width(8, tg) + 8
            tag(cv, atlas, gx + gw - twd - 6, yy, tg)
            yy += 12
            hl = wrap(atlas, 11, headline, gw - 12)[:2]
            yy = draw_lines(cv, atlas, gx + 6, yy, 11, hl, col, 12)
            yy += 2
            bl = wrap(atlas, 9, body, gw - 12)[:3]
            yy = draw_lines(cv, atlas, gx + 6, yy, 9, bl, INK, 10)
            atlas.draw(cv, gx + 6, gy + gh - 8, 8, src, MUT)

    # 8. also-in + map
    section_header(cv, atlas, X, 648, 592, "ALSO IN — 23 MORE STORIES")
    section_header(cv, atlas, 628, 648, 380, "WHERE IT HAPPENED", color=TEAL)
    ay = 666
    colw = 292
    for col in range(2):
        items = ALSO[col * 12:(col + 1) * 12] if col == 0 else ALSO[12:]
        cx = X + col * (colw + 12)
        yy = ay
        for n, (city, txt) in enumerate(items, 14 + col * 12):
            full = "%s — %s" % (city, txt)
            lines = wrap(atlas, 9, full, colw - 20)[:2]
            atlas.draw(cv, cx, yy + 8, 9, "%d." % n, BURG)
            draw_lines(cv, atlas, cx + 20, yy, 9, lines, INK, 10)
            yy += 20
    draw_map(cv, atlas, 628, 666, 380, 140)
    # map legend + pin colour key (colours match the kicker chips)
    ly = 812
    atlas.draw(cv, 628, ly + 9, 9, "PINS — NUMBERED ON THE MAP", GREEN)
    ly += 13
    for col in range(2):
        part = PINS[col * 7:(col + 1) * 7] if col == 0 else PINS[7:]
        cx = 628 + col * 192
        yy = ly
        for i, (name, la, lo) in enumerate(part, 1 + col * 7):
            atlas.draw(cv, cx, yy + 8, 9, "%d. %s" % (i, name), INK)
            yy += 10
    key_y = ly + 70
    kx = 628
    for col, lab in ((GREEN, "Politics"), (AMBER_D, "Energy"),
                     (SLATE, "Markets"), (BURG, "War"), (TEAL, "Other")):
        cv.circle(kx + 4, key_y + 4, 4, col)
        kx += 11
        kx = atlas.draw(cv, kx, key_y + 8, 8, lab, INK)
        kx += 10

    # 9. DATE CHECK
    dy = 910
    cv.rect(X, dy, R - X, 74, GREEN)
    cv.frame(X, dy, R - X, 74, BRASS, 1)
    atlas.draw(cv, X + 8, dy + 12, 10, "DATE CHECK — WHAT THIS PAGE IS, AND IS NOT", BRASS_L)
    dlines = wrap(atlas, 9, DATE_CHECK, R - X - 16)[:5]
    draw_lines(cv, atlas, X + 8, dy + 16, 9, dlines, CREAM, 10)

    # 10. sources
    atlas.draw(cv, X, 991, 8, SOURCES_LINE, MUT)

    # 11. footer
    cv.rect(0, 1000, W, 24, GREEN_D)
    atlas.draw(cv, X, 1016, 10, "THE WORLD IN ONE DAY", CREAM)
    fr = "FRIDAY 27 NOVEMBER 2026 · ONE PAGE"
    atlas.draw(cv, R - atlas.width(10, fr), 1016, 10, fr, BRASS_L)

    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "entry.png"), "wb") as f:
        f.write(encode_png(W, H, cv.px))
    return os.path.join(outdir, "entry.png")


if __name__ == "__main__":
    print(build())
