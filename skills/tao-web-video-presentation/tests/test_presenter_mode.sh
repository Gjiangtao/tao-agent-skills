#!/usr/bin/env bash
set -euo pipefail

skill_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
templates="$skill_dir/templates"

required=(
  "src/components/PresenterWindow.tsx"
  "src/components/PresenterWindow.css"
  "src/components/PreviewStage.tsx"
  "src/hooks/usePresenterSync.ts"
  "src/presenter/pageModel.ts"
  "src/presenter/protocol.ts"
  "scripts/validate-presenter-model.ts"
  "scripts/validate-presenter-protocol.ts"
  "scripts/validate-presenter-ui.mjs"
)

for path in "${required[@]}"; do
  [[ -f "$templates/$path" ]] || {
    echo "FAIL: missing presenter template $path" >&2
    exit 1
  }
done

if rg -n '2026-007|HK01|SC[0-9]' "$templates/src" "$templates/scripts/validate-presenter-"*; then
  echo "FAIL: topic-specific presenter identifiers remain" >&2
  exit 1
fi

grep -Fq 'PRESENTER_PROTOCOL = "tao-web-video-presenter-v1"' \
  "$templates/src/presenter/protocol.ts" || {
  echo "FAIL: generic presenter protocol is missing" >&2
  exit 1
}
grep -Fq 'tao-web-video-presenter:' "$templates/src/hooks/usePresenterSync.ts" || {
  echo "FAIL: generic BroadcastChannel namespace is missing" >&2
  exit 1
}
grep -Fq 'PresenterWindow' "$templates/src/App.tsx" || {
  echo "FAIL: App does not route presenter mode" >&2
  exit 1
}
grep -Fq 'PreviewStage' "$templates/src/App.tsx" || {
  echo "FAIL: App does not route preview mode" >&2
  exit 1
}

for file in \
  PresenterWindow.tsx PresenterWindow.css PreviewStage.tsx; do
  grep -Fq "$file" "$skill_dir/scripts/scaffold.sh" || {
    echo "FAIL: scaffold does not copy $file" >&2
    exit 1
  }
done

grep -Fq '只录制观众窗口' "$skill_dir/references/RECORDING.md" || {
  echo "FAIL: recording boundary is not documented" >&2
  exit 1
}

printf 'PASS: presenter mode contract\n'
