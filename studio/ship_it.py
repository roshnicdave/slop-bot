"""Full-frame apartment set and the Ship It pilot. Supply eight narrated WAV takes as a JSON array of base64 strings."""

import math as m, subprocess as sp, wave, json, base64, functools, random, shutil, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageColor

root = Path(__file__).resolve().parent.parent
repo = root
ff = shutil.which("ffmpeg")

ink = "#1a132b"
milk = "#fff5d9"
orange = "#ff6332"
lime = "#d4fc65"
purple = "#9477fb"
rose = "#ff91bc"


@functools.lru_cache(None)
def font(n):
    f = ImageFont.truetype(str(repo / "assets/fonts/Inter.ttf"), n)
    f.set_variation_by_axes([24, 820])
    return f


def txt(x, y, s, n, c=milk, width=624):
    while font(n).getlength(s) > width:
        n -= 1
    d.text((x, y), s, c, font(n), anchor="mm")


def rect(x, y, w, h, c, r=0):
    d.rounded_rectangle((x, y, x + w, y + h), r, c)


def tag(x, y, s, b=ink, c=milk, n=24):
    w = font(n).getlength(s) + 36
    rect(x - w / 2, y - n * 0.85, w, n * 1.7, b, 12)
    txt(x, y, s, n, c)


def mix(a, b, v):
    return a + (b - a) * v


def smooth(v):
    v = max(0, min(v, 1))
    return v * v * (3 - 2 * v)


def p(x, y, z):
    return 360 + K * ((x - X) * co - y * si), ground + K * (
        0.32 * ((x - X) * si + y * co) - 0.95 * z
    )


@functools.lru_cache(None)
def shade(c, k):
    return tuple(round(i * k) for i in ImageColor.getrgb(c))


def box(x, y, z, w, l, h, c):
    a, b = x - w / 2, x + w / 2
    e, f = y - l / 2, y + l / 2
    for pts, g in [
        ([(a, e, z), (a, f, z), (a, f, z + h), (a, e, z + h)], 0.58),
        ([(a, f, z), (b, f, z), (b, f, z + h), (a, f, z + h)], 0.87),
        ([(a, e, z + h), (b, e, z + h), (b, f, z + h), (a, f, z + h)], 1),
    ]:
        d.polygon([p(*v) for v in pts], shade(c, g))


def bar(pts, c, w):
    d.line([p(*v) for v in pts], c, round(w * K), joint="curve")


