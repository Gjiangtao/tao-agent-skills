#!/usr/bin/env node
import { execFileSync } from "node:child_process";
import { mkdirSync, renameSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";

const [text, outputPath, requestedVoice = ""] = process.argv.slice(2);

try {
  await main();
} catch (error) {
  console.error(error instanceof Error ? error.message : String(error));
  process.exit(1);
}

async function main() {
  if (!text?.trim()) throw new Error("Mimo provider received empty text.");
  if (!outputPath) throw new Error("Mimo provider requires an output path.");

  const apiKey = process.env.MIMO_API_KEY;
  if (!apiKey) throw new Error("MIMO_API_KEY is required.");

  const endpoint =
    process.env.MIMO_API_BASE_URL ||
    "https://api.xiaomimimo.com/v1/chat/completions";
  const model = process.env.MIMO_TTS_MODEL || "mimo-v2.5-tts";
  const voice = requestedVoice || process.env.MIMO_TTS_VOICE || "白桦";
  const style =
    process.env.MIMO_TTS_STYLE ||
    "中文视频口播旁白。声音沉稳、清晰、有亲和力，语速适中，停顿自然；像在给观众讲清一个真实观察，不要播音腔。";

  const response = await fetch(endpoint, {
    method: "POST",
    headers: {
      "api-key": apiKey,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      model,
      messages: [
        { role: "user", content: style },
        { role: "assistant", content: text },
      ],
      audio: { format: "wav", voice },
    }),
  });

  const bodyText = await response.text();
  let body;
  try {
    body = JSON.parse(bodyText);
  } catch {
    body = null;
  }

  if (!response.ok) {
    throw new Error(`Mimo API ${response.status}: ${bodyText.slice(0, 500)}`);
  }

  const audio = body?.choices?.[0]?.message?.audio?.data;
  if (!audio) {
    throw new Error(
      `Mimo response did not include choices[0].message.audio.data: ${bodyText.slice(0, 500)}`,
    );
  }

  mkdirSync(path.dirname(outputPath), { recursive: true });
  const suffix = `.mimo-${process.pid}-${Date.now()}`;
  const wavPath = `${outputPath}${suffix}.wav`;
  const mp3Path = `${outputPath}${suffix}.mp3`;

  try {
    writeFileSync(wavPath, Buffer.from(audio, "base64"));
    execFileSync("ffmpeg", [
      "-y",
      "-loglevel",
      "error",
      "-i",
      wavPath,
      "-codec:a",
      "libmp3lame",
      "-b:a",
      "192k",
      mp3Path,
    ]);
    renameSync(mp3Path, outputPath);
  } finally {
    rmSync(wavPath, { force: true });
    rmSync(mp3Path, { force: true });
  }
}
