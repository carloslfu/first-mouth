"""Numeric articulator trajectories in, PCM and sagittal outlines out."""

import ctypes as c
import json
import math
from pathlib import Path
import sys
import wave
import xml.etree.ElementTree as ET

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SPEAKER = ROOT / ".local/vtl/resources/JD3.speaker"
LIBRARY = (
    ROOT
    / ".local/build"
    / ("libmouth.dylib" if sys.platform == "darwin" else "libmouth.so")
)
RATE = 44100
FPS = 30


def anatomy():
    tree = ET.parse(SPEAKER)
    rows = tree.findall("./vocal_tract_model/anatomy/param")
    rows += tree.findall(
        "./glottis_models/glottis_model[@selected='1']/control_params/param"
    )
    assert len(rows) == 30
    return {
        p.get("name"): [float(p.get(k)) for k in ("min", "max", "neutral")]
        for p in rows
    }


def motion(take, previous):
    """Names are just experimenter-defined bookmarks for numeric states."""
    bounds = anatomy()
    neutral = {k: v[2] for k, v in bounds.items()}
    bank = {"rest": neutral}
    for old in previous:
        bank.update(old["poses"])
    added = {}
    if not isinstance(take, dict) or not isinstance(take.get("poses"), dict):
        raise ValueError("Need a poses object")
    if len(take["poses"]) > 64:
        raise ValueError("At most 64 new poses")
    for key, patch in take["poses"].items():
        if not key or key in bank or not isinstance(patch, dict):
            raise ValueError(f"Use a new name for {key} and supply an object")
        pose = dict(bank[patch.get("base", "rest")])
        for k, v in patch.items():
            if k == "base":
                continue
            lo, hi, _ = bounds[k]
            if type(v) not in (float, int) or not lo <= v <= hi:
                raise ValueError(f"{k} outside [{lo},{hi}]")
            pose[k] = v
        bank[key] = added[key] = pose
    steps = take["steps"]
    if not 1 <= len(steps) <= 64:
        raise ValueError("Need 1 to 64 steps")
    t = 0
    frames = []
    for i, step in enumerate(steps):
        move, hold, key, pitch, pressure = step
        if type(pitch) not in (float, int) or type(pressure) not in (float, int):
            raise ValueError("Numeric pitch and pressure required")
        if (
            type(move) is not int
            or type(hold) is not int
            or move < 0
            or hold < 0
            or (i == 0 and move != 0)
            or (i and move < 5)
        ):
            raise ValueError(
                "First move must be 0. Later moves must take at least 5 ms. Use integer ms."
            )
        if not (55 <= pitch <= 350 and 0 <= pressure <= 15000):
            raise ValueError("F0 must be 55..350, PR 0..15000")
        v = dict(bank[key], F0=pitch, PR=pressure)
        vector = [v[k] for k in bounds]
        if not frames:
            start = vector.copy()
            start[20] = 0
            frames.append((0, start))
            move = 30
        t += move
        frames.append((t, vector))
        if hold:
            t += hold
            frames.append((t, vector))
    if t > 4100:
        raise ValueError("Keep the take under 4 seconds")
    end = frames[-1][1].copy()
    end[20] = 0
    frames.extend([(t + 40, end), (t + 100, end)])
    return added, frames


def sample(frames, ms):
    keys = np.array([t for t, _ in frames])
    vs = np.array([v for _, v in frames], dtype=np.float64)
    return np.stack([np.interp(ms, keys, col) for col in vs.T], axis=-1)


def ptr(v):
    return v.ctypes.data_as(c.POINTER(c.c_double))


def check(code):
    if code:
        raise RuntimeError(f"VocalTractLab error {code}")


def start():
    lib = c.CDLL(str(LIBRARY))
    check(lib.vtlInitialize(bytes(SPEAKER)))
    settings = [c.c_int() for _ in range(5)]
    check(lib.vtlGetConstants(*(c.byref(x) for x in settings), c.byref(c.c_double())))
    if settings[0].value != RATE or [x.value for x in settings[2:4]] != [19, 11]:
        raise RuntimeError("Unexpected VTL build")
    return lib


def outlines(lib, pose):
    data = np.zeros(8192)
    sizes = (c.c_int * 4)()
    check(lib.vtlGetOutlines(ptr(pose), ptr(data), sizes))
    parts = np.split(data[: sum(sizes) * 2].reshape(-1, 2), np.cumsum(sizes)[:-1])
    return [np.round(p, 4).tolist() for p in parts]


def synthesize(lib, frames):
    n = round(frames[-1][0] * RATE / 1000)
    instants = np.append(np.arange(0, n, 220), n)
    y = np.zeros(n, dtype=np.float64)
    check(lib.vtlSynthesisReset())
    last = 0
    for j, v in zip(instants, sample(frames, instants * 1000 / RATE)):
        check(
            lib.vtlSynthesisAddTract(int(j - last), ptr(y[last:]), ptr(v), ptr(v[19:]))
        )
        last = j
    if not np.isfinite(y).all():
        raise ValueError("Unstable sample, reduce excursions")
    peak = float(np.max(np.abs(y)))
    gain = min(12.0, 0.87 / max(peak, 1e-12))
    return np.rint(y * gain * 32767).astype("<i2"), peak, gain


def render(frames, file, geometry=False):
    lib = start()
    try:
        if geometry:
            poses = sample(
                frames, np.arange(math.ceil(frames[-1][0] * FPS / 1000)) * 1000 / FPS
            )
            return [outlines(lib, v) for v in poses]
        y, peak, gain = synthesize(lib, frames)
        with wave.open(str(file), "wb") as out:
            out.setparams((1, 2, RATE, 0, "NONE", "NONE"))
            out.writeframes(y.tobytes())
        return dict(samples=len(y), rate=RATE, peak=peak, gain=gain)
    finally:
        check(lib.vtlClose())


if __name__ == "__main__":
    job = json.load(sys.stdin)
    try:
        added, frames = motion(job["take"], job["previous"])
        print(json.dumps(dict(poses=added, **render(frames, sys.argv[1]))))
    except (ValueError, KeyError, TypeError, OverflowError) as err:
        print(json.dumps({"invalid": str(err)}))
