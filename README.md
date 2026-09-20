# Tao Agent Skills

面向 AI Agent 的可安装工作流：从真实任务中提炼，经过行为测试，并按版本发布。

这个仓库收录 Tao 在实际工作中持续使用和验证的 Agent Skills。它们不是提示词合集，而是带有触发条件、执行门禁、失败处理、验收标准和配套测试的可复用工作流。

## Quick start

查看仓库中可安装的 Skills：

```bash
npx skills add Gjiangtao/tao-agent-skills --list
```

安装指定 Skill：

```bash
npx skills add Gjiangtao/tao-agent-skills \
  --skill goal-to-feishu-execution-system
```

安装后，直接用自然语言描述任务即可。Agent 会在匹配触发条件时读取对应 Skill。

## Available skills

| Skill | 用途 | 当前版本 |
| --- | --- | --- |
| [`goal-to-feishu-execution-system`](skills/goal-to-feishu-execution-system) | 把长期目标或既有计划转化为经过读回验收的飞书多维表格执行系统；也用于检查、修复、迁移或增加可选周度复盘 | `0.7.0` |
| [`tao-web-video-presentation`](skills/tao-web-video-presentation) | 把文章或口播稿制作成可录屏的 16:9 网页演示；提供独立演讲者窗口、口播备注、当前页与下一页预览，以及可插拔 TTS | `0.1.0` |
| [`tao-travel-planner`](skills/tao-travel-planner) | 规划和核验城市、多地、自驾或公共交通旅行，生成有证据状态、交互地图、每日路线和 Trip Mode 的旅行手册 | `0.1.0` |

## tao-travel-planner

这个 Skill 面向需要真正执行的旅行规划，而不是只生成一段泛泛攻略：

- 先收集硬约束、候选地点和空间关系，再编排少折返的每日路线；
- 区分用户提供、官方核验、估算、社区信号、待核验和来源冲突；
- 核心规划零配置可运行，地图、天气、酒店、票务和社区连接按需增强；
- 从同一份结构化计划生成总览、每日路线和 Trip Mode；
- 内置六套稳定主题、可交互空间关系图、地图 App 导航和静态部署包；
- 可选生成媒体记录与拍摄辅助，但不改变旅行事实主链。

安装：

```bash
npx skills add Gjiangtao/tao-agent-skills \
  --skill tao-travel-planner
```

## tao-web-video-presentation

这个 Skill 适合把文章、口播稿、教程或产品演示制作成点击驱动的网页视频舞台：

- 使用固定 16:9 舞台和全局 step 游标组织画面；
- 通过章节 checkpoint 逐步完成脚本、outline、主题和视觉开发；
- 按 `S` 打开独立演讲者窗口，查看当前页、下一页、口播备注和计时；
- 只录制干净的观众窗口；
- 可选使用 Mimo、MiniMax 或 OpenAI 合成逐 step 口播音频。

安装：

```bash
npx skills add Gjiangtao/tao-agent-skills \
  --skill tao-web-video-presentation
```

它基于 `ConardLi/garden-skills` 的 `web-video-presentation` v1.2.2 开发，
属于独立维护的下游版本，并非上游项目的官方续作。具体来源、基准提交和许可
见 [`UPSTREAM.md`](skills/tao-web-video-presentation/UPSTREAM.md)。

## goal-to-feishu-execution-system

这个 Skill 适合以下任务：

- 从一个长期目标开始，澄清约束并形成可执行计划；
- 将计划建模为飞书多维表格、视图、Dashboard 和提醒；
- 检查或修复已有 Base 的字段、关系、公式和动态视图；
- 使用 `lark-cli` 创建或更新 workflow；
- 给提醒增加打开精确记录的按钮；
- 创建每周只读复盘任务，并在用户批准后调整未来任务；
- 区分 CLI 自动完成项、权限阻断和必须由用户完成的现实环境验收。

核心原则是 **读回闭环**：

```text
核验 → 确认 → 读现状 → 设计 → dry-run → 写入 → 读回 → 分类 → 交付
```

写入返回只能证明请求被接受；完成结论必须由同一目标的本次读回证据支持。

### Usage examples

```text
用 goal-to-feishu-execution-system 帮我把三个月英语备考目标做成飞书执行系统。
```

```text
检查这个飞书多维表格，修复 Dashboard、动态日期视图和提醒工作流。
```

