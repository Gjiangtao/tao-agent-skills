#!/usr/bin/env bash
set -euo pipefail

skill_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
skill_file="$skill_dir/SKILL.md"

fail() {
  printf 'FAIL: %s\n' "$*" >&2
  exit 1
}

assert_contains() {
  local expected="$1"
  grep -Fq "$expected" "$skill_file" || fail "missing predictable lifecycle contract: $expected"
}

assert_not_contains() {
  local unexpected="$1"
  if grep -Fq "$unexpected" "$skill_file"; then
    fail "ambiguous lifecycle contract remains: $unexpected"
  fi
}

assert_count_at_least() {
  local expected="$1"
  local minimum="$2"
  local count
  count="$(grep -Fc "$expected" "$skill_file" || true)"
  (( count >= minimum )) || fail "expected at least $minimum occurrences of $expected, found $count"
}

assert_contains 'description: Use when Tao wants to turn a long-term goal or existing plan into a Feishu Base execution or check-in system, or inspect, repair, migrate, or verify its tables, views, Dashboard, formulas, workflows, reminders, record links, or weekly reviews.'
assert_contains '当前合同版本：`0.7.0`'
assert_contains '**读回闭环**'
assert_contains '## 状态机与阶段出口'
assert_contains '| `blocked` |'
assert_contains '| `planning_only` |'
assert_contains '| `ready` |'
assert_contains '| `partial` |'
assert_contains '| `complete` |'
assert_contains '`goal-plan.md` 是目标与约束真源'
assert_contains '实时 Base 读回是实现真源'
assert_contains '`feishu-system-contract.md` 是证据索引'
assert_contains '[`references/lark-cli-contract.md`](references/lark-cli-contract.md)'
assert_contains '本 Skill 的“3D 审计”是三证审计'
assert_contains '关键项仍属于 `PERMISSION_BLOCKED` 或 `HUMAN_ACCEPTANCE` 时，状态必须保持 `partial`'
assert_count_at_least '**阶段出口：**' 6
assert_not_contains '隐私和权限已读回确认，或明确列为尚未完成的人工验收项。'

printf 'PASS: predictable lifecycle contract\n'
