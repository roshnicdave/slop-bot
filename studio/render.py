"""Render a private JSON shot list. No publishing or Telegram access."""

import array
import hashlib
import itertools
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

from PIL import Image, ImageDraw

from . import first_investor as g

SCENES = {"lab", "desk", "phone", "reaction", "rack", "route", "gate", "receipt"}
FPS = 24


def validate(plan):
    if not re.fullmatch(r"series-[a-z0-9-]{1,48}", plan["episode"]):
        raise ValueError("Invalid episode")
    shots = plan["shots"]
    if not 1 <= len(shots) <= 16:
        raise ValueError("Expected 1–16 shots")
    if any(s.get("scene") == "lab" for s in shots):
        from cyberquiz.scenarios import validate as validate_lab

        validate_lab(plan["lab"])
    for s in shots:
        if s["scene"] not in SCENES or s.get("actor", 0) not in (0, 1):
            raise ValueError("Unknown scene or actor")
        if not 1 <= len(s["phrases"]) <= 20 or any(
            not isinstance(p, str) or not 1 <= len(p.split()) <= 5 or len(p) > 46
            for p in s["phrases"]
        ):
            raise ValueError("Use short spoken phrases")
        if any(
            not isinstance(s.get(k, ""), str) or len(s.get(k, "")) > 30
            for k in ("label", "result")
        ):
            raise ValueError("Use short prop labels")
        if "at" in s:
            a = s["at"]
            if (
                len(a) != len(s["phrases"])
                or a[0] != 0
                or not all(isinstance(v, (float, int)) and math.isfinite(v) for v in a)
                or any(x >= y for x, y in itertools.pairwise(a))
            ):
                raise ValueError("Invalid caption times")


def speech(s):
    return " ".join(s["phrases"])


def voice(plan, folder, paid):
    from cyberquiz import fish_voice, store

    cfg = store.config()
    ref = cfg["fish_voice_reference_id"]
    takes = {}
    order = []
    for s in plan["shots"]:
        line = speech(s)
        key = "clip" + hashlib.sha256((ref + "\0" + line).encode()).hexdigest()[:20]
        path = folder / (key + ".wav")
        if not path.exists():
            takes[key] = (key, line, path)
        order.append(path)
    if takes:
        if (
            not paid
            or not cfg.get("series_enabled")
            or not cfg["generation_enabled"]
            or cfg.get("emergency_pause")
            or cfg["voice_provider"] != "fish"
        ):
            raise ValueError(
                "Missing takes. Check controls and explicitly request --voice to reserve new lines."
            )
        fish_voice.narrate(
            store.connect(), plan["episode"], ref, list(takes.values()), cfg
        )
    return order


def frame(s, i, v, t, phrase, lab=None):
    im = Image.new("RGB", (720, 1280), g.ink)
    g.d = ImageDraw.Draw(im)
    g.t, g.u, g.shot = t, v, i
    g.look = math.sin(3 * t)
    g.react = abs(math.cos(4 * t))
    scene = s["scene"]
    j = s.get("actor", 0)
    x = (-1, 1.05)[j]
    label = s.get("label", "")
    result = s.get("result", "")
    color = g.rose if s.get("blocked") else g.lime
    if scene in ("desk", "phone", "reaction"):
        g.background()
        k = {"desk": 125, "phone": 175, "reaction": 246}[scene] + v * 22
        g.camera(
            0 if scene == "desk" else x + (0.32 if scene == "phone" else 0),
            k,
            515 + 1.82 * k,
            0.12 * math.sin(t * 2),
        )
        for a, pos in enumerate((-1, 1.05)):
            g.actor(pos, a, a == j, scene == "phone" and a == j)
        g.desk()
        if scene == "desk":
            g.laptop(-1, 0)
            g.laptop(1, 1)
            g.tea(0)
        if label:
            g.tag(335, 173, label, g.ink, g.milk, 29)
        if result and v > 0.46:
            g.bubble(337, 746, result, color, 30)
    elif scene == "lab":
        from cyberquiz.clean_visual import diagram

        phase = s["phase"]
        fixed = phase == "fix"
        g.tag(
            342,
            175,
            {"question": "YOUR CALL", "reveal": "THE CLUE", "fix": "AFTER THE FIX"}[
                phase
            ],
            g.ink,
            g.lime if fixed else g.amber,
            30,
        )
        diagram(g.d, lab, fixed)
        if phase == "question":
            g.rect(92, 689, int(504 * (1 - v)) + 1, 9, g.amber)
            for j, option in enumerate(lab["options"]):
                g.txt(340, 736 + 41 * j, "ABCD"[j] + ". " + option, 28, g.milk, 566)
        else:
            g.txt(
                340,
                742,
                lab["fix"] if fixed else lab["answer"],
                40,
                g.lime if fixed else g.amber,
                570,
            )
        g.txt(340, 287, lab["question"].replace("\n", " "), 32, g.milk, 585)
    elif scene == "receipt":
        y = round(1160 - 913 * g.smooth(v * 4))
        g.rect(94, y, 504, 555, g.paper, 18)
        g.txt(346, y + 86, label, 42, g.ink, 460)
        for n in range(5):
            g.rect(135, y + 165 + 28 * n, 391 - 44 * (n % 3), 10, "#cfc8bf")
        if v > 0.36:
            g.txt(346, y + 395, result, 78, g.ink, 450)
            g.rect(153, y + 460, 365 * g.smooth((v - 0.4) * 4), 9, g.orange)
    else:
        # A cutaway with actual depth, moving packets and a policy barrier.
        g.camera(0, 104 + 8 * v, 712, 0.22 * math.sin(3 * v))
        g.box(0, 0, -0.35, 7, 4, 0.32, "#37426b")
        for side in (-1, 1):
            for h in range(5 if scene == "rack" else 3):
                g.box(side * 2, 0, h * 0.53, 1.12, 1.35, 0.5, "#63709f")
                for n in range(3):
                    g.box(
                        side * 2 - 0.34 + n * 0.23,
                        0.69,
                        h * 0.53 + 0.22,
                        0.11,
                        0.03,
                        0.1,
                        g.lime if (int(t * 6) + n + h) % 3 else g.amber,
                    )
        g.bar([(-2, 0, 0.4), (2, 0, 0.4)], g.sky, 0.055)
        if scene == "gate":
            g.box(
                0,
                0,
                0.1 + 1.6 * (0 if s.get("blocked") else g.smooth((v - 0.28) * 6)),
                0.13,
                1.3,
                1.85,
                color,
            )
        progress = g.smooth(v * 1.38)
        dest = -0.29 if s.get("blocked") else 1.38
        pos = -1.36 + (dest + 1.36) * progress
        g.box(pos, 0, 0.29, 0.34, 0.36, 0.34, color)
        g.txt(340, 228, label, 44, g.milk, 590)
        if v > 0.55:
            g.txt(340, 800, result, 49, color, 575)
    words = phrase.split()
    parts = [phrase]
    if g.font(56).getlength(phrase) > 572 and len(words) > 1:
        k = min(
            range(1, len(words)),
            key=lambda n: abs(len(" ".join(words[:n])) - len(" ".join(words[n:]))),
        )
        parts = [" ".join(words[:k]), " ".join(words[k:])]
    for n, line in enumerate(parts):
        g.title(335, 926 + n * 65, line, 56, g.milk)
    return im