def actor(x, j, talk, raisehand):
    skin = ["#f5b481", "#bf7957"][j]
    shirt = [orange, purple][j]
    s = m.sin(t * 4 + j)
    z = 0.04 * s + 0.13 * react
    h = x + 0.06 * m.sin(t * 2) + 0.09 * look
    for i in [-1, 1]:
        box(x + i * 0.28, 0, -0.68, 0.45, 0.62, 0.98, "#3e3754")
        box(x + i * 0.28, 0.1, -0.7, 0.47, 0.95, 0.23, milk)
    box(x, 0, 0.19, 1.29, 0.8, 1.21, shirt)
    box(x, 0, 1.23, 1.46, 0.93, 0.25, shirt)
    for i in [-1, 1]:
        bar([(x + i * 0.15, 0.44, 1.35), (x + i * 0.17, 0.45, 0.98)], milk, 0.033)
        box(x + i * 0.65, 0, 0.56, 0.34, 0.68, 0.76, shirt)
    box(h, 0, 1.42 + z, 1.18, 0.98, 1.16, skin)
    box(h, 0.1, 1.4 + z, 1.07, 0.91, 0.32, "#603833" if not j else ink)
    for i in [-1, 1]:
        box(h + i * 0.625, 0, 1.81 + z, 0.16, 0.23, 0.31, skin)
        a = h + 0.26 * i
        if (t + j + 0.25) % 2.47 > 0.11:
            box(a, 0.502, 1.99 + z, 0.26, 0.048, 0.177, milk)
            box(a + 0.081 * look, 0.54, 1.994 + z, 0.104, 0.039, 0.17, ink)
        else:
            bar([(a - 0.11, 0.522, 2.04 + z), (a + 0.11, 0.522, 2.04 + z)], ink, 0.047)
        bar(
            [
                (a - 0.13, 0.53, 2.24 + z + 0.1 * react),
                (a + 0.12, 0.53, 2.25 + z + 0.1 * react + 0.065 * s * i),
            ],
            ink,
            0.075,
        )
    box(h, 0.535, 1.83 + z, 0.19, 0.19, 0.15, skin)
    box(
        h,
        0.58,
        1.55 + z,
        0.37,
        0.048,
        0.035 + (0.12 * abs(m.sin(16 * t)) if talk else 0),
        ink,
    )
    if j:
        box(h, 0, 2.41 + z, 1.38, 1.14, 0.42, "#99d38c")
        box(h, 0, 2.31 + z, 1.45, 1.21, 0.22, "#bbff94")
        box(h + 0.27, 0.62, 2.32 + z, 0.22, 0.05, 0.16, milk)
    else:
        box(h, -0.15, 2.18 + z, 1.31, 0.8, 0.49, ink)
        for i in range(6):
            box(
                h - 0.54 + i * 0.21,
                0.22,
                2.31 + z + 0.08 * m.sin(4 * i),
                0.325,
                0.69,
                0.4 + 0.09 * m.sin(i),
                ink,
            )
        box(h - 0.66, 0.07, 1.72 + z, 0.07, 0.15, 0.18, "#ffe463")
    # A phone rises into view with the hand.
    if raisehand:
        v = 1 - smooth((u - 0.8) * 5)
        a = h + 1.02 + 0.14 * v
        b = 0.76 + 1.49 * v
        bar([(x + 0.72, 0.25, 0.68), (a, 0.98, b)], shirt, 0.29)
        box(a, 0.92, b - 0.08, 0.39, 0.27, 0.4, skin)
        box(a, 1.06, b, 0.47, 0.103, 0.77, "#583ec8")
        box(a - 0.1, 1.13, b + 0.1, 0.19, 0.055, 0.21, ink)
    else:
        for i in (-1, 1):
            box(
                x + i * 0.56,
                0.62,
                0.45 + 0.045 * m.sin(t * 14 + i),
                0.29,
                0.55,
                0.22,
                skin,
            )


def background():
    rect(0, 0, 720, 1280, "#453654")
    for i in range(8):
        rect(
            0,
            i * 80,
            720,
            81,
            [
                "#725686",
                "#926598",
                "#ad6c93",
                "#c87786",
                "#ee8878",
                "#ffac75",
                "#ffc977",
                "#ffdc85",
            ][i],
        )
    rng = random.Random(29)
    for i in range(17):
        x = i * 47 - 14
        y = rng.randrange(360, 570)
        rect(x, y, 46, 305, "#423751")
        for j in range(3):
            for k in range(5):
                if rng.random() < 0.48:
                    rect(x + 6 + 12 * j, y + 10 + 18 * k, 5, 8, "#f0b589")
    for i in (48, 340, 653):
        rect(i, 0, 15, 631, ink)
    rect(0, 582, 720, 30, ink)
    rect(0, 612, 720, 668, "#75515a")


def bubble(x, y, s, c=milk, n=30):
    w = font(n).getlength(s) + 40
    rect(x - w / 2, y - 29, w, 63, ink, 19)
    rect(x - w / 2, y - 34, w, 60, c, 19)
    txt(x, y - 6, s, n, ink)


def desk():
    box(0, 1.9, -2.8, 6, 0.18, 3, "#8f5752")
    box(0, 1.35, 0.19, 6, 1.55, 0.17, "#eead76")
    for j in range(7):
        box(j * 0.91 - 2.73, 2.01, -2.8, 0.033, 0.04, 3, "#71404a")


