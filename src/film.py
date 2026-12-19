"""Render the pilot, or any recorded session, without an inference call."""

import argparse
import ctypes as c
import json
import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from mouth import FPS, RATE, check, motion, outlines, ptr, sample, start
from portrait import W, H, label, font, portrait, BLUE, INK, PAPER
from replay import load, read_audio, wav

# Each edit uses one complete take. Lead and tail lengths are in seconds.
# No unrelated sound track, splices inside utterances or speed changes.
CUT = [
    (
        1,
        0.20,
        1.85,
        "I gave GPT a mouth.",
        "It sent numbers. VocalTractLab made this sound.",
        "THE SETUP",
        "Astra controlled the jaw, lips, tongue and vocal folds. No speech presets.",
    ),
    (
        2,
        0.72,
        1.58,
        "I asked for vowels.",
        "The goal was “ah, ee, oo.”",
        "A SEPARATE GPT LISTENER HEARD",
        "“puh-gee-kup.”",
    ),
    (
        3,
        0.58,
        1.9,
        "One breath this time.",
        "Astra heard its last take and tried again.",
        "ASTRA AFTER LISTENING",
        "“A clear rising I, then the sound pinched off into a muffled gulp.”",
    ),
    (
        4,
        0.65,
        1.12,
        "Then it tried “ma.”",
        "It closed its lips to hum, then opened wide.",
        "THE LISTENER HEARD",
        "“Ma, ma.”",
    ),
    (
        5,
        0.52,
        1.74,
        "Its first word?",
        "I asked for “Mama?”",
        "ASTRA AFTER LISTENING",
        "“A little separated and squeaky.”",
    ),
    (
        6,
        0.44,
        1.66,
        "A little less squeak.",
        "Same word. Different timing.",
        "WHAT CHANGED",
        "Astra reused the same lip closure and lowered the peak pitch by 25 Hz.",
    ),
    (
        7,
        0.58,
        1.24,
        "Now try “I am.”",
        "Two vowels ran into each other.",
        "THE LISTENER HEARD",
        "“I gam.”",
    ),
    (
        8,
        0.53,
        0.86,
        "Other way around.",
        "The goal was “Am I?”",
        "THE LISTENER HEARD",
        "“eh, my.”",
    ),
    (
        11,
        0.57,
        1.59,
        "Time for a question.",
        "Can you catch the last word?",
        "ASTRA AFTER LISTENING",
        "“The last vowel rises sharply and the final m almost disappears.”",
    ),
    (
        12,
        0.47,
        0.89,
        "Hold that hum.",
        "Listen to the ending.",
        "WHAT CHANGED",
        "It kept its lips closed longer for the final m.",
    ),
    (
        0,
        0.80,
        1.05,
        "What if we skip practice?",
        "I asked a fresh Astra to say the whole sentence.",
        "THE LISTENER HEARD",
        "“Mm, muh, am I gonna… mm.”",
    ),
    (
        15,
        0.85,
        1.0,
        "What do you hear?",
        "Now listen to the version after practice.",
        "FINAL ATTEMPT",
        "I gave it the words. Astra worked out the movements.",
    ),
    (
        15,
        0.36,
        1.50,
        "“Mama, am I a meme?”",
        "That was the goal. Here’s the same take again.",
        "FIRST MOUTH     /     CODE AND ALL 15 TAKES",
        "github.com/carloslfu/first-mouth",
    ),
]
SAMPLES = RATE // FPS
assert SAMPLES * FPS == RATE


def simulate(folder, logs, n):
    # Read the simulator's glottal aperture at the end of each audio step.
    # A separate pass avoids touching the recorded waveform.
    _, frames = motion(logs[n - 1]["take"], logs[: n - 1])
    audio = read_audio(folder / f"{n:02}.wav")
    instants = np.append(np.arange(0, len(audio), 220), len(audio))
    poses = sample(frames, instants * 1000 / RATE)
    lib = start()
    apertures = []
    try:
        check(lib.vtlSynthesisReset())
        last = 0
        temp = np.zeros(220)
        derived, length, area = np.zeros(16), np.zeros(2), np.zeros(2)
        for at, v in zip(instants, poses):
            check(
                lib.vtlSynthesisAddTract(int(at - last), ptr(temp), ptr(v), ptr(v[19:]))
            )
            check(
                lib.vtlGlottisCalcGeometry(
                    ptr(v[19:]),
                    ptr(derived),
                    c.byref(c.c_int()),
                    ptr(length),
                    ptr(area),
                )
            )
            apertures.append(area.min())
            last = at
        times = np.arange(0, len(audio), SAMPLES)
        views = []
        for j, v in zip(times, sample(frames, times * 1000 / RATE)):
            loc = np.argmin(abs(instants - j))
            views.append((outlines(lib, v), v, apertures[loc]))
    finally:
        check(lib.vtlClose())
    return views, audio


def waveform(draw, audio, fraction):
    # Peak envelope with a light square-root display scale for quiet consonants.
    step = 6
    vals = np.abs(audio.astype(float))
    peaks = np.array([np.max(col) for col in np.array_split(vals, 160)])
    for j, amp in enumerate(peaks):
        x = 63 + j * step
        height = max(2, int(54 * np.sqrt(amp / max(1, peaks.max()))))
        draw.line(
            [(x, 1056 - height), (x, 1056 + height)],
            BLUE if j / 160 < fraction else "#BEBACC",
            4,
        )
    x = 60 + round(960 * fraction)
    draw.line([(x, 995), (x, 1117)], INK, 3)
    draw.polygon([(x - 8, 991), (x + 8, 991), (x, 1003)], INK)


