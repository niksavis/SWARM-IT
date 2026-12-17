import math
import random
import sys

from PIL import Image, ImageDraw, ImageFont

W, H, S = 800, 450, 2
OUT = (960, 540)
FRAME_MS = 80
STARE, YELL, SWARM, CALM = 20, 17, 19, 20
TOTAL = STARE + YELL + SWARM + CALM

INK = (12, 12, 18)
WALL = (20, 34, 38)
WALL_DARK = (13, 22, 27)
DESK = (40, 30, 34)
SKIN = (232, 190, 160)
SKIN_SHADE = (196, 148, 124)
BLOND = (240, 208, 112)
BLOND_SHADE = (204, 164, 76)
ROOT = (112, 80, 46)
SHIRT = (30, 30, 40)
SHIRT_LIGHT = (48, 48, 62)
CUP = (38, 38, 48)
CUP_LIGHT = (84, 84, 100)
RED = (236, 58, 62)
WHITE = (250, 250, 246)
GLOW = (126, 232, 196)
SCREEN = (16, 26, 40)
YELLOW = (255, 214, 60)
ROBOTS = [(96, 200, 255), (255, 150, 90), (170, 140, 255), (120, 226, 130), (255, 120, 180)]


def font(size):
    return ImageFont.load_default(size * S)


FONTS = {}


def text(d, xy, value, size, fill, stroke=0, ink=INK, anchor="mm"):
    face = FONTS.setdefault(size, font(size))
    d.text((xy[0] * S, xy[1] * S), value, font=face, fill=fill, stroke_width=int(stroke * S), stroke_fill=ink, anchor=anchor)


def curve(points, closed=True, steps=8):
    n = len(points)
    out = []
    for i in range(n if closed else n - 1):
        if closed:
            a, b, c, e = (points[(i + k) % n] for k in (-1, 0, 1, 2))
        else:
            a, b, c, e = points[max(i - 1, 0)], points[i], points[i + 1], points[min(i + 2, n - 1)]
        for j in range(steps):
            t = j / steps
            out.append(tuple(
                0.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - e[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + e[k]) * t ** 3)
                for k in (0, 1)
            ))
    if not closed:
        out.append(points[-1])
    return out


class Pen:
    def __init__(self, d, x, y, scale=1.0, turn=0.0):
        self.d, self.x, self.y, self.scale = d, x, y, scale
        self.cos, self.sin = math.cos(turn), math.sin(turn)

    def at(self, p):
        x, y = p[0] * self.scale, p[1] * self.scale
        return ((self.x + x * self.cos - y * self.sin) * S, (self.y + x * self.sin + y * self.cos) * S)

    def line(self, points, fill, width, smooth=True):
        path = [self.at(p) for p in (curve(points, False) if smooth and len(points) > 2 else points)]
        w = max(1, int(width * self.scale * S))
        self.d.line(path, fill=fill, width=w, joint="curve")
        for x, y in (path[0], path[-1]):
            self.d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=fill)

    def shape(self, points, fill, outline=INK, width=4, smooth=True):
        path = [self.at(p) for p in (curve(points) if smooth else points)]
        self.d.polygon(path, fill=fill)
        if outline:
            self.d.line(path + path[:2], fill=outline, width=int(width * self.scale * S), joint="curve")

    def oval(self, x, y, rx, ry, fill, outline=INK, width=4):
        points = [(x + rx * math.cos(a * math.pi / 12), y + ry * math.sin(a * math.pi / 12)) for a in range(24)]
        self.shape(points, fill, outline, width)


