# ────────────────────────────────────────────────────────────────────
# Xiaomi Mimo TTS provider — local default.
#
# Env:     MIMO_API_KEY=...                 required
#          MIMO_API_BASE_URL=...            optional
#          MIMO_TTS_MODEL=mimo-v2.5-tts     optional
#          MIMO_TTS_STYLE=...               optional
# Voice:   pass a Mimo voice name; default is 白桦
# Output:  Mimo returns wav; mimo.mjs converts it to mp3 with ffmpeg.
# ───────────────────────────────────────────────────────────────────

tts_check() {
  command -v node >/dev/null || {
    echo "✗ node is required by the Mimo provider." >&2
    return 1
  }
  command -v ffmpeg >/dev/null || {
    echo "✗ ffmpeg is required to convert Mimo wav output to mp3." >&2
    return 1
  }
  [[ -n "${MIMO_API_KEY:-}" ]] || {
    echo "✗ MIMO_API_KEY is not set." >&2
    return 1
  }
}

tts_install_help() {
  cat <<'EOF' >&2
To use the Xiaomi Mimo provider:

  export MIMO_API_KEY=sk-...

Do not write the key into the Skill, project files, or generated output.
ffmpeg is also required:  brew install ffmpeg

Or pick another provider:
  PRESENTATION_TTS=minimax npm run synthesize-audio
  PRESENTATION_TTS=openai npm run synthesize-audio
EOF
}

tts_synthesize() {
  local text="$1"
  local out="$2"
  local voice="${3:-}"
  local provider_dir
  provider_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

  node "$provider_dir/mimo.mjs" "$text" "$out" "$voice"
}
