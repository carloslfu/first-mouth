"""Offline integrity check, numerical rerun, and answer-free listening."""

import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import subprocess
import sys
import wave

import numpy as np

from mouth import RATE, ROOT, motion


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read_audio(p):
    with wave.open(str(p)) as f:
        if (f.getnchannels(), f.getframerate(), f.getsampwidth()) != (1, RATE, 2):
            raise ValueError("Expected mono 44100 Hz PCM16")
        return np.frombuffer(f.readframes(f.getnframes()), "<i2")


def wav(p, values):
    with wave.open(str(p), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "NONE"))
        out.writeframes(np.asarray(values, "<i2").tobytes())


def load(folder, partial=False):
    config = json.loads((folder / "session.json").read_text())
    logs = []
    for n, goal in enumerate(config["plan"], 1):
        ident = f"{n:02}"
        meta = folder / f"{ident}.json"
        if partial and not meta.exists():
            break
        log = json.loads(meta.read_text())
        audio = folder / f"{ident}.wav"
        if (
            log["id"] != ident
            or log["goal"] != goal
            or digest(audio) != log["sha256"]
            or len(read_audio(audio)) != log["samples"]
        ):
            raise ValueError(f"Take {ident} mismatches session or audio")
        raw = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", log["answer"])
        if json.loads(raw) != log["take"]:
            raise ValueError(f"Take {ident} differs from response")
        state = json.loads(log["request"].split("\n")[0])
        previous = [{k: r[k] for k in ("goal", "take", "listener")} for r in logs]
        if state != dict(takeNumber=n, previous=previous, goal=goal):
            raise ValueError(f"Take {ident} has incorrect history")
        added, _ = motion(log["take"], logs)
        if added != log["poses"]:
            raise ValueError(f"Take {ident} has modified poses")
        logs.append(log)
    return logs


def rerun(folder, logs, out, exact):
    """One process per clip, matching the live engine's RNG initialization."""
    for n, log in enumerate(logs):
        file = log["id"] + ".wav"
        job = {
            "take": log["take"],
            "previous": [{"poses": r["poses"]} for r in logs[:n]],
        }
        subprocess.run(
            [sys.executable, ROOT / "src/mouth.py", out / file],
            check=True,
            input=json.dumps(job),
            capture_output=True,
            text=True,
        )
        same = digest(out / file) == log["sha256"]
        if not same:
            a = read_audio(folder / file).astype(float)
            b = read_audio(out / file).astype(float)
            rms = np.sqrt(np.mean((a - b) ** 2)) / 32768
            print(f"{file} differs. RMS delta {rms:.7f} of full scale.")
            if exact or rms > 0.01:
                raise ValueError(
                    "Re-synthesis diverged. Use replay to hear the original."
                )
        else:
            print(file, "byte-identical")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["verify", "replay", "listen", "review"])
    p.add_argument("folder", nargs="?", type=Path, default=Path("evidence/pilot"))
    p.add_argument("--exact", action="store_true")
    p.add_argument(
        "--partial", action="store_true", help="Allow a run still in progress"
    )
    args = p.parse_args()
    logs = load(args.folder, args.partial)
    if not logs:
        raise SystemExit("No recorded takes.")
    out = Path("output") / args.folder.name
    out.mkdir(parents=True, exist_ok=True)
    if args.mode == "verify":
        rerun(args.folder, logs, out, args.exact)
        return
    if args.mode == "review":
        answers = json.loads((out / "key.json").read_text())
        for j in answers:
            print(j, "→", logs[answers[j] - 1]["goal"])
        return
    blind = args.mode == "listen"
    order = list(range(1, len(logs) + 1))
    if blind:
        random.SystemRandom().shuffle(order)
    parts = []
    key = {}
    for j, n in enumerate(order, 1):
        y = read_audio(args.folder / f"{n:02}.wav")
        parts += [y, np.zeros(int(RATE * (1.8 if blind else 0.6)), dtype="<i2")]
        if blind:
            key[f"clip-{j:02}"] = n
            wav(out / f"clip-{j:02}.wav", y)
    if blind:
        (out / "key.json").write_text(json.dumps(key))
    file = out / ("blind.wav" if blind else "journey.wav")
    wav(file, np.concatenate(parts))
    print(file, "·", len(logs), "clips")
    if blind:
        print(
            "Write down what you hear before running ./mouth review. A new listen reshuffles the key."
        )


if __name__ == "__main__":
    main()