def him(d, x, y, scale=1.0, turn=0.0, mouth=0.0, mood="flat", sway=0.0, rattle=0.0, look=0.0, hand=None, blink=False):
    body = Pen(d, x - 30 * scale, y, scale)
    body.shape([(-190, 330), (-176, 190), (-120, 138), (-40, 112), (40, 116), (112, 150), (150, 220), (160, 330)], SHIRT)
    body.line([(-120, 170), (-60, 150), (-30, 190)], SHIRT_LIGHT, 5)
    p = Pen(d, x, y, scale, turn)
    s = sway
    p.shape([(-70, -100), (20, -124), (84, -88), (98, -20), (102 + s, 34), (88 + s, 66), (74 + s, 40), (40, 60), (-40, 110), (-74 + s, 122), (-90 + s, 96), (-112 + s, 104), (-116, 20), (-104, -54)], BLOND_SHADE)
    p.shape([(-44, 60), (30, 70), (34, 140), (-8, 160), (-60, 136)], SKIN_SHADE)
    jaw = 34 * mouth
    p.shape([(-50, -60), (10, -88), (62, -62), (72, -18), (78, 14), (70, 42), (60, 76 + jaw), (30, 98 + jaw), (-10, 92 + jaw * 0.8), (-48, 56 + jaw * 0.3), (-62, 0)], SKIN)
    p.shape([(-50, 10), (-30, 50), (4, 84 + jaw * 0.8), (-12, 90 + jaw * 0.8), (-46, 56 + jaw * 0.3), (-58, 14)], SKIN_SHADE, None)
    for ex, rx in ((6, 15), (50, 12)):
        if blink:
            p.line([(ex - rx, -10), (ex, -6), (ex + rx, -10)], INK, 4)
            continue
        if mood == "happy":
            p.line([(ex - rx, -6), (ex, -18), (ex + rx, -6)], INK, 5)
            continue
        ry = 15 if mood == "angry" else 8
        p.oval(ex, -10, rx, ry, WHITE, INK, 3)
        size = 4.5 if mood == "angry" else 6
        p.oval(ex + 5 + look, -9, size, size, INK, None)
        if mood == "flat":
            p.line([(ex - rx, -15), (ex + rx, -15)], INK, 5)
    if mood == "angry":
        p.line([(-16, -44), (22, -28)], ROOT, 9)
        p.line([(40, -28), (68, -44)], ROOT, 9)
    elif mood == "happy":
        p.line([(-12, -34), (6, -42), (22, -36)], ROOT, 7)
        p.line([(40, -38), (52, -42), (64, -34)], ROOT, 7)
    else:
        p.line([(-12, -30), (22, -30)], ROOT, 7)
        p.line([(38, -33), (64, -38)], ROOT, 7)
    p.line([(36, -2), (52, 24), (34, 28)], SKIN_SHADE, 5)
    if mouth > 0.05:
        top, deep = 42, 24 + 48 * mouth
        wide = 20 + 12 * mouth
        p.shape([(30 - wide, top + 4), (34, top - 3), (34 + wide, top + 4), (32 + wide, top + deep * 0.7), (32, top + deep), (32 - wide, top + deep * 0.7)], (92, 18, 34))
        p.shape([(36 - wide, top + 4), (34, top + 1), (28 + wide, top + 4), (26 + wide, top + 13), (34, top + 15), (38 - wide, top + 13)], WHITE, None)
        p.oval(32, top + deep - 13, wide * 0.55, 9, (226, 92, 102), None)
    elif mood == "happy":
        p.line([(8, 46), (32, 60), (56, 44)], INK, 5)
    else:
        p.line([(18, 54), (34, 51), (50, 54)], INK, 5)
    p.shape([(28, -96), (64, -86), (92, -44), (100 + s, 16), (94 + s, 58), (84 + s, 30), (78, -8), (62, -50)], BLOND)
    p.shape([(30, -98), (2, -66), (-26, -44), (-44, 0), (-50 + s, 52), (-62 + s * 1.4, 106), (-76 + s, 78), (-92 + s * 1.4, 116), (-104 + s, 70), (-112, 0), (-98, -62), (-56, -110), (0, -124)], BLOND)
    p.line([(12, -90), (-40, -58), (-66, 0), (-74 + s, 62)], BLOND_SHADE, 5)
    p.line([(74, -66), (88, -20), (92 + s, 28)], BLOND_SHADE, 4)
    p.shape([(30, -98), (6, -78), (-36, -72), (-84, -66), (-58, -108), (0, -126), (56, -108), (78, -74), (52, -84)], ROOT, None)
    r = rattle
    p.line([(-70 + r, -22 - abs(r)), (-76 + r, -84 - abs(r)), (-34, -126 - abs(r)), (20, -132 - abs(r)), (66, -110 - abs(r)), (94, -62 - abs(r))], INK, 23)
    p.line([(-70 + r, -22 - abs(r)), (-76 + r, -84 - abs(r)), (-34, -126 - abs(r)), (20, -132 - abs(r)), (66, -110 - abs(r)), (94, -62 - abs(r))], CUP, 15)
    p.oval(-64 + r, 6, 37, 50, CUP)
    p.oval(-72 + r, 6, 24, 36, INK, CUP_LIGHT, 4)
    p.line([(-50 + r, -24), (-40 + r, 4), (-46 + r, 34)], RED, 5)
    if hand == "chin":
        p.line([(84, 320), (70, 220), (50, 130)], INK, 58)
        p.line([(84, 320), (70, 220), (56, 160)], SHIRT, 48)
        p.shape([(16, 92), (52, 76), (82, 88), (86, 122), (70, 152), (34, 152), (14, 124)], SKIN)
        for k in range(3):
            p.line([(22 + k * 3, 104 + k * 15), (50 + k * 2, 100 + k * 15)], SKIN_SHADE, 4)
        p.line([(58, 96), (46, 56)], INK, 23)
        p.line([(58, 98), (46, 57)], SKIN, 15)
    elif hand == "point":
        p.line([(-10, 260), (70, 190), (150, 130)], INK, 58)
        p.line([(-10, 260), (70, 190), (140, 138)], SHIRT, 48)
        p.shape([(134, 108), (166, 92), (192, 108), (190, 138), (160, 152), (136, 140)], SKIN)
        p.line([(180, 110), (232, 88)], INK, 24)
        p.line([(178, 111), (231, 88)], SKIN, 16)
    elif hand == "give":
        p.line([(0, 270), (90, 230), (170, 190)], INK, 56)
        p.line([(0, 270), (90, 230), (160, 195)], SHIRT, 46)
        p.shape([(160, 166), (206, 158), (234, 166), (232, 178), (200, 192), (166, 206)], SKIN)
        p.line([(186, 168), (192, 146)], INK, 18)
        p.line([(186, 170), (192, 147)], SKIN, 11)


