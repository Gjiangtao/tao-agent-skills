# 首次使用与交付

## 默认路径：零配置规划

核心规划不要求地图、天气、社区或酒店平台的 API Key。先提供出发地、目的地、日期、同行人、预算、节奏、交通偏好和必去/排除项；Skill 会在可用能力范围内核验动态事实，缺少外部连接时使用有方法说明的估算，并标出降级项和待确认事项。

地图 Key 只用于增强地点消歧、道路距离、预计车程和收费。首次使用不强制配置；只有用户主动要求精确路线，或估算误差可能影响长途自驾、紧凑换乘或返程可行性时，才提供地图配置入口。

## 可选高德路线增强

需要高德 Web 服务路线能力时运行：

```bash
python scripts/amap_route.py configure
```

命令会启动仅监听本机的配置网页。用户在网页中输入 Key，脚本用真实路线请求验证后才保存。无法打开网页时使用：

```bash
python scripts/amap_route.py configure --terminal
```

Key 不写入计划、日志、命令参数或 Git。配置后可以运行最小探测：

```bash
python scripts/amap_route.py probe
```

## 生成本地旅行手册

先准备通过结构校验的 `plan.json`，再生成自包含 HTML：

```bash
python scripts/render_handbook.py <plan.json> \
  --output <handbook.html> \
  --theme kimi-ticket
```

HTML 可以直接在浏览器打开。默认显示总览、每日路线和 Trip Mode；媒体扩展只有计划包含 `media_production` 且用户明确要求时才显示。

第一版内置 `kimi-ticket`、`kimi-journal`、`kimi-terrain`、`codex-atlas`、`proof-night` 和 `codex-ticket` 六款主题。生成时可通过 `--theme <theme-id>` 指定初始主题，打开后也可在右上角主题选择器中切换。

## 生成静态部署包

需要上传到静态托管平台时，先生成供应商无关的目录：

```bash
python scripts/build_static_site.py <plan.json> \
  --output-dir <site-directory> \
  --theme kimi-ticket
```

目录包含：

- `index.html`：自包含旅行手册；
- `deployment.json`：计划版本、构建摘要、数据模式和公开前隐私检查项。

`deployment.json` 的 `privacy_review.required_before_public_release` 为 `true` 时，发布前必须人工检查日期、同行人、住宿地点和其他私人信息。生成部署包不等于已经公开发布，也不提供访问控制。

## 发布与更新边界

公开部署默认使用固定版本的 Wrangler 发布到 Cloudflare Pages，无需预先全局安装。生成部署包后，首次运行：

```bash
npx --yes wrangler@4.131.1 login --device
```

设备授权完成后发布：

```bash
npx --yes wrangler@4.131.1 pages project create <project-name> \
  --production-branch main --force
npx --yes wrangler@4.131.1 pages deploy <site-directory> \
  --project-name=<project-name> --branch=main
```

项目创建命令只在首次发布时运行。当前 Wrangler 会把新项目委派到 Workers，因此首次创建 Pages 项目时使用一次 `--force`；项目存在后，后续发布只需重新构建部署包并再次运行 `pages deploy`。Wrangler OAuth 凭据保存在用户环境，不写入计划或 Git。公开发布仍须获得用户明确授权，并先完成 `deployment.json` 中的隐私检查。

Cloudflare Pages 默认地址不能视为中国大陆稳定访问保证；其可达性和合规边界见 [集成说明](integrations.md)。需要大陆稳定入口时，按用户实际网络、域名与备案条件另行选平台。

计划发生任何事实、路线、预算或媒体内容变化时，都要重新运行定稿器、质量校验、HTML 渲染和部署包构建；旧的公网快照不能继续代表新版本。

浏览器中的 Trip Mode 清单、主题和地图供应商选择只保存在当前设备，不构成跨设备同步。

## 可选媒体扩展

只有用户明确要求旅行记录、拍摄辅助或素材整理时，才在计划中加入 `media_production`。媒体扩展只引用计划已有的地点、时间和风险，不改变旅行主行程，也不把视频选题或口播内容当成旅行事实。
