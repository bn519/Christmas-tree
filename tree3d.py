import math
import os
import random
import shutil
import sys
import time

FPS = 24
SPIN_SPEED = 0.5
TILT = 0.28
CAM_DIST = 4.0
TREE_R = 0.42
TIERS = 5
NUM_ORNAMENTS = 45
SNOW_DENSITY = 14  # one flake per this many screen cells (lower = more snow)
GARLAND_TURNS = 4.5
MESSAGE = "MERRY CHRISTMAS MY LOVE!"
STAR_ART = [
    "    ▄█▄    ",
    "▄▄▄▄███▄▄▄▄",
    "  ▀█████▀  ",
    " ▄█▀▀ ▀▀█▄ ",
]
STAR_DROP = 2  # rows to lower the star so it sits on the tree tip
# Short twinkle lines around the star: (dx, dy, char), alternating each flicker.
STAR_RAYS = [
    [(0, -3, "|"), (-7, -1, "-"), (-6, -1, "-"), (6, -1, "-"), (7, -1, "-")],
    [(-3, -3, "\\"), (3, -3, "/"), (-5, 2, "/"), (5, 2, "\\")],
]
# Wrapping-paper colour ramps, dark to bright (xterm 256 colours).
RED = [52, 88, 124, 160, 196]
PINK = [53, 90, 127, 164, 201]
BLUE = [17, 18, 19, 20, 21, 27]
GREEN = [22, 28, 34, 40, 46]
PURPLE = [54, 55, 56, 93, 129]
ORANGE = [94, 130, 166, 202, 208]
YELLOW = [136, 142, 178, 220, 226]
CYAN = [23, 30, 37, 44, 51]

# Presents on the far left and right of the floor, sized for a ~22-row tree
# and scaled with the screen: (distance from edge, width, height,
# rows lifted off the floor (for stacking), paper colours, ribbon colour, bow?)
PRESENTS = [
    (2, 13, 6, 0, RED, 226, False),
    (4, 9, 4, 6, PINK, 231, True),
    (16, 9, 4, 0, BLUE, 231, True),
    (26, 7, 3, 0, GREEN, 196, True),
]
PRESENTS_RIGHT = [
    (2, 11, 5, 0, PURPLE, 220, True),
    (14, 13, 6, 0, ORANGE, 51, False),
    (16, 9, 4, 6, YELLOW, 196, True),
    (28, 7, 3, 0, CYAN, 201, True),
]
HINT_LINES = [
    "I'm sorry I couldn't celebrate Christmas with you this year :(",
    "I love you so much and I still hope you have a good Christmas",
]

GREENS = [22, 22, 28, 28, 34, 34, 40, 46, 82, 118]
BROWNS = [52, 94, 94, 130, 136]
ORNAMENT_COLORS = [196, 202, 226, 21, 201, 51, 129]
GOLD_DIM, GOLD, GOLD_HOT, WHITE = 136, 220, 230, 231
SNOW_COLORS = [240, 245, 250, 255]
TEXT_COLORS = [196, 208, 226, 46, 51, 21, 201]
SHADE = ".,:;=+*#%@"
RESET = "\033[0m"
PIVOT_Y = 0.45

_L = (-0.45, 0.55, 0.70)
_n = math.sqrt(sum(v * v for v in _L))
LX, LY, LZ = (v / _n for v in _L)


def radius_at(y):
    if y >= 1:
        return 0.0
    tier = (y * TIERS) % 1.0
    return TREE_R * (1.0 - y) * (0.62 + 0.38 * (1.0 - tier))