def wrap(text, width, nlines):
    for sz in range(52, 22, -1):
        face = font(sz)
        rows = [""]
        for word in text.split():
            if face.getlength(rows[-1] + " " + word) > width:
                rows.append(word)
            else:
                rows[-1] = (rows[-1] + " " + word).strip()
        if len(rows) <= nlines:
            break
    return rows, sz


def make_frame(card, total, views, audio, j, blink=0):
    n, lead, tail, title, caption, source, body = card
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    label(d, 58, 57, "GPT-6.3 ASTRA", 27, BLUE, mono=True)
    label(
        d,
        1022,
        57,
        f"TAKE  {n:02} / {total:02}" if n else "NO PRACTICE",
        27,
        INK,
        mono=True,
        anchor="rm",
    )
    label(d, 54, 144, title, 89, INK, maxwidth=969)
    label(d, 58, 228, caption, 39, INK, bold=False)
    im.paste(portrait(*views[min(len(views) - 1, max(0, j))], blink), (0, 272))
    waveform(d, audio, min(1, max(0, (j + 0.5) / len(views))))
    label(d, 58, 1165, source, 25, BLUE, mono=True)
    lines, size = wrap(body, 961, 2)
    for k, row in enumerate(lines):
        label(d, 56, (1223 if len(lines) > 1 else 1241) + k * (size + 6), row, size)
    return im


def film(folder, out, cut, logs, preview=False):
    out.mkdir(exist_ok=True, parents=True)
    raw = out / "soundtrack.wav"
    edits = []
    audio = []
    total = 0

    def source(number):
        if number:
            return folder, logs, number
        base = folder.parent / "baseline"
        return base, load(base), 1

    for card in cut:
        n, lead, tail = card[:3]
        branch, _, take_number = source(n)
        y = read_audio(branch / f"{take_number:02}.wav")
        begin = round(lead * FPS)
        count = begin + math.ceil(len(y) / SAMPLES) + round(tail * FPS)
        edits.append(dict(take=n, frame=total, audio_frame=total + begin, frames=count))
        audio.append(np.pad(y, (begin * SAMPLES, (count - begin) * SAMPLES - len(y))))
        total += count
    wav(raw, np.concatenate(audio))
    (out / "edit.json").write_text(json.dumps(edits, indent=2) + "\n")
    if not preview:
        enc = subprocess.Popen(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-f",
                "rawvideo",
                "-pixel_format",
                "rgb24",
                "-video_size",
                f"{W}x{H}",
                "-framerate",
                str(FPS),
                "-i",
                "pipe:0",
                "-i",
                str(raw),
                "-c:v",
                "libx264",
                "-threads",
                "6",
                "-preset",
                "fast",
                "-crf",
                "16",
                "-pix_fmt",
                "yuv420p",
                "-vf",
                "scale=out_color_matrix=bt709",
                "-colorspace",
                "bt709",
                "-color_primaries",
                "bt709",
                "-color_trc",
                "bt709",
                "-c:a",
                "aac",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                str(out / "first-mouth.mp4"),
            ],
            stdin=subprocess.PIPE,
        )
    bank = {}
    for idx, (card, edit) in enumerate(zip(cut, edits)):
        n = card[0]
        if n not in bank:
            bank[n] = simulate(*source(n))
        views, y = bank[n]
        print(f"Scene {idx + 1}  /  take {n}", flush=True)
        snap = round(len(views) * 0.36)
        make_frame(card, len(logs), views, y, snap).save(
            out / f"scene-{idx + 1:02}.png"
        )
        if preview:
            continue
        start_at = edit["audio_frame"] - edit["frame"]
        previous = None
        for i in range(edit["frames"]):
            j = i - start_at
            blink = (
                max(0, 1 - abs(j - len(views) - 6) / 3)
                if idx in (0, 1, 4, 6, 9, 11, 12)
                else 0
            )
            key = (min(len(views), max(-1, j)), blink)
            if previous != key:
                buf = make_frame(card, len(logs), views, y, j, blink).tobytes()
                previous = key
            enc.stdin.write(buf)
    if not preview:
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError("ffmpeg failed")
        print(f"{out}/first-mouth.mp4   {total / FPS:.2f} s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", nargs="?", type=Path, default=Path("evidence/pilot"))
    parser.add_argument("--preview", action="store_true")
    parser.add_argument(
        "--all",
        action="store_true",
        help="Use each take's actual observation, with no editorial copy",
    )
    opt = parser.parse_args()
    logs = load(opt.folder)
    generic = opt.all or opt.folder.resolve() != Path("evidence/pilot").resolve()
    cards = (
        [
            (
                i,
                0.7,
                1.7,
                "Learning to speak",
                log["take"]["aim"],
                "A SEPARATE GPT LISTENER HEARD",
                log["listener"],
            )
            for i, log in enumerate(logs, 1)
        ]
        if generic
        else CUT
    )
    film(
        opt.folder,
        Path("output") / opt.folder.name / ("full" if generic else "film"),
        cards,
        logs,
        opt.preview,
    )