def robot(d, x, y, size, color, face="smile", hop=0.0):
    p = Pen(d, x, y - hop, size / 40)
    p.line([(-10, 22), (-12, 36)], INK, 7, False)
    p.line([(10, 22), (12, 36)], INK, 7, False)
    p.line([(0, -24), (0, -36)], INK, 4, False)
    p.oval(0, -39, 5, 5, YELLOW, INK, 3)
    p.shape([(-27, -22), (27, -22), (27, 24), (-27, 24)], color, INK, 4, False)
    p.shape([(-20, -15), (20, -15), (20, 10), (-20, 10)], INK, None, 0, False)
    if face == "smile":
        p.line([(-12, -4), (-8, -9), (-4, -4)], GLOW, 4)
        p.line([(4, -4), (8, -9), (12, -4)], GLOW, 4)
        p.line([(-6, 3), (0, 6), (6, 3)], GLOW, 3)
    elif face == "shock":
        p.oval(-9, -4, 5, 6, WHITE, None)
        p.oval(9, -4, 5, 6, WHITE, None)
        p.oval(0, 6, 3, 3, RED, None)
    else:
        p.line([(-13, -9), (-4, -4)], YELLOW, 4, False)
        p.line([(13, -9), (4, -4)], YELLOW, 4, False)
        p.line([(-6, 5), (6, 5)], YELLOW, 3, False)


def room(d):
    d.rectangle((0, 0, W * S, H * S), fill=WALL)
    d.polygon([(0, 0), (330 * S, 0), (250 * S, H * S), (0, H * S)], fill=WALL_DARK)
    d.rectangle((34 * S, 50 * S, 132 * S, 190 * S), fill=INK)
    d.rectangle((42 * S, 58 * S, 124 * S, 182 * S), fill=(58, 84, 84))
    for k in range(5):
        d.rectangle((52 * S, (70 + k * 22) * S, (114 - 9 * (k % 3)) * S, (78 + k * 22) * S), fill=(88, 118, 112))


def monitor(d, dx=0, dy=0):
    def box(a, b, c, e, fill, r):
        d.rounded_rectangle(((a + dx) * S, (b + dy) * S, (c + dx) * S, (e + dy) * S), r * S, fill=fill)

    box(590, 330, 650, 400, INK, 4)
    box(540, 388, 700, 404, INK, 6)
    box(446, 60, 790, 344, INK, 14)
    box(458, 72, 778, 332, SCREEN, 6)


def desk(d):
    d.rectangle((0, 400 * S, W * S, H * S), fill=DESK)
    d.rectangle((0, 400 * S, W * S, 406 * S), fill=(78, 58, 62))