```text
提醒消息需要有一个按钮，点击后打开当天的打卡记录，由我手动编辑。
```

## Installation

### Install to the current project

默认安装到当前项目，适合项目复现和录屏演示：

```bash
npx skills add Gjiangtao/tao-agent-skills \
  --skill goal-to-feishu-execution-system
```

### Install globally

希望在多个项目中使用时，可以全局安装：

```bash
npx skills add Gjiangtao/tao-agent-skills \
  --skill goal-to-feishu-execution-system \
  --global
```

### Install for Codex

```bash
npx skills add Gjiangtao/tao-agent-skills \
  --skill goal-to-feishu-execution-system \
  --agent codex
```

### Install a pinned version

正式录屏或需要复现相同行为时，安装固定 tag 下的 Skill 路径：

```bash
npx skills add \
  https://github.com/Gjiangtao/tao-agent-skills/tree/goal-to-feishu-execution-system-v0.7.0/skills/goal-to-feishu-execution-system
```

## Compatibility

Skills 遵循通用的 Agent Skills 目录格式。

| Runtime | 状态 |
| --- | --- |
| Codex | 主要验证环境 |
| Claude Code | 格式兼容，尚未完成独立行为验证 |
| Gemini CLI | 格式兼容，尚未完成独立行为验证 |
| Cursor / OpenCode 等 | 取决于各自的 Agent Skills 支持情况 |

结构兼容不等于行为已经验证。请在非关键环境中检查 Skill 内容、脚本和权限，再用于真实数据或外部系统。

## What makes these skills different

- **真实任务驱动**：只沉淀重复出现、输入稳定、停止条件明确的工作流。
- **自包含**：每个 Skill 的 reference、脚本、模板和测试都放在自己的目录中。
- **行为测试**：针对 Agent 容易犯错的地方建立契约测试，而不只检查 Markdown 格式。
- **证据优先**：外部写入必须通过 dry-run、执行和读回形成闭环。
- **独立版本**：每个 Skill 使用自己的版本和 Git tag，不跟随仓库统一版本漂移。
- **保留人工边界**：权限扩大、真实手机点击和其他现实环境验收不会被包装成自动完成。

## Repository structure

```text
tao-agent-skills/
├── skills/
│   ├── goal-to-feishu-execution-system/
│   ├── tao-travel-planner/
│   └── tao-web-video-presentation/
│       ├── SKILL.md
│       ├── references/
│       ├── scripts/
│       ├── templates/
│       └── tests/
├── scripts/
│   ├── test-all.sh
│   └── validate-skill.sh
└── .github/workflows/
```

## Testing

克隆仓库后运行：

```bash
./scripts/test-all.sh
```

测试覆盖：

- Skill 结构和 frontmatter；
- 外部项目路径与敏感信息扫描；
- 目标澄清和计划交接合同；
- Dashboard、动态视图和读回合同；
- workflow、提醒和精确记录跳转；
- 人工降级分类与状态机门禁。
- Mimo provider 的无网络 dry-run；
- 演讲者模型、通信协议、UI 接线和绝对路径脚手架烟测。
- 旅行请求与计划 schema、证据状态、候选池和风险门禁；
- 旅行手册六套主题、总览地图、每日路线、Trip Mode 和静态部署包。

## Versioning

每个 Skill 独立使用版本标签：

```text
<skill-name>-v<version>
```

已经发布的 tag 不会重写。行为发生变化时发布新的补丁、次要或主要版本。

## Contributing

新增或修改 Skill 前，请阅读 [`CONTRIBUTING.md`](CONTRIBUTING.md)。行为修改必须先建立失败测试，再完成实现和独立安装验证。

## Security and privacy

Skill 可能调用本地脚本或外部 CLI。安装第三方 Skill 前应先阅读 `SKILL.md` 和随附脚本，并确认所需权限。

本仓库不接收真实 token、Base ID、记录 ID、组织信息、个人身份信息、录屏或业务项目证据。测试数据必须使用脱敏 fixture。

## English summary

Tao Agent Skills is a collection of installable, versioned, and behavior-tested workflows for AI agents. The skills follow the Agent Skills directory format, with Codex as the primary validation runtime. Install individual skills with `npx skills add` and pin a Git tag when reproducibility matters.

## License

[MIT](LICENSE)
