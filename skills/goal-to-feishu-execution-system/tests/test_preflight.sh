#!/usr/bin/env bash
set -euo pipefail

skill_dir="$(cd "$(dirname "$0")/.." && pwd)"
script="$skill_dir/scripts/preflight.sh"
tmp_dir="$(mktemp -d)"
trap 'rm -rf "$tmp_dir"' EXIT

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

assert_contains() {
  local text="$1"
  local expected="$2"
  [[ "$text" == *"$expected"* ]] || fail "expected output to contain: $expected; got: $text"
}

run_preflight() {
  local cli_bin="$1"
  LARK_CLI_BIN="$cli_bin" "$script"
}

missing_output="$(run_preflight "$tmp_dir/missing-lark-cli" || true)"
assert_contains "$missing_output" '"status":"blocked"'
assert_contains "$missing_output" '"reason":"cli_missing"'

cat > "$tmp_dir/lark-cli" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

case "${1:-}" in
  --version)
    echo 'lark-cli test-version'
    ;;
  auth)
    case "${2:-}" in
      status)
        if [[ "${FAKE_AUTH_MODE:-}" == "legacy" && " $* " == *" --json "* ]]; then
          echo 'Error: unknown flag: --json' >&2
          exit 1
        fi
        case "${FAKE_AUTH_MODE:-ready}" in
          missing)
            echo '{"identity":"none","identities":{"user":{"status":"not_logged_in"}}}'
            ;;
          invalid)
            echo '{"identity":"user","verified":false,"verifyError":"token expired","identities":{"user":{"status":"needs_refresh"}}}'
            ;;
          legacy)
            echo 'Authenticated as Test User'
            ;;
          ready)
            echo '{"identity":"user","verified":true,"identities":{"user":{"status":"ready","userName":"Test User","openId":"ou_test"}}}'
            ;;
        esac
        ;;
      *) exit 64 ;;
    esac
    ;;
  *) exit 64 ;;
esac
EOF
chmod +x "$tmp_dir/lark-cli"

auth_missing_output="$(FAKE_AUTH_MODE=missing run_preflight "$tmp_dir/lark-cli" || true)"
assert_contains "$auth_missing_output" '"status":"blocked"'
assert_contains "$auth_missing_output" '"reason":"auth_missing"'

auth_invalid_output="$(FAKE_AUTH_MODE=invalid run_preflight "$tmp_dir/lark-cli" || true)"
assert_contains "$auth_invalid_output" '"status":"blocked"'
assert_contains "$auth_invalid_output" '"reason":"auth_invalid"'

legacy_output="$(FAKE_AUTH_MODE=legacy run_preflight "$tmp_dir/lark-cli" || true)"
assert_contains "$legacy_output" '"status":"blocked"'
assert_contains "$legacy_output" '"reason":"cli_upgrade_required"'

ready_output="$(FAKE_AUTH_MODE=ready run_preflight "$tmp_dir/lark-cli")"
assert_contains "$ready_output" '"status":"planning_only"'
assert_contains "$ready_output" '"reason":"target_not_verified"'
assert_contains "$ready_output" '"identity":"user"'

echo "PASS: preflight contract"