def burst(d, x, y, rx, ry, seed, fill=WHITE):
    rng = random.Random(seed)
    points = []
    for k in range(32):
        a = k * math.pi / 16
        f = (1.0 if k % 2 else 1.28) + rng.uniform(-0.05, 0.05)
        points.append(((x + rx * f * math.cos(a)) * S, (y + ry * f * math.sin(a)) * S))
    d.polygon(points, fill=fill)
    d.line(points + points[:2], fill=INK, width=5 * S, joint="curve")


def stare(d, t):
    room(d)
    monitor(d)
    text(d, (472, 100), "> fix the login", 28, WHITE, 0.5, WHITE, "lm")
    if t >= 5:
        text(d, (472, 136), "deleted the login.", 28, GLOW, 0.5, GLOW, "lm")
    if t >= 10:
        text(d, (472, 172), "0 login bugs left :)", 28, GLOW, 0.5, GLOW, "lm")
    robot(d, 618, 276, 62, ROBOTS[0], "smile", 8 * abs(math.sin(t * 0.8)) if t >= 10 else 0)
    desk(d)
    him(d, 258, 190 + (1 if t % 8 > 3 else 0), 1.12, 0.02, look=1, hand="chin", blink=t in (7, 8), mood="flat" if t < 15 else "angry")


def yell(d, t):
    shake = [(-5, 3), (6, -4), (-4, -5), (5, 4)][t % 4]
    lean = min(1.0, t / 2)
    room(d)
    monitor(d, shake[0] * 0.8, shake[1] * 0.8)
    robot(d, 690 + shake[0], 280, 60, ROBOTS[0], "shock")
    for k in range(3):
        a = -0.9 + k * 0.5
        robot_x, robot_y = 690 + 48 * math.sin(a), 222 - 10 * math.cos(a)
        d.line((robot_x * S, robot_y * S, (robot_x + 12 * math.sin(a)) * S, (robot_y - 12) * S), fill=GLOW, width=4 * S)
    desk(d)
    open_mouth = [0.85, 1.0, 1.0, 0.7][t % 4]
    x, y = 258 + 62 * lean + shake[0], 190 + 22 * lean + shake[1]
    him(d, x, y, 1.12 + 0.2 * lean, 0.14 * lean, open_mouth * lean, "angry", sway=[-16, 14, -10, 18][t % 4], rattle=[-6, 5, -4, 7][t % 4], look=3)
    if t >= 2:
        for k in range(5):
            a = -0.55 + k * 0.27
            r0, r1 = 88 + 10 * (t % 2), 128 + 16 * ((t + k) % 2)
            cx, cy = x + 30, y + 108
            d.line(((cx + r0 * math.cos(a)) * S, (cy + r0 * math.sin(a)) * S, (cx + r1 * math.cos(a)) * S, (cy + r1 * math.sin(a)) * S), fill=YELLOW, width=7 * S)
        burst(d, 600 + shake[0], 116 + shake[1], 150, 72, t % 2)
        if t < 9:
            text(d, (600 + shake[0], 116 + shake[1]), "THE LOGIN?!", 42, RED, 1.5, RED)
        else:
            text(d, (600 + shake[0], 96 + shake[1]), "PUT IT", 46, RED, 1.5, RED)
            text(d, (600 + shake[0], 140 + shake[1]), "BACK!!!", 46, RED, 1.5, RED)


def crowd():
    rng = random.Random(23)
    spots = []
    for row in range(5):
        for col in range(10):
            spots.append((40 + col * 80 + (row % 2) * 34 + rng.uniform(-8, 8), 130 + row * 76, 52 + row * 7, rng.randrange(5), rng.random()))
    return spots


CROWD = crowd()


