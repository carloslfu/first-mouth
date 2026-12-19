# First Mouth

I gave GPT-6.3 Astra a simulated mouth and asked it to say something. It could move its lips, tongue and jaw, change its pitch and push air through its throat. After each attempt, it got to hear the result.

**[Try the blind listening test](https://github.com/carloslfu/first-mouth/releases/download/v0.1.0/listen.html)** · [Watch the 47-second experiment](https://github.com/carloslfu/first-mouth/releases/download/v0.1.0/first-mouth.mp4) · [See all 15 takes](https://github.com/carloslfu/first-mouth/releases/download/v0.1.0/all-takes.mp4)

Download the HTML file and open it in a browser before watching. Both clips are inside the file. The order is random, and your guesses stay on your device.

[![Illustrated side view of the simulated vocal tract, with a red tongue, the vocal folds and the commanded pitch and pressure](docs/mouth.png)](https://github.com/carloslfu/first-mouth/releases/tag/v0.1.0)

## What happened

When I asked for three vowels, a separate GPT listener heard “puh-gee-kup.” By take four it heard “Ma, ma.” On the next two takes, Astra kept the lip closure and changed the timing and pitch. You can [inspect the actual commands](evidence/pilot/06.json) or [hear the result](evidence/pilot/06.wav).

I chose the words and the order of the exercises. Astra chose the movements. It already knew about speech and phonetics. The question was whether it could use that knowledge to operate an unfamiliar instrument through trial and feedback.

<details>
<summary>Reveal the sentence and compare the two attempts</summary>

The target was **“Mama, am I a meme?”** I chose a short line with repeated lip closures that could build on the first syllable.

| Run | Audio | What a separate GPT-6.3 Astra call reported |
| --- | --- | --- |
| One try, no practice | [Cold start](evidence/baseline/01.wav) | “Mm, muh, am I gonna… mm.” |
| First complete sentence | [Take 13](evidence/pilot/13.wav) | “Ma ma, am I a meem?” |
| Last complete sentence | [Take 15](evidence/pilot/15.wav) | “Ma ma, am I a mmm…” |

The last word was inconsistent. The listener received only a WAV and a neutral request. It was the same model in a fresh context. These are machine impressions, and the project makes no claim about human recognition rates. One practice run and one fresh attempt cannot establish how much listening helped. The practice run also had prior instructions, remembered movements and text feedback.

</details>

## Try it locally

The original run used macOS on Apple silicon. Install Git, Node.js 22.19 or later with npm, [uv](https://docs.astral.sh/uv/), a C++17 compiler and FFmpeg with libx264 and AAC. On a Mac, the Xcode Command Line Tools provide Git and the compiler. If you use Homebrew, the remaining tools are available with `brew install node uv ffmpeg`.

```sh
git clone https://github.com/carloslfu/first-mouth.git
cd first-mouth
./mouth replay
```

The first command inside the project installs locked packages, gets Python 3.12 and builds the pinned VocalTractLab backend. It needs network access once. Replay verifies the saved commands and WAV hashes, then writes `output/pilot/journey.wav`. All commands except `run` work without a model login after setup.

| Command | Result |
| --- | --- |
| `./mouth compare` | Build the portable blind A/B test at `output/listen.html`. |
| `./mouth listen` | Shuffle all 15 takes and write anonymous clips under `output/pilot/`. Use `./mouth review` to see the key before reshuffling. |
| `./mouth verify --exact` | Recompute every WAV from the numeric commands and require identical bytes. |
| `./mouth verify evidence/baseline --exact` | Check the separate cold start. |
| `./mouth film` | Render the short cut at `output/pilot/film/first-mouth.mp4`. |
| `./mouth film --all` | Render every pilot take at `output/pilot/full/first-mouth.mp4`. |
| `./mouth test` | Run the offline tests. |

## Run a fresh experiment

Use a Codex subscription with access to GPT-6.3 Astra and audio input. Sign in to Codex with ChatGPT using `codex login` if needed. The adapter uses a current file-based Codex login. It does not support a keychain-only login or a metered API key. See [authentication and data flow](docs/method.md#authentication-and-data-flow).

```sh
./mouth run my-first-run
```

That one command runs setup if needed, then 15 attempts and 15 separate listening calls. Usage counts toward your subscription. To resume after an interruption, use the same name. For a new trial use a new name. Output stays in `runs/`, which Git ignores.

```sh
./mouth replay runs/my-first-run
./mouth film runs/my-first-run
./mouth run cold --baseline
```

A fresh run will vary. The public recordings preserve exactly what happened here. Fresh films use the new run’s own observations and never reuse the pilot’s quotes.

## Inspect or change the experiment

- [Method, limitations and reproduction notes](docs/method.md)
- [Exercise sequence](protocol/plan.json), [controller instructions](protocol/controller.txt) and [listener instructions](protocol/listener.txt)
- [All audio, commands and listener outputs](evidence/pilot/) and [one-shot comparison](evidence/baseline/)
- [Pi adapter](src/pi.mjs), [experiment loop](src/session.mjs), [vocal tract](src/mouth.py) and [film edit](src/film.py)

The code and experiment materials in this repository are available under [GPL-3.0](LICENSE). The build uses [VocalTractLab](https://github.com/TUD-STKS/VocalTractLabBackend-dev/tree/df30392f18dc5e175b577c3ba734caaa65a3927f) and [Pi](https://github.com/earendil-works/pi). Space Grotesk and IBM Plex Mono are distributed under the SIL Open Font License. GPT-6.3 Astra is a hosted model and is outside this repository.
