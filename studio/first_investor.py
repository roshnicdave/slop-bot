"""First Investor. Render the ordered narration map from studio.narrate."""

import math as m, subprocess as sp, wave, json, base64, functools, random, shutil, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageColor

repo = Path(__file__).resolve().parents[1]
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
        v = smooth((u - 0.05) * 5)
        a = h + 0.93 + 0.14 * v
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


sky = "#8cd9ff"
amber = "#ffca43"
blue = "#2263b8"
paper = "#fffdf3"


def title(x, y, s, n, c=milk):
    while font(n).getlength(s) > 583:
        n -= 1
    d.text((x, y), s, c, font(n), anchor="mm", stroke_width=5, stroke_fill=ink)


def facecam(x, k, hand=False, talk=False, both=False, y=832):
    camera(x, k, y, 0.155 + 0.06 * m.sin(2 * t))
    background()
    if x <= 0 or both:
        actor(-1, 0, talk, hand)
    if x > 0 or both:
        actor(1.05, 1, False, False)
    desk()


def monitor(a, b, w, h, brand, c):
    rect(a - 10, b - 10, w + 20, h + 20, ink, 24)
    rect(a, b, w, h, paper, 14)
    rect(a, b, w, 53, c, 12)
    rect(a, b + 36, w, 17, c)
    txt(a + 104, b + 25, brand, 24)
    for j in range(3):
        d.ellipse((a + w - 84 + j * 24, b + 20, a + w - 72 + j * 24, b + 32), milk)


def pointer(x, y):
    d.polygon(
        [
            (x, y),
            (x + 10, y + 63),
            (x + 24, y + 46),
            (x + 40, y + 72),
            (x + 52, y + 65),
            (x + 36, y + 40),
            (x + 60, y + 39),
        ],
        fill=milk,
        outline=ink,
        width=4,
    )


def startup():
    facecam(-0.89, 195 + 18 * u, 809, True)
    tag(211, 125, "PRE-SEED PETER   /   02", ink, lime, 23)
    v = smooth((u - 0.13) * 6)
    b = round(1340 - 676 * v)
    monitor(53, b, 591, 244, "RentSplit", ink)
    txt(218, b + 101, "Pitch deck hits", 32, ink)
    n = round(max(0, min(1, (u - 0.38) / 0.41)) * 17)
    for j in range(n):
        rect(91 + 16 * j, b + 196 - j * 3, 11, 14 + j * 3, "#27935e", 3)
    txt(526, b + 159, str(n), 121, ink)
    if u > 0.32:
        tag(433, 224, "MRR    $0.00", ink, rose, 27)
    if u > 0.79:
        for j in range(45):
            x = (j * 921 + u * 600) % 720
            h = ((j * 157) % 620) + 1800 * (u - 0.79)
            rect(x, h, 7, 14, [lime, orange, rose, sky][j % 4])


def tour():
    # The apartment is a live orbiting 3D model inside the listing.
    rect(0, 0, 720, 1280, "#202038")
    monitor(22, 132, 676, 810, "Zillow", blue)
    txt(359, 243, "SoMa   /   San Francisco", 37, ink)
    rect(23, 289, 674, 491, "#bae6f3")
    camera(0, 117 + 14 * smooth(u * 2), 681, 0.71 - 0.6 * u)
    box(0, 0, -0.2, 4.04, 3.2, 0.21, "#eaaf70")
    box(0, -1.58, 0, 4, 0.1, 2.45, "#fff2ce")
    box(1.98, 0, 0, 0.1, 3.16, 2.45, "#b5c4a4")
    box(-0.35, -1.5, 0.78, 2.28, 0.06, 1.42, "#83bbda")
    for i in range(5):
        h = 0.34 + 0.16 * (i * 17 % 5)
        box(-1.23 + i * 0.425, -1.44, 0.78, 0.38, 0.04, h, "#496f91")
    box(-0.32, -1.38, 0.77, 0.07, 0.07, 1.46, milk)
    box(-1, -0.42, 0.06, 1.41, 2, 0.32, "#79575d")
    box(-1, -0.42, 0.38, 1.42, 2, 0.17, milk)
    box(-1, -1, 0.55, 1, 0.47, 0.15, paper)
    box(-1, -0.06, 0.55, 1.44, 1.33, 0.16, purple)
    box(1.33, -0.22, 0, 0.88, 1.3, 0.76, "#875446")
    box(1.33, -0.22, 0.77, 0.98, 1.36, 0.09, milk)
    box(1.25, -0.49, 0.87, 0.61, 0.09, 0.41, ink)
    box(1.25, -0.429, 0.92, 0.54, 0.04, 0.32, sky)
    box(0.51, -0.2, 0.02, 0.59, 0.6, 0.5, orange)
    box(1.4, 1, 0, 0.43, 0.44, 0.6, "#d36140")
    for i in [-1, 0, 1]:
        bar(
            [(1.4, 1, 0.53), (1.4 + i * 0.22, 1, 0.96 + 0.19 * (i == 0))],
            "#23704c",
            0.14,
        )
    txt(238, 864, "$6,800/mo", 59, ink)
    tag(526, 862, "STUDIO", blue, milk)
    tag(360, 341, "3D TOUR   •   282 SQ FT", ink, milk, 24)
    if u > 0.6:
        rect(478, 588, 236, 186, ink, 16)
        rect(486, 596, 220, 170, "#edaf94", 12)
        d.ellipse((533, 630, 656, 755), "#f6b886")
        rect(525, 605, 140, 54, ink, 11)
        for x in (565, 617):
            rect(x, 676, 14, 17, ink, 3)
        rect(576, 714, 35, 9, ink, 2)
        tag(592, 754, "PETER   •   LIVE", ink, lime, 17)


