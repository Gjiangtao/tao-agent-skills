#!/usr/bin/env bash
set -euo pipefail

cli_bin="${LARK_CLI_BIN:-lark-cli}"

emit() {
  printf '%s\n' "$1"
}

blocked() {
  local reason="$1"
  emit "{\"status\":\"blocked\",\"reason\":\"$reason\"}"
  exit 2
}

if ! command -v "$cli_bin" >/dev/null 2>&1; then
  blocked "cli_missing"
fi

if ! command -v node >/dev/null 2>&1; then
  blocked "json_parser_missing"
fi

if ! "$cli_bin" --version >/dev/null 2>&1; then
  blocked "cli_unusable"
fi

auth_stderr="$(mktemp)"
trap 'rm -f "$auth_stderr"' EXIT

if ! auth_json="$(
  LARKSUITE_CLI_NO_UPDATE_NOTIFIER=1 \
  LARKSUITE_CLI_NO_SKILLS_NOTIFIER=1 \
  "$cli_bin" auth status --json --verify 2>"$auth_stderr"
)"; then
  if grep -q 'unknown flag: --json' "$auth_stderr"; then
    blocked "cli_upgrade_required"
  fi
  blocked "auth_check_failed"
fi

auth_summary="$(node -e '
const input = process.argv[1];
let data;
try {
  data = JSON.parse(input);
} catch {
  process.exit(65);
}
const identity = data.identity || "none";
const verified = data.verified === true ? "true" : data.verified === false ? "false" : "unknown";
const userStatus = data.identities?.user?.status || "unknown";
process.stdout.write([identity, verified, userStatus].join("\t"));
' "$auth_json")" || blocked "auth_status_invalid_json"

IFS=$'\t' read -r identity verified user_status <<< "$auth_summary"

if [[ "$identity" == "none" || "$user_status" == "not_logged_in" ]]; then
  blocked "auth_missing"
fi

if [[ "$identity" != "user" ]]; then
  blocked "wrong_identity"
fi

if [[ "$verified" != "true" ]]; then
  blocked "auth_invalid"
fi

emit "{\"status\":\"planning_only\",\"reason\":\"target_not_verified\",\"identity\":\"user\"}"
