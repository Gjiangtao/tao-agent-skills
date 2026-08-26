#!/usr/bin/env bash
set -euo pipefail

skill_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
templates="$skill_dir/templates/scripts"
runner="$templates/synthesize-audio.sh"
provider_dir="$templates/tts-providers"

[[ -f "$provider_dir/mimo.sh" ]] || { echo "FAIL: missing mimo.sh" >&2; exit 1; }
[[ -f "$provider_dir/mimo.mjs" ]] || { echo "FAIL: missing mimo.mjs" >&2; exit 1; }
grep -Fq 'PRESENTATION_TTS:-mimo' "$runner" || {
  echo "FAIL: Mimo is not the downstream default provider" >&2
  exit 1
}
node --check "$provider_dir/mimo.mjs"

fixture_dir="$(mktemp -d)"
[[ -n "${fixture_dir:?}" && -d "$fixture_dir" ]] || exit 1
cleanup() {
  [[ -n "${fixture_dir:-}" && -d "$fixture_dir" ]] || return 0
  rm -rf -- "$fixture_dir"
}
trap cleanup EXIT

mkdir -p "$fixture_dir/scripts/tts-providers" "$fixture_dir/public/audio"
cp "$runner" "$fixture_dir/scripts/synthesize-audio.sh"
cp "$provider_dir/mimo.sh" "$provider_dir/mimo.mjs" "$fixture_dir/scripts/tts-providers/"
printf '%s\n' '[{"chapter":"demo","step":1,"text":"测试旁白"}]' > "$fixture_dir/audio-segments.json"

output="$(cd "$fixture_dir" && bash scripts/synthesize-audio.sh --dry-run --limit=1)"
grep -Fq 'dry-run complete (provider=mimo)' <<<"$output" || {
  echo "FAIL: Mimo dry-run did not complete" >&2
  exit 1
}

if find "$fixture_dir/public/audio" -type f -print -quit | grep -q .; then
  echo "FAIL: dry-run wrote an audio file" >&2
  exit 1
fi

printf 'PASS: Mimo provider contract\n'
