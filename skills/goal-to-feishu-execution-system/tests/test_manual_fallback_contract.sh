#!/usr/bin/env bash
set -euo pipefail

skill_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
skill_file="$skill_dir/SKILL.md"
manual_template="$skill_dir/templates/manual-setup-guide.md"
cli_reference="$skill_dir/references/lark-cli-contract.md"
baseline="$skill_dir/tests/baseline.md"
validator="$skill_dir/scripts/validate_manual_guide.py"
instance_guide="$(cd "$skill_dir/../../.." && pwd)/topics/2026-004-goal-to-feishu-checkin-skill/evidence/douyin-90d-1000-followers/manual-setup-guide.md"
tmp_dir="$(mktemp -d)"
trap 'rm -rf "$tmp_dir"' EXIT

fail() {
  printf 'FAIL: %s\n' "$*" >&2
  exit 1
}

assert_contains() {
  local file="$1"
  local expected="$2"
  grep -Fq "$expected" "$file" || fail "missing manual-fallback contract in $file: $expected"
}

assert_not_contains() {
  local file="$1"
  local unexpected="$2"
  if grep -Fq "$unexpected" "$file"; then
    fail "forbidden manual-fallback wording in $file: $unexpected"
  fi
}

assert_rejects() {
  local file="$1"
  if python3 "$validator" "$file" >"$tmp_dir/reject.out" 2>&1; then
    fail "validator unexpectedly accepted $file"
  fi
}

[[ -x "$validator" ]] || fail "missing executable validator: $validator"

assert_contains "$skill_file" '自动化能力审计与人工降级门禁'
assert_contains "$skill_file" '“尚未验证”不等于“CLI 不支持”'
assert_contains "$skill_file" 'shared schema 变更需要用户确认，但确认后仍由 Agent 使用 CLI 执行'
assert_contains "$skill_file" '`AUTO_DONE`'
assert_contains "$skill_file" '`CLI_UNSUPPORTED`'
assert_contains "$skill_file" '`PERMISSION_BLOCKED`'
assert_contains "$skill_file" '`POLICY_BLOCKED`'
assert_contains "$skill_file" '`HUMAN_ACCEPTANCE`'
assert_contains "$skill_file" '人工指南必须最后生成'
assert_contains "$skill_file" '反向清理旧人工项'
assert_contains "$skill_file" 'validate_manual_guide.py'
assert_contains "$skill_file" '只要存在经 3D 审计确认的人工项才生成 `manual-setup-guide.md`'
assert_not_contains "$skill_file" '只要存在任何 CLI 未自动完成项'

assert_contains "$manual_template" '## 自动化能力审计'
assert_contains "$manual_template" '| 功能 | CLI 命令 | help/schema 证据 | 所需 scope | 是否需要用户确认 | dry-run/执行/读回结果 | 分类 |'
assert_contains "$manual_template" '人工补齐指南不是未完成任务堆积区'
assert_contains "$manual_template" '### 分类'
assert_contains "$manual_template" '### 阻断证据'
assert_contains "$manual_template" '### CLI 尝试记录'
assert_contains "$manual_template" '### 解除阻断后的 Agent 后续动作'

assert_contains "$cli_reference" '尚未尝试、配置复杂或需要确认都不等于 CLI 不支持'
assert_contains "$baseline" '错误合并为“CLI 不支持”'

cat >"$tmp_dir/valid.md" <<'EOF'
# 示例人工补齐指南

## 自动化能力审计

| 功能 | CLI 命令 | help/schema 证据 | 所需 scope | 是否需要用户确认 | dry-run/执行/读回结果 | 分类 |
| --- | --- | --- | --- | --- | --- | --- |
| 读取协作者 | `lark-cli drive +member-list --help` | help 已声明只读成员列表 | `docs:permission.member:retrieve` | 是，需新增 scope | `auth check` 返回缺少 scope，未执行写入 | `PERMISSION_BLOCKED` |
| 手机按钮验收 | 无 | CLI 无法代替真实手机点击和视觉确认 | 无 | 否 | 工作流结构已读回，等待手机端验收 | `HUMAN_ACCEPTANCE` |

## 当前尚未自动完成的事项

## 人工项 1：确认手机按钮能打开目标记录

### 分类

`HUMAN_ACCEPTANCE`

### 阻断证据

CLI 无法代替真实手机端点击、视觉显示和登录态跳转验收。

### CLI 尝试记录

已读回 workflow 的 `btn_list`、`openLink` 和 `recordLink` 引用。

### 解除阻断后的 Agent 后续动作

用户提供手机端验收结果后，Agent 更新合同中的运行时验收状态，不要求重建 workflow。

### 为什么需要这一步

确认真实手机端行为。

### 当前真实状态

配置已完成，真实点击待验收。

### 逐步操作

1. 点击消息按钮。

### 完成标志

打开正确记录。

### 验证方法

核对记录日期和标题。

### 找不到入口怎么办

截图消息卡片和跳转结果。

## 完成人工项后如何验收

记录真实结果。
EOF

python3 "$validator" "$tmp_dir/valid.md"

[[ -f "$instance_guide" ]] || fail "missing current instance guide: $instance_guide"
python3 "$validator" "$instance_guide"

sed '/### 分类/{n;N;d;}' "$tmp_dir/valid.md" >"$tmp_dir/missing-classification.md"
assert_rejects "$tmp_dir/missing-classification.md"

sed 's/`HUMAN_ACCEPTANCE`/`AUTO_DONE`/g' "$tmp_dir/valid.md" >"$tmp_dir/auto-done-manual-item.md"
assert_rejects "$tmp_dir/auto-done-manual-item.md"

sed 's/CLI 无法代替真实手机端点击、视觉显示和登录态跳转验收。/尚未验证。/' "$tmp_dir/valid.md" >"$tmp_dir/vague-evidence.md"
assert_rejects "$tmp_dir/vague-evidence.md"

printf 'PASS: manual fallback contract\n'