def booth(v, final=False):
    camera(
        -0.36 if final else -0.67,
        168 + 14 * v if final else 201 - 15 * v,
        810,
        0.31 - 0.17 * v,
    )
    rect(0, 0, 720, 1280, "#3c284e")
    for j in range(18):
        rect(j * 43, 0, 26, 975, "#563957", 6)
    tag(
        357,
        145,
        "FOUNDER MODE   /   REC" if not final else "THE NEGOTIATION",
        ink,
        rose,
        29,
    )
    actor(-1, 0, True, False)
    # Headphones and an articulated microphone.
    for a in (-1, 1):
        box(-1 + a * 0.697, 0.13, 1.83, 0.224, 0.63, 0.65, ink)
    bar(
        [
            (-1.76, 0.01, 2),
            (-1.74, 0, 2.85),
            (-1.5, 0, 3.09),
            (-0.5, 0, 3.09),
            (-0.27, 0, 2.85),
            (-0.26, 0, 2),
        ],
        ink,
        0.09,
    )
    box(1.12, -0.03, 0.06, 1.39, 0.5, 1.86, "#754578")
    box(1.12, 0.16, 1.76, 1.29, 0.33, 0.41, "#985385")
    desk()
    x = -0.53 + 0.05 * m.sin(5 * t)
    bar([(-1.97, 1.46, 0.38), (-2.05, 1.26, 1.22), (x, 1.06, 1.46)], ink, 0.055)
    box(x, 1.06, 1.23, 0.32, 0.33, 0.56, "#493b55")
    for j in range(5):
        box(x, 1.24, 1.38 + j * 0.072, 0.3, 0.022, 0.028, ink)
    box(x, 1.25, 1.28, 0.07, 0.05, 0.05, orange)
    if final:
        b = round(745 - 275 * smooth((v - 0.22) * 2.6))
        card(507, b, 234)
        tag(505, b + 126, "deck.jpg", ink, lime, 24)
        if v > 0.62:
            bubble(489, 345, "Best I can do: $0.", milk, 23)
    else:
        tag(365, 890, "LISTENERS   0", ink, lime, 25)
        if v > 0.13:
            bubble(403, 265, "“We never chased money.”", milk, 24)


def montage():
    if u < 0.3:
        v = u / 0.3
        facecam(0, 151, False, True, True, 727)
        share = round(50 - 25 * smooth(v * 1.6))
        x = 86 + (100 - share) * 5.38
        tag(360, 173, "EQUITY SPLIT", ink, milk, 29)
        rect(74, 702, 564, 133, ink, 24)
        rect(86, 715, x - 86, 105, orange, 10)
        rect(x, 715, 624 - x, 105, purple, 10)
        txt(185, 766, f"PETER  {100 - share}%", 28, ink)
        txt((624 + x) / 2, 766, f"{share}%", 30, milk)
        pointer(x, 785)
    elif u < 0.59:
        v = (u - 0.3) / 0.29
        facecam(-0.87, 166, False, False, False, 723)
        monitor(42, 566, 633, 336, "LinkedIn", blue)
        txt(325, 674, "Peter  •  Co-founder", 37, ink)
        txt(340, 751, "Backed by Silicon Valley"[: round(v * 38)], 34, blue)
        tag(528, 847, "Saved" if v > 0.73 else "Save", blue, milk)
        pointer(350 + 158 * smooth(v * 1.6), 893 - 57 * smooth(v * 1.6))
    else:
        booth((u - 0.59) / 0.41)


