<h1>
  <picture>
    <source media="(max-width: 620px)" srcset="assets/readme/cover-mobile.svg">
    <img src="assets/readme/cover.svg" width="100%" alt="Tao Agent Skills 工作流作品集 · 最新收录旅行手册">
  </picture>
</h1>

## 选择作品

从一次旅行、一篇口播稿或一个长期目标开始。选择下面的作品，查看交付样例和安装命令。

<p>
  <a href="#做旅行手册"><img src="assets/readme/entry-travel.svg" width="260" alt="旅行手册 v0.1.0，查看路线总览和随身手册"></a>
  <a href="#做可录屏演示"><img src="assets/readme/entry-deck.svg" width="260" alt="可录屏演示 v0.1.0，查看观众和讲者双视角"></a>
  <a href="#做飞书执行表"><img src="assets/readme/entry-feishu.svg" width="260" alt="飞书执行表 v0.7.0，查看任务提醒和验收样例"></a>
</p>

### 做旅行手册

青甘八日行程手册（住宿信息已脱敏）。在桌面上查看八天的路线，出发后在手机上打开 Trip Mode，查看当天的下一站和导航入口。

<picture>
  <source media="(max-width: 620px)" srcset="assets/readme/travel-mobile.webp">
  <img src="assets/readme/travel-desktop.webp" width="100%" alt="桌面路线图与手机 Trip Mode 对照：八日路线中的第六天在敦煌，当天早上下一站是莫高窟。">
</picture>

```bash
npx skills add Gjiangtao/tao-agent-skills --skill tao-travel-planner
```

> 帮我规划从杭州出发的苏州两日公共交通行程，每天少走回头路。把需要预约或尚待核实的事项标出来，整理成手机上能看的旅行手册。

核心规划无需地图 Key。手册从同一份计划生成总览、每日路线和 Trip Mode，并区分已核验的信息和估算。[首次使用与手册生成](skills/tao-travel-planner/references/getting-started.md)

### 做可录屏演示

《青甘八日》演示样片。观众看到封面时，讲者已经能预览下一页的敦煌莫高窟，并查看对应的口播稿。

<picture>
  <source media="(max-width: 620px)" srcset="assets/readme/deck-mobile.webp">
  <img src="assets/readme/deck-desktop.webp" width="100%" alt="同一时刻的双窗口：观众看到《青甘八日》封面，讲者看到当前页、下一页、计时与口播稿。">
</picture>

```bash
npx skills add Gjiangtao/tao-agent-skills --skill tao-web-video-presentation
```

> 把下面这篇文章改成可录屏的网页演示。先给我口播稿和章节安排，录制时我想在另一个窗口看备注。

演示时按 `S` 打开演讲者窗口，只录制观众窗口即可。需要配音时可选用 Mimo、MiniMax 或 OpenAI。[中文上手指南](skills/tao-web-video-presentation/README.zh-CN.md#快速上手)

此 Skill 基于 `ConardLi/garden-skills` 的 `web-video-presentation` v1.2.2 独立维护。来源、基准提交和许可见[上游说明](skills/tao-web-video-presentation/UPSTREAM.md)。

### 做飞书执行表

提醒发出后，手机按钮能打开正确的打卡记录吗？在[提醒按钮验收样例](skills/goal-to-feishu-execution-system/tests/fixtures/manual-setup-guide.md)中，两项检查分别记录。

| 检查项 | 样例中的结果 |
| --- | --- |
| 工作流按钮指向哪条记录 | 已读回跳转配置 |
| 在手机上点击能否打开 | 待人工验收 |

```bash
npx skills add Gjiangtao/tao-agent-skills --skill goal-to-feishu-execution-system
```

> 帮我把三个月英语备考目标做成飞书执行表。先和我确认每周能投入多少时间，再一起定计划。

操作飞书多维表格需要已登录的 `lark-cli` 和目标表的相应权限。写入后，Skill 会重新读取任务、视图和提醒配置，列出已验证的结果和仍需手动检查的项目。它也能检查或修复已有多维表格。[飞书工作流说明](skills/goal-to-feishu-execution-system/SKILL.md)

## 其他安装方式

上面的命令默认安装到当前项目。跨项目使用时，在所选命令末尾追加 `--global`。指定 Codex 时追加 `--agent codex`。

查看仓库提供的全部 Skill：

```bash
npx skills add Gjiangtao/tao-agent-skills --list
```

需要复现同一版本时，使用对应 tag 下的 Skill 路径。以飞书执行表 v0.7.0 为例：

```bash
npx skills add https://github.com/Gjiangtao/tao-agent-skills/tree/goal-to-feishu-execution-system-v0.7.0/skills/goal-to-feishu-execution-system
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