def laptop(x, j):
    box(x, 1, 0.38, 1.32, 0.81, 0.075, ink)
    box(x, 1.42, 0.4, 1.36, 0.11, 0.87, "#b4b0c8")
    a, b = p(x, 1.5, 0.86)
    tag(a, b, "SHIP IT" if j == 0 else "CTO", ink, milk, round(K * 0.11))


def tea(x):
    box(x, 1.17, 0.39, 0.37, 0.4, 0.56, "#fbdaab")
    box(x, 1.17, 0.94, 0.42, 0.45, 0.09, ink)
    bar([(x, 1.19, 1), (x + 0.13, 1.19, 1.38)], rose, 0.05)
    for i in range(5):
        box(x - 0.14 + i * 0.08, 1.39, 0.46, 0.046, 0.05, 0.05, ink)


def camera(x, k, y, angle):
    global X, K, ground, co, si
    X = x
    K = k
    ground = y
    co = m.cos(angle)
    si = m.sin(angle)


def founders(x, k, y, both=True):
    camera(x, k, y, 0.15 + 0.05 * m.sin(t * 1.6))
    background()
    if both or x < 0:
        actor(-1.03, 0, False, shot == 0)
    if both or x > 0:
        actor(1.07, 1, shot == 5, False)
    desk()
    if shot in (0, 1, 2) and (both or x < 0):
        laptop(-1.03, 0)
    if shot in (0, 1, 2) and (both or x > 0):
        laptop(1.07, 1)
    if shot < 3:
        tea(0.1)


def machine(x, y, w, name, mode):
    # The keyboard, bezel and screen form a single physical laptop.
    h = 0.666 * w
    d.polygon(
        [
            (x - w * 0.5, y + h),
            (x + w * 0.5, y + h),
            (x + w * 0.59, y + h + w * 0.19),
            (x - w * 0.59, y + h + w * 0.19),
        ],
        "#89889e",
    )
    rect(x - 0.59 * w, y + h + 0.19 * w, 1.18 * w, 0.025 * w, "#48435e", 4)
    for i in range(4):
        for j in range(11):
            a = (j - 5) * (0.083 + 0.003 * i) * w
            rect(
                x + a - 0.035 * w,
                y + h + (0.02 + 0.039 * i) * w,
                0.069 * w,
                0.03 * w,
                ink,
                2,
            )
    rect(x - w / 2, y, w, h, ink, 18)
    rect(x - w * 0.47, y + w * 0.036, w * 0.94, h - w * 0.073, "#fcf2de", 9)
    if mode == "prompt":
        txt(x, y + 0.14 * w, "Claude", 40, ink)
        count = int(smooth((u - 0.26) * 1.28) * 64)
        for j, (offset, line) in enumerate(
            [
                (0, "Build me a billion-dollar"),
                (25, "company."),
                (35, "Make no mistakes."),
            ]
        ):
            txt(x, y + w * (0.265 + j * 0.086), line[: max(0, count - offset)], 35, ink)
        tag(x, y + 0.55 * w, "ENTER" if u < 0.95 else "BUILDING…", orange, milk, 21)
    else:
        txt(
            x,
            y + w * 0.14,
            "localhost:3000" if mode != "public" else "demo.example",
            int(w * 0.088),
            ink,
        )
        d.line((x - w * 0.45, y + w * 0.22, x + w * 0.45, y + w * 0.22), "#ccbcaa", 3)
        if mode == "success" or mode == "public":
            rect(x - w * 0.35, y + w * 0.29, w * 0.70, w * 0.238, "#bcf295", 10)
            txt(x, y + w * 0.408, "RentSplit", int(0.118 * w), ink)
        elif mode == "fail":
            txt(x, y + w * 0.345, "Connection", int(w * 0.098), "#ae2732")
            txt(x, y + w * 0.461, "refused", int(w * 0.098), "#ae2732")
        else:
            txt(x, y + w * 0.37, "•••", 36, ink)
    if name:
        tag(x, y + h + w * 0.31, name, ink, milk, 23)