def logs():
    facecam(1.03, 164, False, False, False, 656)
    b = 644 - 124 * smooth(u * 4)
    rect(25, b, 666, 437, ink, 25)
    txt(353, b + 32, "ACCESS LOG    /    17 PAGE HITS", 28, lime)
    for j in range(5):
        y = b + 114 + j * 65
        if u > j * 0.064:
            txt(101, y, f"#{j + 13}", 25, rose)
            txt(254, y, "GET /deck", 23)
            txt(485, y, "PreviewBot/1.0", 25, lime if u > 0.53 else milk)
    if u > 0.46:
        d.rounded_rectangle((360, b + 74, 624, b + 417), 14, outline=lime, width=4)
        tag(488, b + 74, "User-Agent", lime, ink, 22)


def card(x, y, w):
    h = w * 0.64
    rect(x - w / 2 - 5, y - h / 2 - 5, w + 10, h + 10, ink, 10)
    rect(x - w / 2, y - h / 2, w, h, orange, 9)
    txt(x, y - 4, "RentSplit", int(0.175 * w), ink)
    txt(x, y + h * 0.28, "SEED   /   $2M", int(0.08 * w), milk)


def bot(x, z, wave, carry):
    c = "#57dadd"
    if shot == 4:
        c = [sky, amber, rose][min(2, int(u * 3))]
    for i in [-1, 1]:
        box(
            x + i * 0.22, 0.46, z + 0.07 + 0.15 * max(0, i * wave), 0.29, 0.42, 0.2, ink
        )
    box(x, 0.45, z + 0.27, 0.75, 0.52, 0.55, c)
    box(x, 0.45, z + 0.86, 0.97, 0.65, 0.66, c)
    box(x, 0.79, z + 0.94, 0.83, 0.045, 0.45, ink)
    for i in [-1, 1]:
        box(x + i * 0.18, 0.83, z + 1.07, 0.076, 0.03, 0.21, lime)
        bar(
            [(x + i * 0.41, 0.6, z + 0.71), (x + i * 0.49, 1, z + 0.49 + 0.1 * wave)],
            c,
            0.14,
        )
    bar([(x, 0.35, z + 1.5), (x, 0.35, z + 1.72)], ink, 0.046)
    box(x, 0.35, z + 1.69, 0.14, 0.13, 0.13, rose)
    if carry:
        card(*p(x, 1.09, z + 0.55), 140)


def factory():
    v = (min(u, 0.999) * 3) % 1 if shot == 4 else min(1, u * 1.42)
    camera(0.05, 119 + 9 * m.sin(u * 3), 808, 0.21 - 0.14 * u)
    rect(0, 0, 720, 1280, "#342552")
    for j in range(11):
        rect(j * 76, 0, 5, 1280, "#493563")
    box(0, 0, -1.2, 7, 3.23, 1.2, "#664679")
    for j in range(14):
        box(-3.8 + (j * 0.55 + t % 1 * 0.55), 0.5, 0.01, 0.36, 1.56, 0.06, "#bc8bfd")
    box(1.73, -0.5, 0.03, 1.53, 1.42, 3.49, "#86abc4")
    for j in range(6):
        box(1.73, 0.26, 0.23 + j * 0.49, 1.27, 0.15, 0.36, ink)
        for l in range(3):
            box(
                1.33 + 0.16 * l,
                0.36,
                0.33 + j * 0.49,
                0.075,
                0.03,
                0.081,
                lime if (j + l + int(t * 6)) % 3 else orange,
            )
    tag(*p(1.72, 0, 3.79), "SERVER", ink, sky, 23)
    x = (
        -1.9 + 2.61 * smooth(v / 0.47)
        if v < 0.49
        else 0.71 - 2.61 * smooth((v - 0.49) / 0.51)
    )
    bot(x, 0.12 + 0.069 * abs(m.sin(v * 25)), m.sin(v * 25), v > 0.48)
    if shot == 4:
        txt(345, 144, "PitchChat   /   edit " + str(min(17, 15 + int(u * 3))), 30, rose)
        bubble(
            345,
            237,
            ["“Hey, quick question”", "“Quick question”", "“Hey”"][min(2, int(3 * u))],
            milk,
            31,
        )
        tag(305, 391, "GET /deck" if v < 0.48 else "GET /deck.jpg", lime, ink, 28)
        if v > 0.75:
            card(128, 495, 154)
    else:
        tag(356, 184, "17 PAGE REQUESTS", lime, ink, 37)
        tag(356, 280, "HUMAN CLICKS    ?" if u > 0.28 else " ", ink, rose, 33)
        if v > 0.53:
            card(181, 426, 201)


