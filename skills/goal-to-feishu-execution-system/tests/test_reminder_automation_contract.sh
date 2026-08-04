#!/usr/bin/env bash
set -euo pipefail

skill_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
skill_file="$skill_dir/SKILL.md"
cli_reference="$skill_dir/references/lark-cli-contract.md"
usage_template="$skill_dir/templates/system-guide.md"
manual_template="$skill_dir/templates/manual-setup-guide.md"

fail() {
  printf 'FAIL: %s\n' "$*" >&2
  exit 1
}

assert_contains() {
  local file="$1"
  local expected="$2"
  grep -Fq "$expected" "$file" || fail "missing reminder automation contract in $file: $expected"
}

assert_contains "$skill_file" '提醒不是默认人工项'
assert_contains "$skill_file" 'ReminderTrigger → LarkMessageAction'
assert_contains "$skill_file" '`openLink`'
assert_contains "$skill_file" '`recordLink`'
assert_contains "$skill_file" '不得把“打开记录后手动编辑”扩写为自动修改字段'
assert_contains "$skill_file" '只有当前 CLI 明确不具备所需能力'
assert_contains "$skill_file" '完整定义 dry-run'
assert_contains "$skill_file" '先 `+workflow-list`'
assert_contains "$skill_file" '同一天可能存在多条记录'
assert_contains "$skill_file" '配置已完成、真实运行证据待补'
assert_contains "$skill_file" '未知字段和扩展配置'
assert_contains "$skill_file" 'Base 时区'

assert_contains "$cli_reference" '`FindRecordAction` 不提供可直接引用的 `recordLink`'
assert_contains "$cli_reference" '"btn_action":"openLink"'
assert_contains "$cli_reference" '$.step_reminder.recordLink'
assert_contains "$cli_reference" '人工创建提醒不是默认交付路径'
assert_contains "$cli_reference" '同名或同时间重复流程'
assert_contains "$cli_reference" '运行时验收'

assert_contains "$usage_template" '是否包含“打开记录”按钮'
assert_contains "$usage_template" '按钮只负责跳转'
assert_contains "$manual_template" '不得把 CLI 已能创建的提醒列为人工项'

printf 'PASS: reminder automation contract\n'
