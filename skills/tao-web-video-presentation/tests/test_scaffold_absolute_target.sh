#!/usr/bin/env bash
set -euo pipefail

skill_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fixture_root="$(mktemp -d)"
[[ -n "${fixture_root:?}" && -d "$fixture_root" ]] || exit 1
cleanup() {
  [[ -n "${fixture_root:-}" && -d "$fixture_root" ]] || return 0
  rm -rf -- "$fixture_root"
}
trap cleanup EXIT

mkdir -p "$fixture_root/bin" "$fixture_root/output"

cat > "$fixture_root/bin/npm" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
if [[ "${1:-}" == "create" ]]; then
  target="${3:?missing create target}"
  if [[ "$target" == /* ]]; then
    target="$PWD/${target#/}"
  else
    target="$PWD/$target"
  fi
  mkdir -p "$target/src/assets" "$target/public"
  printf '%s\n' '{"scripts":{}}' > "$target/package.json"
  touch "$target/src/App.tsx" "$target/src/App.css" "$target/src/main.tsx"
  touch "$target/src/index.css" "$target/src/assets/react.svg" "$target/public/vite.svg"
  exit 0
fi
if [[ "${1:-}" == "install" ]]; then
  exit 0
fi
echo "unexpected npm invocation: $*" >&2
exit 1
EOF
chmod +x "$fixture_root/bin/npm"

cat > "$fixture_root/bin/npx" <<'EOF'
#!/usr/bin/env bash
exit 0
EOF
chmod +x "$fixture_root/bin/npx"

target="$fixture_root/output/presentation"
PATH="$fixture_root/bin:$PATH" bash "$skill_dir/scripts/scaffold.sh" \
  "$target" --theme=midnight-press >/dev/null

[[ -f "$target/src/components/PresenterWindow.tsx" ]] || {
  echo "FAIL: absolute target was not scaffolded at the requested path" >&2
  exit 1
}

printf 'PASS: scaffold absolute target\n'