def build_scene():
    rnd = random.Random(7)
    scene = {"foliage": [], "garland": [], "ornaments": [], "trunk": [], "floor": []}

    rings = 80
    for i in range(rings):
        y = i / rings
        r = radius_at(y)
        count = max(6, int(200 * r / TREE_R))
        for k in range(count):
            a = (k + rnd.random()) / count * 2 * math.pi
            rr = r * rnd.uniform(0.8, 1.0)
            c, s = math.cos(a), math.sin(a)
            scene["foliage"].append(
                (rr * c, y + rnd.uniform(-0.005, 0.005), rr * s, c, s, rnd.uniform(-0.12, 0.12))
            )

    n = 650
    for i in range(n):
        t = i / n
        y = 0.04 + t * 0.86
        a = t * GARLAND_TURNS * 2 * math.pi
        r = radius_at(y) * 1.06 + 0.01
        scene["garland"].append((r * math.cos(a), y, r * math.sin(a), t))

    for _ in range(NUM_ORNAMENTS):
        y = 0.04 + (1 - math.sqrt(rnd.random())) * 0.85
        a = rnd.random() * 2 * math.pi
        r = radius_at(y) * 1.04 + 0.01
        scene["ornaments"].append((
            r * math.cos(a), y, r * math.sin(a),
            rnd.choice(ORNAMENT_COLORS),
            rnd.uniform(0, 2 * math.pi),
            rnd.uniform(1.5, 4.0),
        ))

    for i in range(14):
        y = -0.14 + i * 0.01
        for k in range(40):
            a = k / 40 * 2 * math.pi
            c, s = math.cos(a), math.sin(a)
            scene["trunk"].append((0.06 * c, y, 0.06 * s, c, s))

    for _ in range(900):
        a = rnd.random() * 2 * math.pi
        r = 0.12 + math.sqrt(rnd.random()) * 0.6
        ch = rnd.choice("....:'*")
        scene["floor"].append((r * math.cos(a), -0.15, r * math.sin(a), ch))

    return scene