def loop(x, v, col):
    pts = [
        (
            x + int(125 * m.cos(-1.57 + 5.86 * i / 70)),
            int(709 + 122 * m.sin(-1.57 + 5.86 * i / 70)),
        )
        for i in range(71)
    ]
    pts = pts[: 2 + round(69 * smooth(v))]
    d.line(pts, ink, 18)
    d.line(pts, col, 10)
    a, b = pts[-1]
    d.ellipse((a - 11, b - 11, a + 11, b + 11), col)
    if v > 0.85:
        d.polygon([(x - 21, 586), (x - 62, 566), (x - 53, 609)], col)


def parcel():
    camera(-0.18, 173 + 13 * u, 785, 0.29 - 0.21 * u)
    background()
    actor(-0.87, 0, False, False)
    actor(0.97, 1, False, False)
    desk()
    # Carton, laptop dropping into it, then flaps closing.
    box(0, 0.89, 0.37, 2.48, 0.12, 1.05, "#ba7f48")
    z = 2.05 - 1.6 * smooth((u - 0.13) * 3.35)
    box(0, 1.47, z, 2.12, 1, 0.14, "#d6d4ed")
    if z > 1.25:
        tag(*p(0, 1.96, z + 0.12), "SHIP IT", ink, lime, 22)
    box(0, 2.08, 0.37, 2.48, 0.12, 1.05, "#f0b06c")
    for side in [-1, 1]:
        box(1.18 * side, 1.48, 0.37, 0.12, 1.18, 1.05, "#c98953")
        ang = 2.25 * (1 - smooth((u - 0.42) * 4))
        a = side * 1.23
        b = a - side * 1.23 * m.cos(ang)
        d.polygon(
            [
                p(x, y, h)
                for x, y, h in [
                    (a, 0.85, 1.42),
                    (b, 0.85, 1.42 + 1.23 * m.sin(ang)),
                    (b, 2.13, 1.42 + 1.23 * m.sin(ang)),
                    (a, 2.13, 1.42),
                ]
            ],
            ["#ffcf8b", "#eab16b"][int(side > 0)],
        )
    if u > 0.68:
        box(0, 1.48, 1.43, 0.26, 1.31, 0.01, "#ffd281")
        x, y = p(0, 2.16, 0.94)
        rect(x - 133, y - 55, 266, 110, milk, 6)
        txt(x, y - 26, "TO: YC    /    $38.00", 23, ink)
        for j in range(49):
            rect(x - 112 + j * 4.5, y + 1, 1 + (j * 7 % 4), 35, ink)


