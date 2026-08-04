#!/usr/bin/env bash
set -euo pipefail

skill_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
skill_file="$skill_dir/SKILL.md"
usage_template="$skill_dir/templates/system-guide.md"
manual_template="$skill_dir/templates/manual-setup-guide.md"
cli_reference="$skill_dir/references/lark-cli-contract.md"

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
  grep -Fq "$expected" "$file" || fail "missing contract in $file: $expected"
}

assert_file "$usage_template"
assert_file "$manual_template"
assert_file "$cli_reference"

assert_contains "$skill_file" '真实 Dashboard 是必需交付'
assert_contains "$skill_file" '普通 Grid View、看板视图或名为“仪表盘”的表视图不算 Dashboard'
assert_contains "$skill_file" '当前结果、目标值、差距或完成率'
assert_contains "$skill_file" '未创建并读回 Dashboard 前，系统不得标记为 `complete`'
assert_contains "$skill_file" '指标卡 + 趋势图 + 分布图 + 执行图'
assert_contains "$skill_file" '至少一个目标结果趋势图'
assert_contains "$skill_file" '至少一个执行状态分布图'
assert_contains "$skill_file" '纯文本和记录总数卡片不能代替核心进度图表'
assert_contains "$skill_file" '不得为了填满图表写入虚假数据'
assert_contains "$skill_file" '最小快照表'
assert_contains "$skill_file" '必须生成 `system-guide.md`'
assert_contains "$skill_file" '只要存在经 3D 审计确认的人工项才生成 `manual-setup-guide.md`'
assert_contains "$skill_file" '不要只写“需要人工配置”'
assert_contains "$skill_file" '用户是第一次使用飞书多维表格'
assert_contains "$skill_file" '第一次打开'
assert_contains "$skill_file" '每天怎么用'
assert_contains "$skill_file" '每周怎么用'
assert_contains "$skill_file" '发布后怎么更新数据'
assert_contains "$skill_file" '完成人工项后如何验收'
assert_contains "$skill_file" '不得仅因 steps JSON 较复杂就默认转成人工项'
assert_contains "$skill_file" 'should_proceed_when_no_results:false'

assert_contains "$usage_template" '# <系统名称>使用说明'
assert_contains "$usage_template" '## 第一次打开'
assert_contains "$usage_template" '## 每天怎么用'
assert_contains "$usage_template" '## 每周怎么用'
assert_contains "$usage_template" '## 发布后怎么更新数据'
assert_contains "$usage_template" '## 看懂仪表盘'
assert_contains "$usage_template" '## 常见问题'

assert_contains "$manual_template" '# <系统名称>人工补齐指南'
assert_contains "$manual_template" '## 当前尚未自动完成的事项'
assert_contains "$manual_template" '### 为什么需要这一步'
assert_contains "$manual_template" '### 逐步操作'
assert_contains "$manual_template" '### 完成标志'
assert_contains "$manual_template" '### 验证方法'

assert_contains "$cli_reference" 'lark-cli 1.0.81'
assert_contains "$cli_reference" 'base +dashboard-create'
assert_contains "$cli_reference" 'base +dashboard-block-get-data'
assert_contains "$cli_reference" '通用 `schema` 注册表不暴露 Base'
assert_contains "$cli_reference" '静态文本不能作为唯一进度展示'
assert_contains "$cli_reference" '"group_by"'
assert_contains "$cli_reference" '"series"'
assert_contains "$cli_reference" '"rollup":"SUM"'
assert_contains "$cli_reference" 'should_proceed_when_no_results'

printf 'PASS: delivery contract\n'