def swarm(d, t):
    hit = t - 8
    quake = [(-9, 6), (8, -7), (-5, -4), (3, 3)][hit] if 0 <= hit < 4 else (0, 0)
    room(d)
    monitor(d, *quake)
    him(d, 250 + quake[0], 200 + quake[1], 1.16, 0.05, 0.9 if t < 8 else 0.6, "angry", sway=8 * (-1) ** t, look=3)
    desk(d)
    for x, y, size, color, delay in CROWD:
        if 110 < x < 400 and y < 330:
            continue
        start = delay * 4 + (1 - x / W) * 3
        go = max(0.0, min(1.0, (t - start) / 3))
        if go <= 0:
            continue
        ease = 1 - (1 - go) ** 2
        px, py = 618 + (x - 618) * ease, 220 + (y - 220) * ease
        robot(d, px + quake[0], py + quake[1], size * (0.4 + 0.6 * ease), ROBOTS[color], "mad", 12 * abs(math.sin(t * 0.9 + delay * 9)))
    if hit >= 0:
        size = [190, 150, 112, 122, 118][min(hit, 4)]
        if hit < 4:
            burst(d, 400, 225, 330 + 20 * hit, 150 + 10 * hit, hit, YELLOW)
        else:
            burst(d, 400, 318, 318, 88, 9 + hit % 2, YELLOW)
        x, y = 400 + quake[0], (225 if hit < 4 else 316) + quake[1]
        text(d, (x + 5, y + 7), "SWARM IT!", size, INK, 13)
        text(d, (x, y), "SWARM IT!", size, WHITE, 9, WHITE)
        text(d, (x, y), "SWARM IT!", size, RED, 3.5, RED)


def chair(d, x, y):
    p = Pen(d, x, y, 1.0)
    p.line([(0, 70), (0, 118)], INK, 14, False)
    p.line([(-46, 122), (46, 122)], INK, 12, False)
    for k in (-46, 0, 46):
        p.oval(k, 128, 7, 7, CUP_LIGHT)
    p.shape([(-50, -96), (-30, -116), (30, -116), (50, -96), (46, 46), (-46, 46)], RED)
    p.shape([(-26, -100), (26, -100), (24, 40), (-24, 40)], INK, None)
    p.shape([(-64, 40), (64, 40), (68, 70), (-68, 70)], RED)
    p.line([(-70, 10), (-70, 48)], INK, 14, False)
    p.line([(70, 10), (70, 48)], INK, 14, False)


def calm(d, t):
    room(d)
    monitor(d, 0, -14)
    text(d, (618, 92), "login: back", 32, GLOW, 0.5, GLOW)
    roll = max(0.0, 1 - t / 5)
    chair(d, 590 - 160 * roll, 284)
    if t >= 5:
        land = max(0, 8 - t) * 26
        robot(d, 590, 278 - land, 74, ROBOTS[0], "smile", 5 * abs(math.sin(t * 0.8)) if t > 8 else 0)
    d.rectangle((0, 416 * S, W * S, H * S), fill=DESK)
    d.rectangle((0, 416 * S, W * S, 421 * S), fill=(78, 58, 62))
    him(d, 232, 196, 1.1, 0.0, 0, "happy", look=2, hand="give", blink=False)
    if t >= 6:
        text(d, (400, 30), "okay. take my chair.", 34, WHITE, 4)


def frame(i):
    image = Image.new("RGB", (W * S, H * S))
    d = ImageDraw.Draw(image)
    if i < STARE:
        stare(d, i)
    elif i < STARE + YELL:
        yell(d, i - STARE)
    elif i < STARE + YELL + SWARM:
        swarm(d, i - STARE - YELL)
    else:
        calm(d, i - STARE - YELL - SWARM)
    return image.resize(OUT, Image.LANCZOS)


def icon(out):
    side = 1024
    image = Image.new("RGB", (side * S, side * S), YELLOW)
    d = ImageDraw.Draw(image)
    for k in range(16):
        a, b = (k * 2 - 0.5) * math.pi / 16, (k * 2 + 0.5) * math.pi / 16
        d.polygon([(side, side), (side + 3000 * math.cos(a), side + 3000 * math.sin(a)), (side + 3000 * math.cos(b), side + 3000 * math.sin(b))], fill=(255, 176, 46))
    him(d, 510, 484, 3.2, 0.1, 1.0, "angry", sway=14, look=3)
    image.resize((side, side), Image.LANCZOS).save(out, optimize=True)


def main(out):
    frames = [frame(i) for i in range(TOTAL)]
    sheet = Image.new("RGB", (OUT[0], OUT[1] * 4))
    for k, i in enumerate((14, STARE + 6, STARE + YELL + 13, TOTAL - 8)):
        sheet.paste(frames[i], (0, OUT[1] * k))
    palette = sheet.quantize(96, dither=Image.Dither.NONE)
    flat = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    flat[0].save(out, save_all=True, append_images=flat[1:], duration=FRAME_MS, loop=0, optimize=True)


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "docs/xqc.gif"
    icon(target) if target.endswith(".png") else main(target)
