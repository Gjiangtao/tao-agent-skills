#!/usr/bin/env bash
set -euo pipefail

skill_dir="${1:?usage: validate-skill.sh <skill-directory>}"
skill_file="$skill_dir/SKILL.md"

[[ -d "$skill_dir" ]] || { echo "FAIL: missing skill directory: $skill_dir" >&2; exit 1; }
[[ -f "$skill_file" ]] || { echo "FAIL: missing SKILL.md: $skill_file" >&2; exit 1; }

skill_name="$(basename "$skill_dir")"
grep -Eq '^name: [a-z0-9-]+$' "$skill_file" || { echo "FAIL: invalid name" >&2; exit 1; }
grep -Eq "^name: ${skill_name}$" "$skill_file" || { echo "FAIL: name does not match directory" >&2; exit 1; }
grep -Eq '^description: Use when ' "$skill_file" || { echo "FAIL: description must start with Use when" >&2; exit 1; }

if rg -n '/Users/|(^|/)topics/|feishu\.cn/base/[A-Za-z0-9]|niubilitany|郭江涛' "$skill_dir"; then
  echo "FAIL: external project or sensitive reference found" >&2
  exit 1
fi

printf 'PASS: %s\n' "$skill_dir"
