#!/usr/bin/env bash
set -euo pipefail

skill_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
skill_file="$skill_dir/SKILL.md"
cli_reference="$skill_dir/references/lark-cli-contract.md"

fail() {
  printf 'FAIL: %s\n' "$*" >&2
  exit 1
}

assert_contains() {
  local file="$1"
  local expected="$2"
  grep -Fq "$expected" "$file" || fail "missing dynamic-view/dashboard contract in $file: $expected"
}

assert_contains "$skill_file" '`< Tomorrow`'
assert_contains "$skill_file" '`> Yesterday`'
assert_contains "$skill_file" '不得把 `<= Today` / `>= Today` 直接写入视图筛选'
assert_contains "$skill_file" 'Dashboard 计算结果必须串行读回'
assert_contains "$skill_file" '1 QPS'
assert_contains "$skill_file" '新建自动公式字段并切换下游 Dashboard'

assert_contains "$cli_reference" '`< Tomorrow`'
assert_contains "$cli_reference" '`> Yesterday`'
assert_contains "$cli_reference" 'GetChartLatestSnapshot'
assert_contains "$cli_reference" '1 QPS'

printf 'PASS: dynamic view and dashboard readback contract\n'
