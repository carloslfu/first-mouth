import {
  readFileSync,
  writeFileSync,
  mkdirSync,
  existsSync,
  renameSync,
} from "node:fs";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { call, model } from "./pi.mjs";

const read = (file) => readFileSync(file, "utf8").trim();
const baseline = process.argv[3] === "--baseline";
if (process.argv[3] && !baseline) throw Error("Unknown flag");
const plan = JSON.parse(
  read(baseline ? "protocol/baseline.json" : "protocol/plan.json"),
);
const controller = read("protocol/controller.txt"),
  ear = read("protocol/listener.txt");
const listen = "Listen once. What do you hear?";
const hash = (data) => createHash("sha256").update(data).digest("hex");
const tag = (i) => String(i).padStart(2, "0");
const name = process.argv[2] || new Date().toISOString().replaceAll(":", "-");
if (!/^[a-zA-Z0-9][a-zA-Z0-9._-]*$/.test(name))
  throw Error("Use a simple run name");
const dir = "runs/" + name;
mkdirSync(dir, { recursive: true });
const session = {
  model: model.id,
  provider: model.provider,
  plan,
  controller,
  ear,
  listen,
  effort: "medium",
};
const write = (file, object) => {
  writeFileSync(file + ".tmp", JSON.stringify(object, null, 2) + "\n");
  renameSync(file + ".tmp", file);
};
const manifest = dir + "/session.json";
if (
  existsSync(manifest) &&
  JSON.stringify(JSON.parse(read(manifest))) !== JSON.stringify(session)
)
  throw Error("Protocol changed. Start a new run.");
write(manifest, session);
const history = [];
for (const [idx, goal] of plan.entries()) {
  const id = tag(idx + 1),
    file = dir + "/" + id,
    wav = file + ".wav";
  const last = history.length
    ? [readFileSync(dir + "/" + tag(idx) + ".wav")]
    : [];
  let log;
  if (existsSync(file + ".json")) {
    log = JSON.parse(read(file + ".json"));
    if (hash(readFileSync(wav)) !== log.sha256) throw Error("WAV mismatch");
  } else {
    const memory = history.map(({ goal, take, listener }) => ({
      goal,
      take,
      listener,
    }));
    const prompt = JSON.stringify({
      takeNumber: idx + 1,
      previous: memory,
      goal,
    });
    console.log(id, goal);
    const rejected = [];
    for (let attempt = 0; attempt < 3; attempt++) {
      const request =
        prompt +
        (attempt
          ? "\nFix rejected JSON: " + JSON.stringify(rejected.at(-1))
          : "");
      const answer = await call(controller, request, last);
      let take;
      try {
        take = JSON.parse(
          answer.replace(/^\s*```(?:json)?\s*|\s*```\s*$/g, ""),
        );
      } catch {
        rejected.push({ answer, error: "Return valid JSON." });
        continue;
      }
      if (
        !take ||
        typeof take.aim !== "string" ||
        typeof take.heard !== "string"
      ) {
        rejected.push({ answer, error: "Include aim and heard as strings." });
        continue;
      }
      const r = spawnSync(".venv/bin/python", ["src/mouth.py", wav], {
        input: JSON.stringify({
          take,
          previous: history.map((h) => ({ poses: h.poses })),
        }),
        encoding: "utf8",
      });
      if (r.status !== 0) throw Error(r.stderr || r.signal);
      const audio = JSON.parse(r.stdout);
      if (audio.invalid) {
        rejected.push({ answer, error: audio.invalid });
        continue;
      }
      log = {
        id,
        goal,
        request,
        answer,
        rejected,
        take,
        ...audio,
        sha256: hash(readFileSync(wav)),
      };
      write(file + ".json", log);
      break;
    }
    if (!log)
      throw Error(
        "Too many invalid commands: " +
          JSON.stringify(rejected.map((r) => r.error)),
      );
  }
  if (!log.listener) {
    log.listener = await call(ear, listen, [readFileSync(wav)]);
    write(file + ".json", log);
  }
  console.log(log.take.heard, "->", log.take.aim, "|", log.listener);
  history.push(log);
}
