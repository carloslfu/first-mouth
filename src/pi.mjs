import { readFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { stream } from "@earendil-works/pi-ai/api/openai-codex-responses";
import { OPENAI_CODEX_MODELS } from "@earendil-works/pi-ai/providers/openai-codex.models";

export const model = OPENAI_CODEX_MODELS["gpt-6.3-astra"];
function subscription() {
  const path = join(
    process.env.CODEX_HOME || join(homedir(), ".codex"),
    "auth.json",
  );
  // Only forward the current ChatGPT OAuth access token to Pi's bundled Codex provider.
  // No account details, token refresh, workspace files, or API-key fallback.
  if (
    model.provider !== "openai-codex" ||
    model.baseUrl !== "https://chatgpt.com/backend-api"
  )
    throw Error("Unexpected provider for the subscription.");
  let auth;
  try {
    auth = JSON.parse(readFileSync(path, "utf8"));
  } catch {
    throw Error("No readable Codex file login. See README.md for setup.");
  }
  if (auth.auth_mode !== "chatgpt" || !auth.tokens?.access_token)
    throw Error("Sign in with ChatGPT using codex login.");
  return auth.tokens.access_token;
}
export async function call(systemPrompt, text, wavs = []) {
  const messages = [
    { role: "user", content: [{ type: "text", text }], timestamp: Date.now() },
  ];
  const result = await stream(
    model,
    {
      messages: [
        { role: "system", content: systemPrompt, timestamp: Date.now() },
        ...messages,
      ],
    },
    {
      apiKey: subscription(),
      transport: "sse",
      reasoningEffort: "medium",
      signal: AbortSignal.timeout(180000),
      onPayload(p) {
        if (p.input[0].role !== "developer" || p.input.at(-1).role !== "user")
          throw Error("Unexpected Pi payload");
        // Pi's text/image adapter doesn't yet represent Codex audio content.
        // Use its payload hook to attach the actual PCM WAV to this turn.
        for (const wav of wavs)
          p.input
            .at(-1)
            .content.push({
              type: "input_audio",
              audio_url: "data:audio/wav;base64," + wav.toString("base64"),
            });
        return p;
      },
    },
  ).result();
  if (result.stopReason !== "stop")
    throw Error((result.errorMessage || result.stopReason).slice(0, 220));
  return result.content
    .filter((x) => x.type === "text")
    .map((x) => x.text)
    .join("");
}
