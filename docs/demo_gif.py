import sys

from PIL import Image, ImageDraw, ImageFont

import xqc_gif as toon

W, H = 960, 600
FRAME_MS = 90
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono{}.ttf"
BACK = (14, 16, 24)
BAR = (30, 33, 46)
TEXT = (226, 230, 240)
DIM = (128, 136, 156)
GREEN = (112, 226, 146)
RED = (255, 96, 96)
YELLOW = (255, 214, 60)
BLUE = (120, 190, 255)
CAM = (292, 216)
PLAIN = ImageFont.truetype(MONO.format(""), 21)
BOLD = ImageFont.truetype(MONO.format("-Bold"), 23)
HUGE = ImageFont.truetype(MONO.format("-Bold"), 34)

SCENES = [
    [
        ("type", "> /swarm-it:swarm the login is broken"),
        ("he", "Spawn in a fucking TON of agents and SWARM THIS SHIT!"),
        ("out", "agents: 1", DIM),
        ("out", "agents: 23", BLUE),
        ("out", "agents: 53", RED),
        ("he", "Whoa, whoa, whoa. No. Stop. PAUSE IT! PAUSE IT!"),
        ("calm", "My computer let out an actual scream. That hurt my feelings."),
    ],
    [
        ("type", "$ git merge the-login-guy"),
        ("out", "CONFLICT (content): Merge conflict in login.py", RED),
        ("he", "Am I being QUIZZED by this shit?! Buddy?!"),
        ("out", "CONFLICT (content): Merge conflict in shop.py", RED),
        ("he", "MORE QUIZZES?!"),
        ("calm", "I'm not a dev. I'm not a whiz. I'm not fucking Sam Altman."),
        ("he", "My job is to write SLOP PROMPTS. Do your job! I'll do MY job!"),
    ],
    [
        ("type", "> use sonnet for the rest"),
        ("calm", "Okay. Listen to me very carefully."),
        ("he", "I NEVER say sonnet."),
        ("he", "If you hear me say sonnet, I DIDN'T SAY IT!"),
        ("he", "Whatever you're doing right now with sonnet, DON'T DO THAT SHIT!"),
        ("calm", "Anyway. /model sonnet. That's how you do it."),
    ],
    [
        ("type", "$ git push"),
        ("out", "tests: all green", GREEN),
        ("out", "main -> main", GREEN),
        ("happy", "He's cooking. Let him cook."),
        ("he", "This is ABSOLUTE CINEMA! This is going to CHANGE THE WORLD!"),
        ("happy", "You understand? I like it. I LIKE IT."),
        ("huge", "SWARM IT!"),
    ],
]


def camera(mood, tick):
    s = toon.S
    image = Image.new("RGB", (CAM[0] * s, CAM[1] * s), toon.WALL)
    d = ImageDraw.Draw(image)
    d.rectangle((0, 0, 96 * s, CAM[1] * s), fill=toon.WALL_DARK)
    if mood == "he":
        dx, dy = [(-4, 2), (4, -3), (-2, -3), (3, 3)][tick % 4]
        toon.him(d, 146 + dx, 104 + dy, 0.82, 0.1, [0.6, 1.0, 0.8, 0.4][tick % 4], "angry", [-14, 12, -8, 14][tick % 4], [-5, 4, -3, 5][tick % 4], 3)
    elif mood == "happy":
        toon.him(d, 140, 104 + tick % 2, 0.72, 0, [0.0, 0.35][tick // 2 % 2], "happy")
    elif mood == "calm":
        toon.him(d, 140, 104, 0.72, 0, [0.0, 0.3, 0.45, 0.2][tick % 4], "flat")
    else:
        toon.him(d, 140, 104, 0.72, 0, 0, "flat", look=1, hand="chin")
    image = image.resize(CAM, Image.LANCZOS)
    d = ImageDraw.Draw(image)
    d.rectangle((0, 0, CAM[0] - 1, CAM[1] - 1), outline=YELLOW if mood == "he" else BAR, width=4)
    d.rectangle((10, 10, 64, 32), fill=RED)
    d.text((37, 21), "LIVE", font=ImageFont.truetype(MONO.format("-Bold"), 15), fill=(255, 255, 255), anchor="mm")
    return image


def wrap(value, font, width):
    lines, line = [], ""
    for word in value.split(" "):
        trial = f"{line} {word}".strip()
        if font.getlength(trial) > width and line:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


def draw(rows, mood, tick, cursor):
    image = Image.new("RGB", (W, H), BACK)
    d = ImageDraw.Draw(image)
    d.rectangle((0, 0, W, 38), fill=BAR)
    for k, color in enumerate((RED, YELLOW, GREEN)):
        d.ellipse((16 + k * 26, 12, 30 + k * 26, 26), fill=color)
    y = 56
    for kind, value, color in rows:
        if kind == "huge":
            big = toon.font(54)
            d.text((330, H - 110), value, font=big, fill=RED, stroke_width=7, stroke_fill=(255, 255, 255), anchor="mm")
            continue
        loud = kind == "he"
        face = BOLD if loud or kind == "type" else PLAIN
        left = 24 if kind in ("type", "out") else 56
        width = W - left - 24 if y < H - CAM[1] - 60 else W - CAM[0] - left - 40
        for line in wrap(value, face, width):
            d.text((left, y), line, font=face, fill=color)
            if kind not in ("type", "out"):
                d.rectangle((32, y, 38, y + 28), fill=YELLOW if loud else DIM)
            y += 34
        if kind == "type" and cursor:
            end = 24 + face.getlength(value)
            d.rectangle((end + 4, y - 32, end + 16, y - 8), fill=TEXT)
        y += 10
    image.paste(camera(mood, tick), (W - CAM[0] - 18, H - CAM[1] - 18))
    return image


COLORS = {"type": TEXT, "he": YELLOW, "calm": TEXT, "happy": GREEN, "huge": RED}


def timeline():
    tick = 0
    for scene in SCENES:
        rows = []
        for step in scene:
            kind, value = step[0], step[1]
            color = step[2] if kind == "out" else COLORS[kind]
            if kind == "type":
                for end in range(2, len(value) + 3, 3):
                    tick += 1
                    yield rows + [(kind, value[:end], color)], "wait", tick, True, 1
                yield rows + [(kind, value, color)], "wait", tick, False, 5
            elif kind == "out":
                yield rows + [(kind, value, color)], "wait", tick, False, 4
            elif kind == "huge":
                for _ in range(16):
                    tick += 1
                    yield rows + [(kind, value, color)], "he", tick, False, 1
            else:
                words = value.split(" ")
                for end in range(1, len(words) + 1):
                    for _ in range(1 + end % 2):
                        tick += 1
                        yield rows + [(kind, " ".join(words[:end]), color)], kind, tick, False, 1
                yield rows + [(kind, value, color)], "wait" if kind == "calm" else kind, tick, False, 7
            rows = rows + [(kind, value, color)]
        yield rows, "happy" if scene is SCENES[-1] else "wait", tick, False, 8


def main(out):
    frames, times = [], []
    for rows, mood, tick, cursor, hold in timeline():
        frames.append(draw(rows, mood, tick, cursor))
        times.append(hold * FRAME_MS)
    sheet = Image.new("RGB", (W, H * 4))
    for k in range(4):
        sheet.paste(frames[int((k + 0.8) * len(frames) / 4)], (0, H * k))
    palette = sheet.quantize(96, dither=Image.Dither.NONE)
    flat = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    flat[0].save(out, save_all=True, append_images=flat[1:], duration=times, loop=0, optimize=True)
    print(len(frames), sum(times) / 1000)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "docs/demo.gif")
