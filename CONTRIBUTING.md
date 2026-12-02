# Contributing

## Skill 结构

- 每个 Skill 位于 `skills/<skill-name>/`。
- 必须包含合法的 `SKILL.md`。
- `name` 只能使用小写字母、数字和连字符，并与目录名一致。
- `description` 必须以 `Use when ` 开头，只描述触发条件。
- reference、脚本、模板和测试 fixture 必须随 Skill 一起发布。

## 测试规则

新增或修改行为时，先建立会失败的测试，再修改 Skill 使其通过。提交前运行：

```bash
./scripts/test-all.sh
```

测试不得读取仓库外路径、内容项目、真实飞书实例或用户主目录文件。

## 安全边界

不要提交 token、Base ID、记录 ID、真实飞书 URL、组织信息、个人身份信息、录屏或内容项目证据。抽象参数和脱敏 fixture 应放在 Skill 自己的 `tests/fixtures/` 中。

## 发布规则

- 根 README 的作品入口和介绍章节按 Skill 首次收录时间倒序排列。新增 Skill 时，将入口和章节排在首位，并更新桌面与手机封面的最新作品。已有 Skill 发布新版本时更新入口版本号，保留原位置。
- 每个 Skill 独立版本，tag 格式为 `<skill-name>-v<version>`。
- 已发布 tag 不重写；缺陷使用新的补丁版本修复。
- 发布前必须通过结构检查、独立性检查、自带测试和固定版本安装烟测。
- Codex 是当前主要验证环境；不得把未验证的其他 Agent 运行结果写成已支持。
