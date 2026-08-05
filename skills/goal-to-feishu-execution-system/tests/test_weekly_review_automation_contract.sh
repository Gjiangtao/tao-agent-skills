#!/usr/bin/env bash
set -euo pipefail

skill_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
skill_file="$skill_dir/SKILL.md"
task_template="$skill_dir/templates/weekly-review-automation.md"

fail() {
  printf 'FAIL: %s\n' "$*" >&2
  exit 1
}

assert_file() {
  [[ -f "$1" ]] || fail "missing file: $1"
}

assert_contains() {
  local file="$1"
  local expected="$2"
  grep -Fq "$expected" "$file" || fail "missing weekly review contract in $file: $expected"
}

assert_file "$task_template"

assert_contains "$skill_file" '当前合同版本：`0.7.0`'
assert_contains "$skill_file" '可选周度复盘自动化'
assert_contains "$skill_file" '只有用户明确同意后才创建'
assert_contains "$skill_file" '宿主 Agent 的原生能力'
assert_contains "$skill_file" '真实任务详情'

assert_contains "$task_template" '数据不足时只说明缺少什么，不推断原因，不生成调整方案'
assert_contains "$task_template" '未经用户对本次精确修改清单明确批准，不得修改计划或飞书记录'
assert_contains "$task_template" '下一周及以后尚未开始的任务'
assert_contains "$task_template" '执行前重新读取目标记录'
assert_contains "$task_template" '执行后读回并报告结果'

if grep -Eq 'Codex|TRAE|WorkBuddy' "$task_template"; then
  fail 'weekly review template must stay host-neutral'
fi

printf 'PASS: weekly review automation contract\n'