def unread():
    facecam(-1, 176, True, False, False, 730)
    y = round(965 - 401 * smooth(u * 4))
    monitor(55, y, 588, 319, "PitchChat", ink)
    txt(291, y + 100, "VC partner   •   Direct message", 26, ink)
    rect(186, y + 141, 409, 89, "#ded3fe", 20)
    txt(329, y + 183, "Hey   (edited)", 28, ink)
    card(522, y + 186, 105)
    tag(459, y + 270, "UNREAD", ink, rose, 28)


lines = [
    [
        (0, "Your broke, chopped"),
        (0.17, "homeboy Peter thinks"),
        (0.34, "a partner at"),
        (0.46, "Andreessen Horowitz"),
        (0.64, "opened our pitch deck"),
        (0.8, "SEVENTEEN TIMES."),
    ],
    [(0, "He’s touring apartments"), (0.36, "in San Francisco."), (0.73, "Virtually.")],
    [
        (0, "He cut my equity in half,"),
        (0.3, "updated his LinkedIn,"),
        (0.59, "and started rehearsing"),
        (0.78, "his first podcast."),
    ],
    [
        (0, "So I pulled the server logs."),
        (0.34, "Seventeen requests."),
        (0.57, "Same user agent."),
        (0.82, "PreviewBot."),
    ],
    [
        (0, "Every time he edited"),
        (0.19, "the message,"),
        (0.32, "the chat app fetched"),
        (0.5, "our page and thumbnail"),
        (0.73, "to rebuild the preview."),
    ],
    [(0, "An HTTP request"), (0.36, "doesn’t prove"), (0.6, "a person clicked.")],
    [(0, "The message is"), (0.44, "still unread.")],
    [(0, "Peter’s been negotiating"), (0.52, "against a JPEG.")],
]


def draw(i, v, clock):
    global t, u, shot, d, react, look
    t = clock
    shot = i
    u = v
    look = 0.83 * m.sin(2 * t) if shot != 7 else 1
    react = abs(m.sin(3 * t)) * 0.6
    im = Image.new("RGB", (720, 1280), ink)
    d = ImageDraw.Draw(im)
    [startup, tour, montage, logs, factory, factory, unread, lambda: booth(u, True)][
        i
    ]()
    line = [s for q, s in lines[i] if v >= q][-1]
    words = line.split()
    parts = [line]
    if len(line) > 18:
        k = min(
            range(1, len(words)),
            key=lambda j: abs(len(" ".join(words[:j])) - len(" ".join(words[j:]))),
        )
        parts = [" ".join(words[:k]), " ".join(words[k:])]
    for r, s in enumerate(parts):
        title(346, 1003 + 63 * r, s, 55, lime if line == lines[i][-1][1] else milk)
    if i == 7:
        tag(344, 1136, "@cybersec.peter", ink, rose, 25)
    return im


if __name__ == "__main__":
    if len(sys.argv) != 3 or not ff:
        raise SystemExit(
            "Use python studio/first_investor.py takes.json output.mp4 with ffmpeg on PATH"
        )
    scratch = tempfile.TemporaryDirectory()
    tmp = Path(scratch.name)
    raw = bytearray()
    spans = []
    for v in json.load(open(Path(sys.argv[1]))).values():
        a = sp.check_output(
            [
                ff,
                "-loglevel",
                "error",
                "-i",
                "pipe:0",
                "-af",
                "asetrate=23300,aresample=24000,atempo=1.175",
                "-ar",
                "24000",
                "-f",
                "s16le",
                "-",
            ],
            input=base64.b64decode(v),
        )
        spans.append((len(raw) / 48000, len(a) / 48000))
        raw += a + bytes(14000 if len(spans) == 7 else 2300)
    raw += bytes(36000)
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
        (0, 0.8, 740),
        (0, 0.84, 988),
        (1, 0.71, 250),
        (2, 0.17, 160),
        (2, 0.52, 992),
        (2, 0.63, 450),
        (3, 0.34, 341),
        (3, 0.74, 880),
        (5, 0.28, 270),
        (6, 0.45, 145),
        (7, 0.74, 132),
    ]:
        fx(spans[i][0] + spans[i][1] * v, f, 0.32, 4300)
    for i in range(3):
        for j in range(2):
            fx(
                spans[4][0] + spans[4][1] * (i + 0.47 + 0.19 * j) / 3,
                480 + 220 * j,
                0.14,
                2500,
            )
    for j in range(17):
        fx(spans[0][0] + spans[0][1] * (0.38 + 0.024 * j), 330 + j * 21, 0.095, 1400)
    for j in range(9):
        fx(spans[3][0] + 0.067 * j, 240 + j * 30, 0.08, 1250)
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
