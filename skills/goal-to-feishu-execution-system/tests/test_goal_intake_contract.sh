#!/usr/bin/env bash
set -euo pipefail

skill_file="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/SKILL.md"

assert_contains() {
  local expected="$1"
  if ! grep -Fq "$expected" "$skill_file"; then
    printf 'FAIL: missing goal-intake contract: %s\n' "$expected" >&2
    exit 1
  fi
}

assert_contains '不得把当前对话、工作区文件或历史记忆中的个人信息直接当作已确认输入'
assert_contains '逐题澄清'
assert_contains '批量模板'
assert_contains '只有用户明确确认后，才形成正式目标基线'
assert_contains '快速验证也不得跳过目标澄清'
assert_contains '不要向用户暴露内部字段名'
assert_contains '用户可以回答“不知道”'
assert_contains '先问形成候选计划所需的必答问题'
assert_contains '系统偏好在候选计划之后再问'
assert_contains '你一周大概能拿出多少时间'
assert_contains '计划收敛必须由本 Skill 独立完成'
assert_contains '不得要求或默认依赖 `brainstorming`'
assert_contains '不得记为本 Skill 的纯复测证据'
assert_contains '用户确认候选计划后，必须先生成本地 `goal-plan.md`'
assert_contains '未生成并读回确认 `goal-plan.md` 前，不得进入飞书系统建模'
assert_contains 'status: confirmed'
assert_contains 'version:'
assert_contains 'created_at:'
assert_contains '已确认事实'
assert_contains '假设与待验证项'

printf 'PASS: goal intake contract\n'
