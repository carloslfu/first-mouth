import json
import unittest
import tempfile
import shutil
import subprocess
from pathlib import Path

import numpy as np
from mouth import anatomy, motion, sample, render, RATE
from replay import load, read_audio


class MouthTests(unittest.TestCase):
    def setUp(self):
        self.rest = {"poses": {}, "steps": [[0, 120, "rest", 120, 8000]]}

    def test_only_anatomy(self):
        values = anatomy()
        self.assertEqual(len(values), 30)
        self.assertEqual(list(values)[19:21], ["F0", "PR"])
        self.assertRaises(
            KeyError, motion, dict(self.rest, steps=[[0, 100, "a", 110, 8000]]), []
        )

    def test_hardware_limits(self):
        for wrong in [{"JA": 1}, {"VO": 5}, {"LD": "word"}, {"F0": float("nan")}]:
            take = dict(self.rest, poses={"attempt": wrong})
            with self.assertRaises(ValueError):
                motion(take, [])
        for steps in [
            [[2, 300, "rest", 100, 5000]],
            [[0, 9999, "rest", 120, 8000]],
            [[0, 150, "rest", 120, 80000]],
            [[0, 40, "rest", 120, 7500], [0, 20, "rest", 90, 8000]],
            [],
        ]:
            with self.assertRaises(ValueError):
                motion(dict(self.rest, steps=steps), [])

    def test_bookmarks_and_interpolation(self):
        pose, _ = motion(dict(self.rest, poses={"one": {"JA": -4}}), [])
        history = [{"poses": pose}]
        take = {
            "poses": {"two": {"base": "one", "LD": 0}},
            "steps": [[0, 100, "one", 100, 6000], [80, 40, "two", 140, 8000]],
        }
        added, frames = motion(take, history)
        self.assertEqual(added["two"]["JA"], -4)
        times = [0, 30, 170, frames[-1][0]]
        a = sample(frames, times)
        np.testing.assert_allclose(a[:, 20], [0, 6000, 7000, 0])
        self.assertAlmostEqual(a[2][5], 0.475)
        self.assertEqual(a[2][19], 120)
        self.assertRaises(ValueError, motion, take, history + [{"poses": added}])

    def test_engine(self):
        _, frames = motion(self.rest, [])
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "out.wav"
            meta = render(frames, p)
            y = read_audio(p)
            self.assertEqual(meta["samples"], RATE // 4)
            self.assertEqual(len(y), meta["samples"])
            self.assertGreater(np.max(np.abs(y)), 500)
            self.assertLess(np.max(np.abs(y)), 32767)

    def test_evidence_chain(self):
        for run, plan in (("pilot", "plan"), ("baseline", "baseline")):
            folder = Path("evidence") / run
            logs = load(folder)
            conf = json.loads((folder / "session.json").read_text())
            self.assertEqual(
                conf["controller"], Path("protocol/controller.txt").read_text().strip()
            )
            self.assertEqual(
                conf["ear"], Path("protocol/listener.txt").read_text().strip()
            )
            self.assertEqual(
                conf["plan"], json.loads(Path("protocol", plan + ".json").read_text())
            )
            self.assertEqual(len(logs), 15 if run == "pilot" else 1)
            self.assertTrue(all(r["listener"] and not r["rejected"] for r in logs))

    def test_detect_tampering(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "pilot"
            shutil.copytree("evidence/baseline", p)
            wav = p / "01.wav"
            wav.write_bytes(wav.read_bytes() + b"!")
            self.assertRaises(ValueError, load, p)

    def test_subscription_route_without_network(self):
        script = """import {model} from './src/pi.mjs';
        if(model.provider!=='openai-codex' || model.id!=='gpt-6.3-astra' ||
          model.baseUrl!=='https://chatgpt.com/backend-api') process.exit(1);"""
        subprocess.run(["node", "--input-type=module", "-e", script], check=True)


if __name__ == "__main__":
    unittest.main()