def update_snow(snow, dt, cols, rows):
    target = max(30, cols * rows // SNOW_DENSITY)
    while len(snow) < target:
        snow.append([random.random(), random.random(), random.uniform(0.04, 0.12),
                     random.uniform(0, 6.28), random.choice(".*.:'")])
    del snow[target:]
    for f in snow:
        f[1] += f[2] * dt
        if f[1] >= 1:
            f[0], f[1] = random.random(), 0.0


def draw_presents(chars, colors, zbuf, cols, view_rows, scale, floor_row):
    """Draw presents in the same textured ASCII style as the tree:

         (\\o/)
       .===#===.
       |%%@|@%:|
       |===+===|
       |%@#|#+;|
       '---'---'
    """
    # Space beside the snowy floor (radius ~0.72, drawn 2 columns per unit).
    margin = cols // 2 - int(1.5 * scale) - 2
    widest = max(e + w for p in (PRESENTS, PRESENTS_RIGHT) for e, w, *_ in p)
    base = floor_row + int(0.25 * scale)
    u = min(2.0, scale / 22, margin / widest)
    if u < 0.45:
        # Too narrow to sit beside the tree: put them in front of it instead,
        # just below the snowy floor, where tall windows have spare room.
        margin = cols // 2 - 2
        u = min(2.0, scale / 22, margin / widest)
        if u < 0.3:
            return
        base += round(8 * u)
    base = min(view_rows - 1, base)

    def put(col, row, ch, color):
        if 0 <= row < view_rows and 0 <= col < cols:
            chars[row][col] = ch
            colors[row][col] = color
            zbuf[row][col] = 50

    for side, presents in ((-1, PRESENTS), (1, PRESENTS_RIGHT)):
        for n, (edge, w, h, lift, paper, ribbon, bow) in enumerate(presents):
            w = max(5, round(w * u)) | 1  # odd width so the ribbon is centred
            h = max(3, round(h * u))
            edge, lift = round(edge * u), round(lift * u)
            if edge + w > margin:
                continue
            left = edge if side < 0 else cols - edge - w
            right = left + w - 1
            mid = left + w // 2
            bottom = base - lift
            top = bottom - h + 1
            band = top + (h + 1) // 2  # horizontal ribbon row
            dark, edge_col = paper[0], paper[1]
            rnd = random.Random(n * 31 + side)
            for r in range(top, bottom + 1):
                for c in range(left, right + 1):
                    if r == top:
                        ch, color = (".", edge_col) if c in (left, right) else ("#", ribbon) if c == mid else ("=", paper[-1])
                    elif r == bottom:
                        ch, color = ("'", dark) if c in (left, right) else ("'", ribbon) if c == mid else ("-", dark)
                    elif c in (left, right):
                        ch, color = "|", edge_col
                    elif c == mid and r == band:
                        ch, color = "+", ribbon
                    elif c == mid:
                        ch, color = "|", ribbon
                    elif r == band:
                        ch, color = "=", ribbon
                    else:
                        # Lit from the upper left, like the tree.
                        fx = (c - left) / max(1, w - 1)
                        fy = (r - top) / max(1, h - 1)
                        b = 0.95 - 0.45 * fx - 0.3 * fy + rnd.uniform(-0.12, 0.12)
                        b = min(0.999, max(0.0, b))
                        ch = SHADE[3 + int(b * 7)]
                        color = paper[int(b * len(paper))]
                    put(c, r, ch, color)
            if bow:
                for dx, ch in zip(range(-2, 3), "(\\o/)"):
                    put(mid + dx, top - 1, ch, ribbon)


def render(scene, t, cols, rows, snow):
    chars = [[" "] * cols for _ in range(rows)]
    colors = [[0] * cols for _ in range(rows)]
    EMPTY = -1e9
    zbuf = [[EMPTY] * cols for _ in range(rows)]

    view_rows = rows - 1 - len(HINT_LINES)
    scale = max(1.0, min((view_rows - 5) / 1.65, (cols - 2) / 2.9))
    sx_scale = scale * 2.0
    cx = cols // 2
    cy = 4 + 0.7 * scale

    ang = t * SPIN_SPEED
    ca, sa = math.cos(ang), math.sin(ang)
    ct, st = math.cos(TILT), math.sin(TILT)

    def project(x, y, z):
        xr = x * ca - z * sa
        zr = x * sa + z * ca
        yp = y - PIVOT_Y
        yt = yp * ct - zr * st
        zt = yp * st + zr * ct
        f = CAM_DIST / (CAM_DIST - zt)
        # Round to the nearest cell (int() would truncate and shift the tree
        # half a cell left of the star, which is drawn centred on its column).
        return math.floor(cx + xr * f * sx_scale + 0.5), math.floor(cy - yt * f * scale + 0.5), zt

    def plot(col, row, z, ch, color):
        if 0 <= row < view_rows and 0 <= col < cols and z > zbuf[row][col]:
            zbuf[row][col] = z
            chars[row][col] = ch
            colors[row][col] = color

    def light(c, s, ny):
        nx = c * ca - s * sa
        nz = c * sa + s * ca
        nyt = ny * ct - nz * st
        nzt = ny * st + nz * ct
        return max(0.0, nx * LX + nyt * LY + nzt * LZ)

    for x, y, z, ch in scene["floor"]:
        col, row, zt = project(x, y, z)
        shade = SNOW_COLORS[min(3, max(0, int((zt + 0.8) * 2.5)))]
        plot(col, row, zt - 0.5, ch, shade)

    for x, y, z, c, s in scene["trunk"]:
        col, row, zt = project(x, y, z)
        b = 0.2 + 0.8 * light(c, s, 0.0)
        plot(col, row, zt, SHADE[int(b * 9.99)], BROWNS[int(b * 4.99)])

    for x, y, z, c, s, jitter in scene["foliage"]:
        col, row, zt = project(x, y, z)
        b = 0.15 + 0.85 * light(c, s, 0.33) + jitter
        b = min(0.999, max(0.0, b))
        plot(col, row, zt, SHADE[int(b * 10)], GREENS[int(b * 10)])

    for x, y, z, gt in scene["garland"]:
        col, row, zt = project(x, y, z)
        wave = math.sin(gt * 70 - t * 6)
        if wave > 0.8:
            ch, color = "*", GOLD_HOT
        elif wave > 0.1:
            ch, color = "o", GOLD
        else:
            ch, color = ".", GOLD_DIM
        plot(col, row, zt + 0.01, ch, color)

    for x, y, z, color, phase, speed in scene["ornaments"]:
        col, row, zt = project(x, y, z)
        tw = 0.5 + 0.5 * math.sin(t * speed + phase)
        zo = zt + 0.03
        body = WHITE if tw > 0.92 else color
        shine = WHITE if tw > 0.3 else color
        # 2x1 bauble (half blocks on each side):  ▐█▌
        plot(col - 1, row, zo, "▐", shine)
        plot(col, row, zo, "█", body)
        plot(col + 1, row, zo, "▌", body)

    scol, srow, _ = project(0.0, 1.07, 0.0)
    srow += STAR_DROP
    flick = int(t * 4) % 2
    core, mid, edge = (WHITE, GOLD_HOT, 226) if flick else (GOLD_HOT, 226, GOLD)
    for dy, line in enumerate(STAR_ART, start=-2):
        for i, ch in enumerate(line):
            if ch != " ":
                dx = i - len(line) // 2
                d = math.hypot(dx / 2, dy + 0.5)
                color = core if d < 1.0 else mid if d < 2.0 else edge
                plot(scol + dx, srow + dy, 99, ch, color)
    for dx, dy, ch in STAR_RAYS[flick]:
        plot(scol + dx, srow + dy, 98, ch, GOLD)

    draw_presents(chars, colors, zbuf, cols, view_rows, scale, project(0.0, -0.15, 0.0)[1])

    for x, y, _, phase, ch in snow:
        col = int((x + 0.01 * math.sin(t * 1.5 + phase)) * cols) % cols
        row = int(y * view_rows)
        if 0 <= row < view_rows and zbuf[row][col] == EMPTY:
            chars[row][col] = ch
            colors[row][col] = SNOW_COLORS[int(phase) % 4]

    mrow = rows - 1 - len(HINT_LINES)
    start = max(0, (cols - len(MESSAGE)) // 2)
    shift = int(t * 8)
    for i, ch in enumerate(MESSAGE):
        if start + i < cols:
            chars[mrow][start + i] = ch
            colors[mrow][start + i] = TEXT_COLORS[(i + shift) % len(TEXT_COLORS)]
    for n, hint in enumerate(HINT_LINES):
        hrow = mrow + 1 + n
        hstart = max(0, (cols - len(hint)) // 2)
        for i, ch in enumerate(hint):
            if hstart + i < cols:
                chars[hrow][hstart + i] = ch
                colors[hrow][hstart + i] = 238

    lines = []
    for r in range(rows):
        rc, rcol = chars[r], colors[r]
        last = -1
        parts = []
        for c in range(cols):
            ch = rc[c]
            if ch != " " and rcol[c] != last:
                last = rcol[c]
                parts.append(f"\033[38;5;{last}m")
            parts.append(ch)
        lines.append("".join(parts))
    return "\033[H" + "\n".join(lines) + RESET


def main():
    if os.name == "nt":
        os.system("")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    scene = build_scene()
    snow = []
    sys.stdout.write("\033[?25l\033[2J")
    start = last = time.perf_counter()
    last_size = None
    try:
        while True:
            now = time.perf_counter()
            dt, last = now - last, now
            size = shutil.get_terminal_size((80, 30))
            cols, rows = max(20, size.columns - 1), max(12, size.lines - 1)
            if (cols, rows) != last_size:
                sys.stdout.write("\033[2J")
                last_size = (cols, rows)
            update_snow(snow, dt, cols, rows)
            sys.stdout.write(render(scene, now - start, cols, rows, snow))
            sys.stdout.flush()
            wait = 1 / FPS - (time.perf_counter() - now)
            if wait > 0:
                time.sleep(wait)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write(RESET + "\033[?25h\033[2J\033[H")
        print("Merry Christmas!")


if __name__ == "__main__":
    main()