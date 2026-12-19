# How First Mouth works

## What was given

The pilot on December 19, 2026 used GPT-6.3 Astra, medium reasoning effort and the OpenAI Codex provider in Pi AI 1.10.0. A written exercise sequence went from babbling to three vowel targets, a syllable, a word and a short question. We deliberately chose a phrase with repeated sounds. There was no example recording to imitate. The spelling and the model’s existing knowledge of speech are useful information.

Each request gave Astra the meanings, units and bounds of the controls, a neutral example showing the command format, and the current written goal. It could name a new combination of positions or reuse one it had already tried. The only initial position in its library was the simulator’s neutral posture. The first movement sequence was already informed by the model’s knowledge. No gradient updates took place.

## One turn

1. [The harness](../src/session.mjs) sends the controller the earlier goals, public observations, commands and listener guesses. Starting at take two, it attaches the preceding WAV as audio. It does not send future goals.
2. The controller returns a short observation, an aim and a series of motor targets as JSON. Each step gives travel time, hold time, a pose name, a target pitch and lung pressure. Times are in milliseconds. A label such as `m5` only works because Astra defined its numerical settings in a previous response.
3. [The renderer](../src/mouth.py) checks the commands, interpolates the controls every 220 samples and sends them to VocalTractLab. The engine interpolates the physical tube and glottis within each interval. A 30 ms pressure onset, 40 ms release and 60 ms at zero pressure bookend each take. The output is mono 44.1 kHz, signed 16-bit PCM. One constant gain per take sets a peak ceiling of 0.87 with at most 12× gain. The log preserves the peak and gain.
4. A separate call to the same model receives only the [listener prompt](../protocol/listener.txt), “Listen once. What do you hear?” and the WAV. The controller gets that report on its next turn. Neither model has access to a shell, the repository, a dictionary of pronunciations or a speech recognition service.

The vocal tract is a physical speech synthesizer. Its JD3 file contains anatomy, control bounds and some named shapes. The controller never sees that file. We use the anatomy and neutral parameters. We never call the named shape lookup, phoneme, text, segment or gestural score synthesis APIs. The model supplies the raw tract and glottis settings. Tongue root position follows VTL’s built-in anatomical constraint.

## A check against the first try

After the practice session, a fresh context received the same controls and one request for the whole sentence. That comparison was added after hearing the pilot. It was exploratory. See the [single attempt](../evidence/baseline/01.json). The final pilot clip is attempt 15 even though the machine listener’s guess at take 13 was closer to the target. A longer final lip closure and a recognizable rising question are observable changes. The supplied words, prior linguistic knowledge, feedback and chance could all contribute to the result.

For a stronger experiment, collect independent repeated runs with the same written targets. Compare full feedback, audio alone, listener text alone and neither, keeping the number of model calls and the history of actions matched. Randomize the clips for listeners who do not know the sentence. Collect their first transcripts before disclosing any targets. Report word recognition separately from perceived naturalness. The included [blind player](../src/listen.html) is for trying the comparison locally. It collects no data.

## Recorded evidence

Each directory includes a `session.json` with the controller and listener instructions, goals, provider, model and effort. A numbered JSON contains the controller’s user text, its public reply and parsed command, expanded new poses, any rejected commands, audio metadata, WAV SHA-256 and listener text. The previous numbered WAV is the audio attachment for that controller turn. The identically numbered WAV is the listener input. All 16 recorded responses passed the movement parser on the first attempt. During harness development, earlier format checks failed to send the controller instructions and produced no usable movements. A payload check now rejects a missing developer message. A neutral engine check and a test tone used for connectivity are outside the pilot.

Saved responses and hashes let someone check consistency and re-render the audio. They do not independently authenticate the hosted model. Model weights, private reasoning, transport headers, account data and credentials are excluded.

## Reproduction

The original environment was Apple silicon, macOS 26, Apple Clang 21, Python 3.12.9, Node 26.8.2 and FFmpeg 9.0.1. JS and Python dependencies are locked. The launcher checks out [VTL backend df30392](https://github.com/TUD-STKS/VocalTractLabBackend-dev/tree/df30392f18dc5e175b577c3ba734caaa65a3927f) and builds the C++ sources locally with CMake. This upstream revision emits compiler warnings, including warnings in XML exception code. The included run uses the pinned speaker file.

- `./mouth replay` checks WAV hashes, parses each saved reply and reconstructs the sequence of prior steps. It plays back the original samples by concatenating them into a WAV with silence between clips.
- `./mouth verify --exact` starts a fresh synthesis process for each take and compares WAV bytes. This matched all 15 recordings plus the separate baseline on a clean build on the original machine. Different math libraries or compilers can change floating-point samples. Without `--exact`, verify reports byte differences and fails above an RMS error of 0.01 of full scale. This diagnostic is not a perceptual equivalence test.
- `./mouth film` uses recorded PCM and calculates upper, lower, epiglottis and tongue contours with VTL. The face, eye, colors and enlarged fold inset are illustrations. Fold width reflects the simulated minimum aperture sampled at video rate. The pitches shown are control targets. A 30 fps view cannot show each vibration. The short film shows selected whole attempts with silence between them. It includes a separate cold start and repeats the last take for the reveal. The printed words include prompts and excerpts from the machine observations. The exact [edit](../src/film.py) and a timeline in `output/pilot/film/edit.json` identify the takes. Zero denotes the cold start.
- `./mouth run` calls a hosted model again. Model updates and sampling make new movements and timings variable. Use short names for runs. Resume only a run directory you trust. To change the exercises, edit [the plan](../protocol/plan.json) and use a new run name. The short edit is specific to the original evidence. For fresh runs use `./mouth film runs/NAME`.

## Authentication and data flow

[Pi AI](https://github.com/earendil-works/pi/tree/main/packages/ai) is the model transport. The project supplies its own experiment loop. [The adapter](../src/pi.mjs) reads an active ChatGPT OAuth access token in memory from `$CODEX_HOME/auth.json` or `~/.codex/auth.json` and uses only Pi’s bundled `openai-codex` route. It does not use a paid API key or write refreshed credentials. If the login has expired, renew it in Codex and rerun the same command. Keep credentials outside the checkout.

Pi’s pinned generic content type lacks audio. The provider’s payload hook adds the WAV as an `input_audio` data URL. If the service rejects the audio or model, the experiment stops. There is no fallback to another model. A compatible subscription, model availability and a valid file-based ChatGPT login are required for live runs.

The simulator and rendering run on the local computer. Inference sends the prompts, generated experiment history and recordings to the Codex service. No microphone is used. The test player runs offline. The runner does not publish anything.
