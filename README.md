# Tao Agent Skills

可安装、可验证、可复用的 Agent Skills。

这个仓库只发布 Skills，不包含真实项目、飞书 Base、录屏或内容素材。每个 Skill 都可以独立安装、测试和按固定版本复现。

## Skills

### goal-to-feishu-execution-system

把长期目标或既有计划转化为经过读回验收的飞书多维表格执行系统。当前版本：`0.6.2`。

## 安装单个 Skill

项目级安装适合演示和项目复现：

```bash
repo_slug="$(gh repo view tao-agent-skills --json nameWithOwner --jq .nameWithOwner)"
python install-skill-from-github.py \
  --repo "$repo_slug" \
  --path skills/goal-to-feishu-execution-system \
  --dest .agents/skills
```

## 固定版本复现

正式录屏和可复现运行使用不可变 tag：

```bash
repo_slug="$(gh repo view tao-agent-skills --json nameWithOwner --jq .nameWithOwner)"
python install-skill-from-github.py \
  --repo "$repo_slug" \
  --path skills/goal-to-feishu-execution-system \
  --ref goal-to-feishu-execution-system-v0.6.2 \
  --dest .agents/skills
```

## 兼容性

Skills 使用通用 Agent Skills 格式。Codex 是当前主要验证环境；其他兼容 Agent 可以尝试安装，但本仓库不把结构兼容宣称为完整运行验证。

## 测试

在仓库根目录运行：

```bash
./scripts/test-all.sh
```

每个 Skill 的测试、reference、脚本、模板和 fixture 都位于对应的 `skills/<skill-name>/` 目录内。

## English summary

Installable, testable Agent Skills. Codex is the primary validation runtime. Install a skill from a fixed Git tag for reproducible demos and recordings.

## 许可证

MIT License.