def scene():
    if shot == 0:
        founders(-0.93, 197 + 21 * u, 856, False)
        tag(239, 125, "PRE-SEED PETER    /    01", ink, lime, 23)
        for i, s in enumerate(
            [
                "11:02  •  just one scroll",
                "12:02  •  still scrolling",
                "14:02  •  3h on Twitter",
            ]
        ):
            if u > i * 0.32:
                tag(433, 212 + int(15 * m.sin(u * 14)), s, ink, rose, 24)
    elif shot == 1:
        founders(0.03, 147 + 22 * smooth(u), 770)
        tag(355, 148, "YC  /  APPLICATION CLOSES IN", ink, milk, 25)
        tag(350, 246, "44:%02d" % (59 - int(u * 3)), orange, milk, 56)
    elif shot == 2:
        if u < 0.27:
            founders(-1.01, 192, 841, False)
        else:
            background()
            rect(0, 625, 720, 655, "#ad7057")
            machine(347, 290, 550 + 30 * u, "", "prompt")
            for j in [-1, 1]:
                x = 350 + j * 158 + 15 * m.sin(18 * t)
                y = 791 + 11 * m.cos(24 * t + j)
                rect(x - 65, y, 131, 131, "#ec9961", 18)
                for n in range(4):
                    rect(
                        x - 65 + n * 33,
                        y - 34 - 17 * m.sin(t * 19 + n),
                        30,
                        98,
                        "#ffc692",
                        9,
                    )
                rect(x - 82, y + 93, 166, 480, orange, 13)
    elif shot in [3, 4, 5, 6]:
        founders(0.02 + 0.04 * m.sin(2 * t), 142 + 4 * m.sin(t), 661)
        if shot == 3 and u < 0.34:
            x = 183 + 349 * smooth(u * 3)
            bubble(x, 188, "localhost:3000", milk, 28)
        if shot in (4, 5):
            tag(360, 135, "localhost:3000", ink, milk, 36)
        a, b = 193, 526
        machine(a, 616, 282, "PETER", "success")
        machine(b, 616, 282, "ME", "fail" if shot != 3 or u > 0.61 else "wait")
        if shot in (4, 5):
            me = shot == 5
            v = (u - 0.14) * 2.45 if not me else u * 2.7
            if v > 0:
                loop(b if me else a, v, rose if me else lime)
            if v > 0.78:
                tag(
                    352,
                    232,
                    "NO APP HERE" if me else "APP RUNNING HERE",
                    ink,
                    rose if me else lime,
                    24,
                )
        if shot == 6:
            tag(360, 110, "PUBLIC SERVER", ink, lime, 26)
            if u > 0.12:
                for j in range(3):
                    rect(282, 147 + j * 39, 156, 37, ink, 6)
                    rect(298, 160 + j * 39, 12, 12, lime, 4)
                    rect(322, 160 + j * 39, 90, 10, "#645879", 3)
                for x in (a, b):
                    v = smooth((u - 0.24) * 2.4)
                    d.line((x, 610, x, 610 - 285 * v), ink, 6)
                    d.line((x, 610, x, 610 - 285 * v), lime, 3)
                    if v >= 1:
                        d.line((x, 325, 360, 325, 360, 260), lime, 4)
                    if u > 0.66:
                        machine(x, 616, 282, "PETER" if x == a else "ME", "public")
                if u > 0.69:
                    tag(360, 536, "THE PLAN", ink, lime, 23)
    else:
        parcel()


script = [
    [
        (0, "Your broke, chopped"),
        (0.18, "homeboy Peter"),
        (0.32, "has spent the last"),
        (0.475, "three hours"),
        (0.59, "gooning to ABGs"),
        (0.8, "on Twitter."),
    ],
    [(0, "His YC application"), (0.42, "is due in"), (0.56, "45 minutes.")],
    [
        (0, "He opens Claude"),
        (0.18, "and types,"),
        (0.33, "“Build me a"),
        (0.45, "billion-dollar company."),
        (0.73, "Make no mistakes.”"),
    ],
    [
        (0, "He sends me the demo."),
        (0.32, "Works on his laptop."),
        (0.61, "Mine says"),
        (0.735, "connection refused."),
    ],
    [
        (0, "Look at the link."),
        (0.2, "Localhost means"),
        (0.38, "THIS computer."),
        (0.57, "On Peter’s laptop,"),
        (0.76, "that’s Peter’s laptop."),
    ],
    [
        (0, "On mine, it points"),
        (0.28, "right back at me."),
        (0.58, "I’m not running his app."),
    ],
    [
        (0, "I told him to put the demo"),
        (0.32, "on a public server"),
        (0.62, "and send YC the link."),
    ],
    [(0, "Peter paid $38"), (0.46, "to ship them"), (0.69, "his laptop.")],
]


def draw(i, v, clock):
    global d, t, u, shot, look, react
    t = clock
    shot = i
    u = v
    look = 0.7 * m.sin(t * 2) if i != 7 else -0.99
    react = (1 if i == 1 or i == 7 else 0.3) * abs(m.sin(5 * t))
    im = Image.new("RGB", (720, 1280), ink)
    d = ImageDraw.Draw(im)
    scene()
    line = [s for q, s in script[i] if v >= q][-1]
    n = 56
    while font(n).getlength(line) > 590:
        n -= 1
    d.text(
        (343, 1030),
        line,
        lime if line == script[i][-1][1] else milk,
        font(n),
        anchor="mm",
        stroke_width=6,
        stroke_fill=ink,
    )
    if i == 7 and v > 0.87:
        tag(344, 1126, "@cybersec.peter", ink, milk, 24)
    return im