def render(plan, paths, tmp):
    audio = array.array("h")
    spans = []
    cues = []
    for s, path in zip(plan["shots"], paths, strict=True):
        start = len(audio) / 24000
        raw = subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(path),
                "-af",
                "atempo=1.12",
                "-ac",
                "1",
                "-ar",
                "24000",
                "-f",
                "s16le",
                "-",
            ]
        )
        audio.frombytes(raw)
        duration = len(raw) / 48000
        phrases = s["phrases"]
        weights = [len(p.split()) + len(p) / 8 for p in phrases]
        times = s.get(
            "at",
            [duration * sum(weights[:k]) / sum(weights) for k in range(len(weights))],
        )
        if times[-1] >= duration:
            raise ValueError("Caption outside take")
        cues.extend((start + a, p) for a, p in zip(times, phrases))
        spans.append((start, duration))
        audio.extend([0] * 1800)
    audio.extend([0] * 7200)
    if not 8 <= len(audio) / 24000 <= 45:
        raise ValueError("Outside series duration")
    wav = tmp / "mix.wav"
    with wave.open(str(wav), "wb") as w:
        w.setparams((1, 2, 24000, 0, "NONE", ""))
        w.writeframes(audio.tobytes())
    out = tmp / "preview.mp4"
    sheet = Image.new("RGB", (540, 240 * math.ceil(len(spans) / 4)))
    with subprocess.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "720x1280",
            "-r",
            str(FPS),
            "-i",
            "-",
            "-i",
            str(wav),
            "-af",
            "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar",
            "48000",
            "-c:a",
            "aac",
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-preset",
            "veryfast",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(out),
        ],
        stdin=subprocess.PIPE,
    ) as proc:
        for n in range(math.ceil(len(audio) * FPS / 24000)):
            t = n / FPS
            i = max(j for j, (start, _) in enumerate(spans) if start <= t)
            start, duration = spans[i]
            phrase = next(p for a, p in reversed(cues) if a <= t)
            im = frame(
                plan["shots"][i],
                i,
                min(1, (t - start) / duration),
                t,
                phrase,
                plan.get("lab"),
            )
            if n == round((start + 0.75 * duration) * FPS):
                sheet.paste(im.resize((135, 240)), (135 * (i % 4), 240 * (i // 4)))
            proc.stdin.write(im.tobytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("Encoding failed")
    sheet.save(tmp / "shots.jpg", quality=92)
    (tmp / "captions.json").write_text(json.dumps(cues))
    from cyberquiz.series import inspect_video

    return inspect_video(out)


def main():
    import fcntl

    os.umask(0o077)
    plan = json.load(sys.stdin)
    validate(plan)
    folder = g.repo / "data" / "studio" / plan["episode"]
    folder.mkdir(parents=True, exist_ok=True)
    with (
        (folder / "lock").open("w") as lock,
        tempfile.TemporaryDirectory(dir=folder) as tmp,
    ):
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        paths = voice(plan, folder, sys.argv[1:] == ["--voice"])
        result = render(plan, paths, Path(tmp))
        (Path(tmp) / "plan.json").write_text(json.dumps(plan))
        for name in ("plan.json", "captions.json", "shots.jpg", "preview.mp4"):
            (Path(tmp) / name).replace(folder / name)
        print(json.dumps(result))


if __name__ == "__main__":
    main()