if __name__ == "__main__":
    if len(sys.argv) != 3 or not ff:
        raise SystemExit(
            "Use python studio/ship_it.py takes.json output.mp4 with ffmpeg on PATH"
        )
    scratch = tempfile.TemporaryDirectory()
    tmp = Path(scratch.name)
    raw = bytearray()
    spans = []
    for v in json.load(open(Path(sys.argv[1]))):
        a = sp.check_output(
            [
                ff,
                "-loglevel",
                "error",
                "-i",
                "pipe:0",
                "-af",
                "asetrate=23300,aresample=24000,atempo=1.23",
                "-ar",
                "24000",
                "-f",
                "s16le",
                "-",
            ],
            input=base64.b64decode(v),
        )
        spans.append((len(raw) / 48000, len(a) / 48000))
        raw += a + bytes(17760 if len(spans) == 7 else 2400)
    raw += bytes(27000)
    print(spans)
    import array

    samples = array.array("h", raw)
    for j in range(int(spans[-1][0] * 24000 / 9000) - 1):
        for f, amp in [
            (
                110 * 2 ** ([0, 3, 5, 7][j // 4 % 4] / 12) * (1 if j % 2 == 0 else 2),
                690,
            ),
            (660 if j % 2 else 494, 155),
        ]:
            for n in range(min(7800, len(samples) - j * 9000)):
                a = j * 9000 + n
                samples[a] = max(
                    -32767,
                    min(
                        32767,
                        samples[a]
                        + int(
                            amp
                            * m.sin(n * 6.283 * f / 24000)
                            * m.exp(-n / 1780)
                            * min(1, n / 170)
                        ),
                    ),
                )

    def fx(t, f, l, amp, drop=0):
        k = int(t * 24000)
        for n in range(int(l * 24000)):
            v = n / 24000
            samples[k + n] = max(
                -32767,
                min(
                    32767,
                    samples[k + n]
                    + int(
                        amp
                        * m.sin(6.283 * v * (f + v * drop))
                        * m.exp(-v * 5 / l)
                        * min(1, n / 80)
                    ),
                ),
            )

    for i, v, f in [
        (1, 0.01, 880),
        (1, 0.068, 1174),
        (3, 0.1, 620),
        (3, 0.37, 880),
        (3, 0.68, 137),
        (4, 0.56, 900),
        (5, 0.4, 141),
        (6, 0.7, 735),
        (7, 0.4, 95),
        (7, 0.7, 460),
    ]:
        fx(spans[i][0] + spans[i][1] * v, f, 0.32, 4300)
    for pos in range(22):
        fx(
            spans[2][0] + spans[2][1] * (0.31 + 0.029 * pos),
            490 + pos % 4 * 75,
            0.05,
            1650,
            -3600,
        )
    with wave.open(str(tmp / "mix.wav"), "wb") as w:
        w.setparams((1, 2, 24000, 0, "NONE", ""))
        w.writeframes(samples.tobytes())
    proc = sp.Popen(
        [
            ff,
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "720x1280",
            "-r",
            "24",
            "-i",
            "-",
            "-i",
            tmp / "mix.wav",
            "-af",
            "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar",
            "48000",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            Path(sys.argv[2]),
        ],
        stdin=sp.PIPE,
    )
    for j in range(m.ceil(len(raw) / 2000)):
        t0 = j / 24
        i = max(k for k, (start, h) in enumerate(spans) if t0 >= start)
        start, h = spans[i]
        proc.stdin.write(draw(i, min(1, (t0 - start) / h), t0).tobytes())
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("Encoding failed")
    scratch.cleanup()
